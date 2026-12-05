# Domain Model and Resource

When building a REST API with Spring HATEOAS, one of the most important decisions is identifying which concepts in the business domain each API resource represents. A domain object may contain internal rules and state; a resource is a concept exposed by the API for clients to identify, read, and interact with over HTTP. The two models are related, but they do not have to match one-to-one.

If you return raw persistence or domain objects in responses, the API easily becomes coupled to storage structure and implementation details. If you design resources one-for-one from database tables, the API can expose internal models and force clients to understand too much about how the system works internally. This lesson explains how to distinguish the domain model from resources, choose resource boundaries, map to representations, and use Spring HATEOAS to expose appropriate links.

## 1. What Is a Domain Model?

A domain model describes the concepts, data, behaviors, and rules of the business domain. It answers questions such as: which states can an order be in, when can it be canceled, what constraints must product quantities satisfy, and who is allowed to perform a change.

In domain-driven design, the model typically includes several kinds of building blocks:

| Building block | Role | Example in a sales system |
| --- | --- | --- |
| Entity | Object with identity persisting across its lifecycle | Order, Customer, Product |
| Value Object | Value defined by its attributes, typically immutable | Money, Address, Quantity |
| Aggregate | Group of objects managed as a consistency boundary | Order together with its OrderLine items |
| Aggregate Root | External entry point into an aggregate | Order |
| Domain Service | Business behavior that does not naturally belong to a specific entity | Calculating complex discount policies |
| Domain Event | Event representing something meaningful that occurred in the domain | OrderCancelled |

For example, an order can contain multiple line items. Each line item has a product, quantity, and price at the time of ordering. The order is responsible for enforcing rules such as prohibiting cancellation once paid or preventing empty orders. API clients do not need to know which entities, methods, or repositories implement these rules; clients need to know the order's current state and which actions are available to discover.

A sound domain model keeps critical rules where they can be protected. If the order cancellation rule lives only in a controller or UI, another caller path can bypass it. The domain object or application service must ensure operations always uphold invariants regardless of whether a request arrives from an HTTP API, a queue, or a background job.

## 2. What Is a Resource in REST?

A resource is a concept exposed by an API for clients to interact with. A resource is identified by a URI and exchanged through representations. Clients do not access in-memory objects or database rows directly; clients send requests to URIs and receive representations of the resource in a negotiated media type.

A resource can be:

- A business object such as an order or customer.
- A collection such as a list of orders.
- An independently accessible portion of a resource, such as a customer's shipping address.
- An aggregated result or derived concept, such as a monthly revenue report.
- A resource representing a request or action, such as an order cancellation request.

The URI identifies the resource; the representation describes the state or data the API chooses to expose at response time. A representation can carry data, metadata, links, and affordances. In HAL, links are represented under `_links` and embedded resources under `_embedded`.

For example, the URI `/api/orders/42` can identify order resource 42. The returned representation can include the order ID, status, selected line items, and a link to the customer. Another client might receive a slimmed-down representation of the same resource depending on endpoint, access permissions, or media type.

A resource is not a mandatory alias for a database table. An API can combine multiple tables into one representation, split a domain concept into multiple resources, or provide derived resources that have no dedicated data row. What matters is that the resource has stable semantics for clients and supports the interactions the API intends to advertise.

## 3. Distinguishing Domain Model, Persistence Model, and Resource Model

These three models are often related, yet serve distinct goals:

| Model | Primary question | Concerns |
| --- | --- | --- |
| Domain model | What rules must the business logic follow? | Behavior, state, invariants, aggregates |
| Persistence model | How is data stored and queried? | Tables, keys, relationships, indexes, ORM |
| Resource/representation model | What does the API expose and how do clients navigate? | URIs, data fields, media types, link relations, affordances |

For example, the domain `Order` can own a list of `OrderLine` items to protect order consistency. The persistence model might store `Order` and `OrderLine` in two separate tables. The representation of `/api/orders/42` can embed line items because clients need them to render order details; the API can also expose `/api/orders/42/items` if line items need to be queried or paginated independently.

There is no rule that one domain entity must become one standalone resource, or that one resource must correspond to exactly one table. Choose boundaries based on lifecycle, business semantics, access patterns, and the level of independence clients need.

## 4. Choosing Resource Boundaries from the Domain

A useful starting point is identifying business concepts and their behaviors, then deciding which concepts clients need to interact with over HTTP. The following questions help guide that choice:

1. Does this concept have a stable identity that clients need to reference?
2. Does it have its own lifecycle or state?
3. Do clients need to read, filter, paginate, or act on it independently?
4. Is it governed by another aggregate?
5. Must changes to it obey a separate consistency boundary?
6. Would exposing it reveal internal details or create unnecessary client coupling?

### Aggregate Roots Are Often a Good Starting Point

In a domain model with aggregates, the aggregate root is the controlled entry point to child objects. In an order system, Order can be the aggregate root managing OrderLine items. Consequently, the order resource is often a sensible starting point: clients read an order and its line items through a single representation.

However, an aggregate boundary and a resource boundary are not the same thing. An aggregate defines the scope of business consistency; a resource defines the concept exposed by the API. An API can expose a child resource to make querying or operations convenient, while updates must still pass through the aggregate root to protect invariants.

For example, an API may let clients view `/api/orders/42/items/3`. That does not mean clients are allowed to update the line item directly by bypassing Order. If changing a quantity requires recalculating the total, checking order status, and recording history, the service must load the Order aggregate, invoke the appropriate behavior, and persist the aggregate per business rules.

### When Should Child Objects Be Embedded?

Embedding child data inside the parent resource's representation works well when:

- The child object only makes sense within the parent's scope.
- Its lifecycle depends on the parent.
- Clients typically need the child data alongside the parent.
- The volume of child data is small and reasonably bounded.

For example, an order typically displays its line items right on the detail screen. The representation can include an items array. Clients receive one complete response to render the order without having to fetch each line item individually.

### When Should a Separate Child Resource Be Created?

A separate child resource is useful when:

- Child objects can be queried or paginated independently.
- The number of elements is large or grows without bound.
- Clients need to filter, search, or link directly to individual items.
- The child object has its own lifecycle or access control under the API contract.

For instance, an order's transaction event history can grow large. Instead of embedding the entire history inside the order, the API can provide `/api/orders/42/events` with pagination. Even so, reading history through a dedicated resource does not automatically grant clients permission to edit those events.

## 5. Designing Resources and URIs

URIs should reflect resource identity or collections, carry stable semantics for clients, and avoid exposing database table structures. A common organization:

| URI | Meaning |
| --- | --- |
| `/api/orders` | Orders collection |
| `/api/orders/42` | A single order |
| `/api/orders/42/items` | Line items of the order |
| `/api/customers/7` | A customer |
| `/api/orders/42/cancellation` | Cancellation request resource or cancellation interaction point per API contract |

Collection names typically use plural nouns. An item URI includes a stable identifier. Query parameters are suited for filtering, sorting, or paginating a collection, such as `/api/orders?status=PENDING&page=0&size=20`.

Do not put table names, column names, or storage technology details in URIs, such as `/api/t_order_header` or `/api/orders_table`. If a database change alters public URIs, clients become coupled to internal architecture.

For business behaviors, you can choose between two approaches depending on their nature:

- Model the action as a resource with its own lifecycle or outcome. For example, `POST /api/orders/42/cancellations` creates a cancellation request and can return a representation of that request.
- Advertise an affordance link to a state-transition endpoint. For example, a `cancel` relation points to the URI clients can use to request cancellation.

Do not try to turn every domain method into a separate endpoint. Choose HTTP interactions based on business semantics, idempotency, outcomes, and the contract clients need to understand.

## 6. Mapping the Domain Model to a Representation

The mapping flow typically has three steps:

~~~mermaid
flowchart LR
    A["HTTP request"] --> B["Controller"]
    B --> C["Application service"]
    C --> D["Domain aggregate"]
    D --> C
    C --> E["Resource DTO"]
    E --> F["Representation assembler"]
    F --> G["EntityModel + links"]
    G --> H["HAL representation"]
~~~

The service retrieves or mutates the domain model. The application layer selects the data required for the use case. The DTO describes the data exposed by the API. The assembler converts the DTO into a RepresentationModel and attaches links. This separation allows the domain model to evolve without forcing representation structure changes.

A DTO for an order might look like this:

~~~java
import java.util.List;

public record OrderRepresentation(
        Long id,
        OrderStatus status,
        List<OrderItemRepresentation> items
) {
}

public record OrderItemRepresentation(
        Long productId,
        String productName,
        int quantity
) {
}
~~~

In a Java project, each public type in the snippet above resides in its own source file. These DTOs form the API's data contract; they do not need to extend domain entities or carry business behavior.

The domain model can encapsulate behavior and state:

~~~java
import java.util.List;

public enum OrderStatus {
    PENDING,
    PAID,
    CANCELLED
}

public record OrderLine(
        Long productId,
        String productName,
        int quantity
) {
    public OrderLine {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

public class Order {
    private final Long id;
    private final Long customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(
            Long id,
            Long customerId,
            List<OrderLine> lines,
            OrderStatus status
    ) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("An order needs at least one item");
        }
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.status = status;
    }

    public Long id() {
        return id;
    }

    public Long customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public OrderStatus status() {
        return status;
    }

    public boolean canBeCancelled() {
        return status == OrderStatus.PENDING;
    }

    public void cancel() {
        if (!canBeCancelled()) {
            throw new IllegalStateException("Only pending orders can be cancelled");
        }
        status = OrderStatus.CANCELLED;
    }
}
~~~

This is a simplified model to illustrate boundaries. In real applications, constructors are often managed by factories or repositories; state transition rules may emit domain events and coordinate with transactions. What matters is that state and invariants are guarded by the domain model or application service, independent of which links a client saw.

Public types OrderStatus, OrderLine, and Order in the example belong in separate Java files. They are shown together in one block so readers can see how the components relate.

The assembler converts the domain model into a representation:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderRepresentationAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        List<OrderItemRepresentation> items = order.lines().stream()
                .map(line -> new OrderItemRepresentation(
                        line.productId(),
                        line.productName(),
                        line.quantity()
                ))
                .toList();

        OrderRepresentation representation = new OrderRepresentation(
                order.id(),
                order.status(),
                items
        );

        EntityModel<OrderRepresentation> model = EntityModel.of(
                representation,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .all()).withRel("orders"),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer")
        );

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
~~~

The example assumes OrderController defines `one`, `all`, and `cancel`, and CustomerController defines `one` accepting `customerId`. The assembler does not serialize the raw Order into JSON. It constructs a representation with only the ID, status, and selected line items, then attaches `self`, `orders`, `customer`, and `cancel` links when appropriate.

The `customer` relation allows clients to discover the customer resource. Clients do not have to construct the URI from `customerId`. The `cancel` link appears only when the domain model indicates the order can still be canceled. When the client follows the link, the service must still verify state within a transaction because the order could have been paid after the representation was produced.

## 7. Resource Boundaries and Data Ownership

A resource can span multiple aggregates or multiple bounded contexts. For instance, an order representation may include the customer's name for quick display, while Customer remains a separate aggregate. In that case, the customer name is treated as a projection or snapshot suited for reading; changes to the customer profile do not necessarily modify the order.

Common design choices:

| Design choice | Suitable when | Considerations |
| --- | --- | --- |
| Embed customer data into the order | Clients always need a few customer fields when viewing an order | Avoid duplicating too much data or blurring ownership |
| Attach a customer link | Clients need to navigate to the standalone customer profile | Clients may need an extra request to fetch details |
| Return both a projection and a customer link | Need fast display while still allowing opening the full profile | Clearly state that embedded data is only a projection |

If two aggregates have independent lifecycles and ownership, prefer keeping them as separate resources connected via links. If child data only has meaning inside a parent aggregate, the representation can embed it or expose a read sub-resource depending on client needs.

Do not let the API become a direct mirror of database relationship diagrams. Changing a table or ORM mapping should not force clients to change when resource semantics have not changed.

## 8. Designing Collections, Items, and Sub-resources

### Collection Resource

A collection represents a set of resources of the same kind. It commonly supports filtering, sorting, and pagination. A collection has a `self` link and can include links for creation or navigation to related collections.

For example, `GET /api/orders` returns a CollectionModel of orders. For large sets, use PagedModel to supply page metadata and `first`, `prev`, `next`, `last` links. Do not return entire unbounded datasets simply because querying them is easy.

### Item Resource

An item resource represents a single element with its own identity. For example, `GET /api/orders/42` returns an order representation. The `self` link points to the resource itself; other links may lead to the collection, customer, or permitted actions.

### Sub-resource

A sub-resource is accessed through its relationship to a parent resource, such as `/api/orders/42/items`. Use a sub-resource when the parent-child relationship is meaningful to clients or when child data needs independent querying. If clients only need a few line items to render order details, embedding them in the representation may be simpler.

A sub-resource does not have to be a separate aggregate. An endpoint reading line items can simply be a projection of the Order aggregate. For write operations, the service should still load the aggregate root and apply modifications through domain-permitted behavior.

## 9. Resources and State-Based Hypermedia

A representation should advertise links that are meaningful at response time. For example:

| Order status | Appropriate links that can be advertised |
| --- | --- |
| PENDING | self, orders, customer, cancel, payment |
| PAID | self, orders, customer, receipt |
| CANCELLED | self, orders, customer |

This table illustrates one possible contract. The actual set of links depends on business rules, user permissions, and endpoint capabilities. If a user lacks permission to cancel orders, the API can omit the `cancel` link for that user. The endpoint must still check permissions if a client attempts to invoke a previously saved URI.

Hypermedia lets clients discover transitions through link relations instead of guessing paths. Clients should look up rels such as `self`, `customer`, `cancel`, or `payment` and follow the returned href. Clients should not concatenate URIs from IDs or parse paths to infer domain structure.

When adding new resources or link relations, older clients can ignore unrecognized relations. However, changing a rel's meaning, removing a link clients depend on, or breaking data structures can still break the contract. Therefore, rels and representations must be governed as part of the API contract.

## 10. Organizing Controllers and Services

Controllers should coordinate HTTP communication, services execute use cases, and assemblers construct representations. An illustrative controller:

The application service can expose a clean interface for the controller's use cases:

~~~java
import java.util.List;

public interface OrderService {
    Order getRequired(Long id);
    List<Order> findAll();
    void cancel(Long id);
}
~~~

The service implementation is responsible for loading the aggregate, invoking domain behavior, and persisting changes within a transaction.

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderRepresentationAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderRepresentationAssembler assembler
    ) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderRepresentation> one(@PathVariable Long id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public CollectionModel<EntityModel<OrderRepresentation>> all() {
        return assembler.toCollectionModel(orderService.findAll())
                .add(linkTo(methodOn(OrderController.class)
                        .all()).withSelfRel());
    }

    @PostMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancel(@PathVariable Long id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

OrderService in this example represents the application service, which can coordinate repositories and domain models in a transaction. The `cancel` method should invoke the corresponding domain behavior, save changes, and emit any required events. The controller does not mutate the `status` field directly because doing so would bypass invariant protection.

If the application needs to return a representation of the cancellation result, the service can return the updated Order and the controller can pass it through the assembler. If the API models cancellation as its own resource, the endpoint can return 201 Created with a Location header pointing to the cancellation request resource. Choose status codes and responses based on the operation's business semantics.

## 11. Testing Domain and Representation Boundaries

Domain tests and API tests answer two distinct sets of questions. Domain tests verify invariants and state transitions. Representation tests verify exposed data, link relations, and media types against the contract.

Example testing domain rules:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.Test;

class OrderTest {

    @Test
    void pendingOrderCanBeCancelled() {
        Order order = new Order(
                42L,
                7L,
                List.of(new OrderLine(100L, "Keyboard", 1)),
                OrderStatus.PENDING
        );

        order.cancel();

        assertEquals(OrderStatus.CANCELLED, order.status());
    }

    @Test
    void paidOrderCannotBeCancelled() {
        Order order = new Order(
                42L,
                7L,
                List.of(new OrderLine(100L, "Keyboard", 1)),
                OrderStatus.PAID
        );

        assertThrows(IllegalStateException.class, order::cancel);
    }
}
~~~

Assembler or controller tests should confirm:

- Representations contain only API-selected fields and do not accidentally leak internal fields.
- Every order has a `self` link and a link to the collection.
- The `customer` link points to the customer resource with the right identifier.
- The `cancel` link appears only when state and permissions allow it.
- Line items are embedded or exposed via sub-resource according to the chosen design.
- HAL is returned with media type `application/hal+json` when requested by the client.

Do not assert solely on hardcoded absolute URLs in tests, because host, port, and context path can vary. Prefer checking rels and confirming URIs resolve to the right endpoints. For state-changing operations, write integration tests ensuring the service re-validates invariants even when the client submits a stale URI.

## 12. Common Mistakes

**Equating resources with database tables.** Storage tables serve persistence; resources serve the API contract. Choose resources based on meaning and how clients interact.

**Returning domain entities or ORM entities directly.** This can expose internal state, persistence relationships, or fields that should not be public. Create explicit representation DTOs.

**Splitting every child object into an independent endpoint.** Too many small resources force clients to make excessive requests and understand unnecessary details. Consider embedding child data if its lifecycle depends on the parent and its size is bounded.

**Embedding unbounded child data.** Representations can grow huge and expensive. For large or paginated lists, provide a sub-resource or separate collection.

**Letting controllers mutate domain state directly.** Changes must flow through domain behaviors or application services to uphold invariants.

**Treating hypermedia links as access permissions.** Links only advertise capabilities; the server must re-authenticate and re-authorize when requests arrive.

**Letting URIs depend on internal structures.** Use resource-oriented stable URIs and generate links from controller mappings or the application's URI builder.

## 13. Key Takeaways

The domain model describes business logic, behaviors, and invariants; a resource describes an API concept exposed via a URI; a representation is the data and links sent to clients. The persistence model serves storage and querying. These models can relate without needing to be identical.

An aggregate root is often a good starting point for identifying resources, yet aggregate boundaries do not rigidly dictate resource boundaries. Child data can be embedded when it depends on the parent and is commonly read together; sub-resources fit when data requires independent querying, pagination, or navigation. Resources should be designed around lifecycle, semantics, and client needs—not one-for-one from database tables.

In Spring HATEOAS, DTOs define public data, RepresentationModelAssembler maps domain models into EntityModel or CollectionModel, and WebMvcLinkBuilder generates links from controller mappings. Link relations should reflect current capabilities and state. Services and domain models remain responsible for protecting invariants, authenticating, and authorizing when clients execute operations.
