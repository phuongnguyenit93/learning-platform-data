# Resource Design

When building an order management API, you might start by listing the database tables and creating one endpoint per table. This approach is fast in the early stage, but it often causes the API to mirror the storage structure: clients have to know which tables an order is assembled from, call multiple endpoints to complete a single operation, and break easily when the data model changes.

Resource design in REST starts from the concepts that clients need to recognize and interact with. An order, customer, order item, payment, or cancellation request can be a resource if it carries meaning in the business domain and needs to be accessed via the API. Spring HATEOAS helps represent these resources with data alongside hypermedia links so that clients can discover relationships and next actions.

## What Is a Resource?

A resource is an identifiable concept in the system that can be referenced via a URI. A resource can be a concrete object, a collection, a business concept, or a computed result. A resource is not synonymous with a row in a database.

Example in a sales system:

| Resource | Meaning to the client | Example URI |
| --- | --- | --- |
| Order list | Collection of orders the user is permitted to view | `/api/orders` |
| An order | Details and status of a specific order | `/api/orders/ord-1042` |
| Customer | Customer information exposed through the API | `/api/customers/cus-73` |
| Order line items | Items and quantities belonging to the order | `/api/orders/ord-1042/items` |
| A cancellation request | Business request recording an order cancellation | `/api/orders/ord-1042/cancellations/can-19` |

A URI identifies a resource. A representation is the data exchanged to describe a resource at a specific point in time and in a specific context. The same resource can have multiple representations depending on media type, caller permissions, or intended use. For example, order details can be represented in full for support staff and in a summary form for a list screen.

A resource also does not necessarily correspond to a separate Java class or database table. A `monthly-sales-report` resource can be aggregated from multiple tables; a `search-results` resource can be a transient query result. What matters is that the resource has a stable meaning to the client and a clear access contract.

## Distinguishing Resource, Representation, and Entity

These three concepts are often used interchangeably, yet they serve different roles:

| Concept | Question to answer | Example |
| --- | --- | --- |
| Resource | Which concept is the client referring to? | Order `ord-1042`. |
| Representation | Which description of the resource is the API sending? | JSON containing order ID, status, total amount, and `_links`. |
| Domain entity / persistence entity | Which structure does the application use to store data and enforce business rules? | `Order` object in the domain or JPA entity mapped to the `orders` table. |

You should not return a JPA entity directly as a representation by default. A persistence entity may contain bidirectional relationships, internal fields, audit metadata, or structures optimized for queries. Exposing it as-is in the API couples the external contract to the database schema and can unintentionally expose data.

A clear design typically has a domain layer to enforce business logic, DTOs or projections to select the data to expose, and a Spring HATEOAS representation model to add links. These layers can be organized compactly in a small application, but their responsibilities should still remain distinct.

## Identifying Resources from the Business Domain

To find suitable resources, examine the nouns and concepts that users or external systems need to reference, then evaluate them with these questions:

1. Does this concept have its own meaning in the business domain, or is it merely an implementation detail?
2. Does the client need to read, create, update, delete, or track its lifecycle?
3. Does it have an identifier or stable URI for the client to reference?
4. Does it have relationships with other resources that need to be discovered?
5. Do its state or access permissions change the available actions?

For example, `Order` is typically a resource because it has an identifier, status, history, and multiple business operations. `OrderLine` can be a child resource if clients need to access or update individual line items. Conversely, a technical column like `row_version` is usually just a storage detail; it does not necessarily need its own URI.

Not every business operation has to become a standalone resource. If an operation produces a result that has a lifecycle and needs to be tracked—such as a cancellation, refund, or return request—that result can be modeled as a resource. If an operation is simply a state transition on an existing resource, the API can provide an affordance pointing to the endpoint that performs the transition.

## Organizing URIs for Resources

URIs should be readable, consistent, and meaningful as identifiers. A common convention is to name collections with plural nouns and then use an identifier to access an item:

```text
/api/orders
/api/orders/{orderId}
/api/orders/{orderId}/items
/api/orders/{orderId}/items/{itemId}
/api/customers/{customerId}
```

Some practical guidelines:

- **Use nouns for resources:** `/orders`, `/customers`, `/payments`. The HTTP method expresses the type of operation on the resource.
- **Distinguish collections from items:** `/orders` represents the collection; `/orders/{id}` represents a single order.
- **Use nested relationships when expressing ownership context or scope:** `/orders/{id}/items` expresses the line items of an order. Avoid nesting too deeply if URIs become long and repetitive.
- **Keep identifiers stable:** names or statuses may change, but a resource's ID should remain stable throughout its lifecycle.
- **Use query parameters for filtering, sorting, and paginating collections:** for example, `/orders?status=PENDING&page=0&size=20`.
- **Do not put storage details into URIs:** avoid paths that mirror table names, column names, or internal schema structures.

Nested URIs can be useful to express scope, but not every relationship has to be encoded in the path. For instance, an order's customer can be provided via a `customer` link in the representation. Clients do not need to guess that the customer lives at `/api/customers/{customerId}`.

### Using HTTP Methods According to Resource Semantics

| Request | Common meaning | Typical outcome |
| --- | --- | --- |
| `GET /api/orders` | Read a collection, optionally with filtering and pagination | `200 OK` with a list of representations and navigation links |
| `POST /api/orders` | Create an order in the collection | `201 Created`, `Location` header, and representation of the new order |
| `GET /api/orders/{id}` | Read a single order | `200 OK` with the item's representation |
| `PUT /api/orders/{id}` | Replace the representation per the endpoint contract | `200 OK` or `204 No Content` |
| `PATCH /api/orders/{id}` | Partially update if the API supports a documented patch format | `200 OK` or `204 No Content` |
| `DELETE /api/orders/{id}` | Delete the resource if allowed by business rules | `204 No Content` or an outcome matching the contract |

Not every resource needs to support every method. For example, a paid order might not allow deletion. The API should reflect that rule through status codes, representations, and available actions.

## Modeling Relationships Between Resources

Resources often link to one another. An order belongs to a customer, contains multiple line items, and may have one or more payments. These relationships can be represented using nested resources, links, or embedded data depending on client needs.

| Representation style | When it fits | Considerations |
| --- | --- | --- |
| Nested URI | Clients need to access a collection scoped under a parent resource | Avoid excessive nesting; clearly determine whether the child resource has an independent identifier. |
| Link relation | Clients need to discover or navigate to related resources | Choose stable `rel` names and document the meaning of each relation. |
| Embedded representation | Clients frequently need related data at the same time and want to reduce requests | Select embedded fields carefully; payloads can grow large and data can change independently. |

For example, an order representation can include summary customer data and a `customer` link pointing to the full profile. This allows the order screen to display the customer's name right away while still allowing the client to follow the link to read full details when needed.

### Link Relations Describing Relationships

A link in Spring HATEOAS typically has a target URI and a relation (`rel`). `self` is the standard relation commonly used to point to the current resource itself. Relations such as `orders`, `customer`, `items`, `next`, or `cancel` tell the client what the link means.

For standard registered relations, you can use constants from `IanaLinkRelations`. For application-specific relations, keep names consistent and document their semantics. In public APIs or multi-party ecosystems, URI relations help identify them unambiguously and prevent name collisions.

Clients should not rely on the ordering of links in JSON or infer meaning from URLs. Clients should read the relation and follow the provided `href`. If a relation is absent, the client must handle the case where that action or relationship is currently unavailable.

## Representing Resources with Spring HATEOAS

Spring HATEOAS provides model classes to attach links to data without manually assembling hypermedia JSON structures.

| Type | Usage |
| --- | --- |
| `RepresentationModel<T>` | Base class for custom representations that hold links. |
| `EntityModel<T>` | Wraps a single DTO or object along with links. |
| `CollectionModel<T>` | Wraps a collection of representations and collection-level links. |
| `PagedModel<T>` | Represents paginated results, including page metadata and navigation links. |
| `Link` | Describes a target URI and relation. |
| `RepresentationModelAssembler<S, D>` | Converts a source object into a representation model, centralizing mapping and link logic. |

### Using EntityModel for Single Resources

Suppose a service returns a DTO instead of a JPA entity:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(
    UUID id,
    String status,
    BigDecimal total,
    UUID customerId
) {
}
```

The controller can wrap the DTO in an `EntityModel` and add links to the order itself, the orders collection, and the customer:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> items = orders.findAll().stream()
            .map(this::toModel)
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return toModel(orders.get(id));
    }

    @PostMapping("/{id}/cancellation")
    EntityModel<OrderView> cancel(@PathVariable UUID id) {
        return toModel(orders.cancel(id));
    }

    private EntityModel<OrderView> toModel(OrderView order) {
        UUID id = order.id();
        Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
        Link collection = linkTo(methodOn(OrderController.class).all()).withRel("orders");
        Link customer = linkTo(methodOn(CustomerController.class).one(order.customerId()))
            .withRel("customer");

        if ("PENDING".equals(order.status())) {
            self = self.andAffordance(
                afford(methodOn(OrderController.class).cancel(id)));

            return EntityModel.of(order, self, collection, customer,
                linkTo(methodOn(OrderController.class).cancel(id)).withRel("cancel"));
        }

        return EntityModel.of(order, self, collection, customer);
    }
}
```

This code snippet assumes `OrderService` has `get`, `findAll`, and `cancel` methods, and `CustomerController.one(...)` returns the customer profile. `methodOn(...)` lets you reference controller mappings when building links. Link creation does not invoke the actual controller method to execute business logic.

### Using CollectionModel for Collections

A collection needs a collection-level representation, even when it has no elements. `CollectionModel` lets you add a `self` link along with navigation or general functional links:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    List<EntityModel<OrderView>> items = orders.findAll().stream()
        .map(this::toModel)
        .toList();

    return CollectionModel.of(items,
        linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
```

In this example, `toModel` is a method that maps an `OrderView` to an `EntityModel<OrderView>`. When a collection is large, you should support pagination and provide `first`, `prev`, `self`, `next`, and `last` links matching the current page. You should not return an entire unbounded collection.

### Extracting Mapping into a RepresentationModelAssembler

When link-building logic is used across multiple endpoints, you can move it into an assembler:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.stereotype.Component;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

The controller receives the assembler via constructor injection and calls `toModel(...)` or `toCollectionModel(...)`. As a result, resource representation rules are centralized and easier to test. For resources with varying states, the assembler can also add links based on business state, provided that the endpoint still validates permissions and preconditions when handling requests.

## Designing Actions as Part of a Resource

Resources often have states and valid transitions. For example, an order may move through `PENDING`, `CONFIRMED`, `SHIPPED`, `DELIVERED`, or `CANCELLED`. Not every transition is valid at all times.

The API can express available actions using links and affordances:

- A `PENDING` order can provide a `cancel` link relation.
- A `CONFIRMED` order can provide a `ship` link relation for users with the corresponding permission.
- A `DELIVERED` order can provide a `returns` link if the return policy allows it.

Example attaching a cancellation affordance to the `self` link and exposing a separate `cancel` link:

```java
private EntityModel<OrderView> toModel(OrderView order) {
    UUID id = order.id();
    Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
    Link orders = linkTo(methodOn(OrderController.class).all()).withRel("orders");

    if ("PENDING".equals(order.status())) {
        self = self.andAffordance(
            afford(methodOn(OrderController.class).cancel(id)));

        return EntityModel.of(order, self, orders,
            linkTo(methodOn(OrderController.class).cancel(id)).withRel("cancel"));
    }

    return EntityModel.of(order, self, orders);
}
```

An affordance describes how a controller exposes an interaction, such as the HTTP method and input details. When using a suitable media type like HAL-FORMS, affordance metadata can be rendered as templates so clients know how to send requests. Basic HAL mainly represents links in `_links`; clients should not infer the HTTP method and request body solely from an `href`.

Omitting the `cancel` link helps the client understand that the action is currently not offered. This is not an authorization mechanism. Callers can still send requests directly to the endpoint, so the server must always verify roles, resource ownership, and current state before executing the transition.

## Example HAL Representation

An order can be returned in HAL format as follows:

```json
{
  "id": "ord-1042",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    },
    "orders": {
      "href": "https://api.example.com/api/orders"
    },
    "customer": {
      "href": "https://api.example.com/api/customers/cus-73"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/ord-1042/cancellation"
    }
  }
}
```

The client reads the data and relations to discover related resources or actions. If the API changes internal paths while keeping the relation semantics, the client can continue following the new links provided by the server. The client still has to understand the data structure and the relations it uses; hypermedia does not eliminate the need for an API contract.

## Evolving Resource Design

An API typically outlives a single version of a client application. Resource design should allow internal structures to change while keeping external contracts meaningful.

1. **Keep identifiers and relations stable:** do not change the meaning of `self`, `orders`, `customer`, or business relations without a compatibility plan.
2. **Add fields in a backward-compatible manner:** older clients should ignore unknown fields; avoid changing the type or meaning of existing fields without versioning.
3. **Prefer server-provided links:** clients should follow `href` instead of concatenating paths or guessing URI structures of related resources.
4. **Decouple representations from storage schemas:** renaming tables, splitting aggregates, or moving to another service does not necessarily have to change public DTOs and relations.
5. **Expose actions based on state and permissions:** clients handle cases where a link is absent; the server still re-validates conditions when requests arrive.
6. **Manage collections at scale:** pagination, filtering, and sorting need consistent rules; provide navigation links so clients do not have to calculate next-page URLs themselves.
7. **Test relationships and behavior:** verify `self` links, related links, action links, affordances, media types, and cases where resources do not exist or lack permissions.

Not every change can be backward-compatible. Changing the meaning of a resource, relation, or business rule may force clients to update. For major changes, plan proper versioning or a transition period.

## Common Resource Design Mistakes

| Mistake | Consequence | How to address |
| --- | --- | --- |
| Treating every table as a resource | The API mirrors the schema and leaks storage details. | Model around business concepts and behaviors that clients need. |
| Using verbs for every URI | Endpoints become an RPC list and make consistent HTTP semantics hard to apply. | Use nouns for resources; use methods and affordances to express operations. |
| Nesting URIs too deeply | Long paths, repeated IDs, and rigid parent-child coupling. | Use link relations for relationships that can be navigated independently. |
| Returning JPA entities directly | Data leaks and coupling of the API contract to the schema. | Choose separate DTOs/representations and wrap them with Spring HATEOAS models. |
| Returning only a `self` link | Clients still have to hardcode the next business steps. | Add meaningful relations and available actions. |
| Treating action links as security | Users can call endpoints directly even when a link is absent. | Enforce authorization and state checks on the server for every request. |
| Returning unbounded collections | Large payloads, heavy resource usage, and difficult navigation. | Use pagination, filtering, and navigation links. |

## Key Takeaways

- A resource is an identifiable concept accessible via a URI; it is not synonymous with a database table or JPA entity.
- A representation is the exchanged description of a resource; one resource can have multiple representations depending on needs and access permissions.
- Design consistent URIs for collections and items, keep identifiers stable, and use query parameters for filtering and pagination.
- Relationships between resources can be expressed using nested URIs, link relations, or embedded data.
- Spring HATEOAS provides `EntityModel`, `CollectionModel`, `PagedModel`, `RepresentationModel`, and assemblers to build representations with hypermedia.
- Links and affordances help clients discover relationships and actions; the server must still enforce authorization and business rules.
- Good resource design decouples public contracts from storage structures and supports controlled API evolution.

## References

- [Roy Fielding – Architectural Styles and the Design of Network-based Software Architectures](https://www.ics.uci.edu/~fielding/pubs/dissertation/top.htm)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS API – EntityModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/EntityModel.html)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [HAL – Hypertext Application Language](https://stateless.group/hal_specification.html)
