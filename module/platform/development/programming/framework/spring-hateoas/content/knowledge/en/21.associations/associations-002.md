# Links to Related Resources

In a REST API using Spring HATEOAS, a resource often relates to many other resources. An order belongs to a customer, contains multiple order items, and may be associated with payments or shipments. Instead of embedding every related object in every response, the API can expose hypermedia links so clients discover and access each resource on demand.

A related link describes the relationship between the current resource and the target resource. For example, an order representation can include `customer`, `items`, and `payments`. The client reads the relation (`rel`) to understand its meaning, then follows the `href` provided by the server. Spring HATEOAS supports building these links from controller mappings with `WebMvcLinkBuilder`, then attaching them to `EntityModel`, `CollectionModel`, or a subclass of `RepresentationModel`.

## Associations in a Hypermedia API

An association is a business relationship between resources. In the data model, a relationship may be one-to-one, one-to-many, or many-to-many. In a hypermedia API, that relationship can be expressed with links so clients navigate from one resource to another.

Sales domain example:

```mermaid
flowchart TD
    C[Customer] -->|orders| O1[Order]
    O1 -->|customer| C
    O1 -->|items| I[Order items]
    O1 -->|payments| P[Payments]
    I -->|product| PR[Product]
```

Each arrow represents a navigation direction exposed by the API. A domain relationship does not have to be exposed in both directions. The API should only create links for the directions clients actually need to use.

For example, an order response:

```json
{
  "id": "ORD-2048",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/api/orders/ORD-2048"
    },
    "customer": {
      "href": "/api/customers/C-100"
    },
    "items": {
      "href": "/api/orders/ORD-2048/items"
    },
    "payments": {
      "href": "/api/orders/ORD-2048/payments"
    }
  }
}
```

The client does not need to know the URL structure for customers or line items ahead of time. It looks up the `customer` or `items` relation and calls the corresponding `href`. If the server changes the path while preserving the relation's meaning, the client continues navigating using the newly provided link.

## Choosing Relations for Related Resources

A relation name should clearly describe the relationship from the current resource to the target. Common relations in a sales API:

| Source resource | Relation | Target resource | Meaning |
|---|---|---|---|
| `Order` | `customer` | `Customer` | Customer who placed the order |
| `Customer` | `orders` | `Order` collection | The customer's orders |
| `Order` | `items` | `OrderItem` collection | The line items in the order |
| `OrderItem` | `product` | `Product` | The ordered product |
| `Order` | `payments` | `Payment` collection | Related payments |
| `Order` | `shipment` | `Shipment` | Shipping details |

Prefer standard IANA relations when the semantics match. For domain-specific relations such as `customer`, `items`, or `payments`, keep names consistent across the API contract and keep their semantics stable. Public APIs can use extension URI relations when global identifiers are needed; HAL also supports CURIEs to shorten long relation URIs.

Do not reuse one relation for multiple different meanings. For example, if `items` always means an order's line items, do not repurpose it as a list of a customer's favorite products on another endpoint. Clients rely on relations to understand semantics rather than guessing from URLs.

## Creating Links to Related Resources with WebMvcLinkBuilder

Spring HATEOAS provides `linkTo(...)` and `methodOn(...)` to generate URIs from controller mappings. Suppose a controller has endpoints to read a customer and the customer's list of orders:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/customers")
public class CustomerController {

    @GetMapping("/{id}")
    public EntityModel<CustomerResponse> one(@PathVariable UUID id) {
        // Fetch the customer and build the representation.
    }

    @GetMapping("/{id}/orders")
    public CollectionModel<EntityModel<OrderResponse>> orders(
            @PathVariable UUID id
    ) {
        // Return the customer's orders.
    }
}
```

From `OrderController`, you can create a link to the customer:

```java
import org.springframework.hateoas.Link;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

Link customerLink = linkTo(
        methodOn(CustomerController.class).one(customerId)
).withRel("customer");
```

Create a link to a customer's order collection:

```java
Link customerOrdersLink = linkTo(
        methodOn(CustomerController.class).orders(customerId)
).withRel("orders");
```

`methodOn(...)` provides a reference to the controller method along with its arguments; `linkTo(...)` uses the mapping to construct the URI. This avoids manual URL string concatenation and keeps links aligned with mappings when routes change.

## Attaching Related Links to EntityModel

For a single resource, `EntityModel<T>` wraps the content and links. An assembler is the right place to centralize how a resource type is represented and navigated.

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        UUID id = order.getId();

        EntityModel<OrderResponse> model = EntityModel.of(
                new OrderResponse(
                        id,
                        order.getStatus().name(),
                        order.getTotal()
                ),
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );

        if (order.getCustomerId() != null) {
            model.add(linkTo(methodOn(CustomerController.class)
                    .one(order.getCustomerId())).withRel("customer"));
        }

        model.add(linkTo(methodOn(OrderController.class)
                .items(id)).withRel("items"));

        if (order.hasPayments()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .payments(id)).withRel("payments"));
        }

        return model;
    }
}
```

The assembler always creates `self`, adds `customer` when the order has a customer, and creates `items` so clients can access line items. The `payments` link only appears when the order has payment data. The `one(...)`, `items(...)`, and `payments(...)` methods are illustrative endpoints that must be declared in the corresponding controllers.

Conditions for creating links should reflect business semantics. If the payments collection can be empty yet the endpoint is still valid and clients need to discover that collection, the `payments` link can always be present. If the link only makes sense once a payment has been initiated, you can add it conditionally based on state. The decision depends on the API contract, not just whether a database record currently exists.

## Representing One-to-Many Associations

For a one-to-many relationship, such as a customer having many orders, the API can expose a link from the customer to the orders collection:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class CustomerModelAssembler
        implements RepresentationModelAssembler<Customer, EntityModel<CustomerResponse>> {

    @Override
    public EntityModel<CustomerResponse> toModel(Customer customer) {
        UUID id = customer.getId();

        return EntityModel.of(
                new CustomerResponse(id, customer.getName()),
                linkTo(methodOn(CustomerController.class).one(id)).withSelfRel(),
                linkTo(methodOn(CustomerController.class).orders(id))
                        .withRel("orders")
        );
    }
}
```

The client loads the customer first, then follows the `orders` relation to fetch the list of orders. This lets the server decide how to paginate, filter, or organize the collection. The client does not have to build `/customers/{id}/orders` itself.

In the reverse direction, each order can have a `customer` link. These two links form bidirectional navigation, though not every API needs to expose both. Provide the navigation directions that match client workflows.

## Representing Many-to-Many Associations

Many-to-many relationships often appear between `Student` and `Course`, `Product` and `Tag`, or `User` and `Role`. The API can provide links to the related collection on both sides.

For example, from a product to its tags:

```java
model.add(linkTo(methodOn(ProductController.class)
        .tags(productId)).withRel("tags"));
```

From a tag to its products:

```java
model.add(linkTo(methodOn(TagController.class)
        .products(tagId)).withRel("products"));
```

If the relationship itself has its own data and lifecycle, treat that relationship as an independent resource. For example, a course enrollment has an enrollment date, status, grade, and completion date. In that case, `Enrollment` is the association resource between `Student` and `Course`, with its own URI and representation.

```mermaid
flowchart LR
    S[Student] -->|enrollments| E[Enrollment]
    E -->|student| S
    E -->|course| C[Course]
    C -->|enrollments| E
```

Representing `Enrollment` enables clients to act on the relationship itself, such as viewing enrollment status or canceling an enrollment, rather than only receiving a direct link between two resources.

## Association Link or Embedded Related Resource?

HAL supports both links and embedded resources. Links live under `_links`; embedded resources live under `_embedded`. The two serve different purposes:

| Representation style | Characteristics | When appropriate |
|---|---|---|
| Link to related resource | Source response contains relation and `href`; client fetches target resource when needed | Related resource is large, used independently, or has separate authorization or caching |
| Embedded resource | Source response contains the related resource's representation inside `_embedded` | Clients usually need related data immediately with the response and payload size is controllable |
| Combined link and embedded | Provides a snapshot of related data alongside a link to access the full version | Clients need fast display while still needing navigation to the primary resource |

Example using links only:

```json
{
  "id": "ORD-2048",
  "_links": {
    "self": { "href": "/api/orders/ORD-2048" },
    "customer": { "href": "/api/customers/C-100" }
  }
}
```

Example embedding partial customer data while still providing the link:

```json
{
  "id": "ORD-2048",
  "_embedded": {
    "customer": {
      "id": "C-100",
      "displayName": "Nguyen An",
      "_links": {
        "self": { "href": "/api/customers/C-100" }
      }
    }
  },
  "_links": {
    "self": { "href": "/api/orders/ORD-2048" },
    "customer": { "href": "/api/customers/C-100" }
  }
}
```

Do not embed the entire relationship graph of domain objects into one response. Doing so can create large payloads, circular references, duplicate data, and tight coupling between representations. Choose embedded data based on concrete read needs and bound representation depth.

## Avoiding Direct Coupling to JPA Relationships

A JPA entity may have bidirectional associations such as `Order.customer` and `Customer.orders`. Serializing the entity directly can cause circular references, unintended lazy loading, or N+1 queries when building collection responses.

Fetch the required data through a service or projection, then build the DTO and links:

```java
public record OrderSummary(
        UUID id,
        String status,
        UUID customerId
) {}
```

The assembler uses `customerId` to create the `customer` link; it does not need to call `customer.getOrders()` or traverse the entire entity graph. The service can optimize queries, batch-load related data, or retrieve only the needed IDs.

When returning large collections, avoid letting the assembler trigger per-item lazy associations. Control queries via fetch strategies, projections, or batch queries at the service/repository layer. The link builder only needs IDs and endpoint mappings to construct URIs.

## Access Control and Related Links

Not every user is allowed to access every related resource. The server can omit the `payments` link for users without permission to view payments, or omit the `customer` link if customer information is restricted by role.

You can pass computed capabilities into the representation:

```java
if (capabilities.canViewPayments(order)) {
    model.add(linkTo(methodOn(OrderController.class)
            .payments(order.getId())).withRel("payments"));
}
```

`capabilities` is an application component that determines permissions/capabilities for the current user. Do not duplicate all authorization rules inside the assembler. More importantly, omitting a link does not replace security checks on the target endpoint. Clients may call URIs directly or permissions may change after the response was created; the server must still authenticate and authorize every request.

## Testing Links to Related Resources

Response tests should verify that related relations exist and that URIs point to the right endpoints. With MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.hamcrest.Matchers.endsWith;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href")
            .value(endsWith("/api/customers/" + customerId)))
    .andExpect(jsonPath("$._links.items.href")
            .value(endsWith("/api/orders/" + orderId + "/items")));
```

The `endsWith(...)` matcher keeps tests independent of environment scheme, host, or port. You can add link-following tests: extract the `href` of `customer`, call that URI in the test, and assert that the customer resource returns successfully.

For optional associations, test both cases:

```java
mockMvc.perform(get("/api/orders/{id}", orderWithoutCustomerId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.customer").doesNotExist());
```

If the contract requires the `items` collection link to always be present even when there are no line items yet, test that the link still exists for an empty collection. This helps clients distinguish a valid empty collection from a case where the API does not expose the relationship.

## Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Embedding entire related entities | Large payloads, circular references, or leaking internal fields | Use DTOs and links to related resources |
| Concatenating URL strings with IDs | Links break easily when mappings change | Use `linkTo(methodOn(...))` |
| Inconsistent relation naming | Clients struggle to discover the same kind of relationship | Use a consistent relation vocabulary |
| Exposing every bidirectional relationship | API carries unnecessary links | Only expose navigation directions that serve clients |
| Relying on missing links for security | Endpoints can still be called directly | Enforce authorization checks at target endpoints |
| Letting assemblers traverse lazy associations | N+1 queries when returning collections | Fetch IDs/projections via services and control queries |
| Confusing links with embedded resources | Clients misunderstand whether data is full or a reference | Use `_links` for navigation and `_embedded` for embedded representations |
| Skipping association resources that carry own data | Hard to manage relationship state | Create a dedicated resource like `Enrollment` when needed |

## Design Workflow for Related Links

1. Identify the resources and business relationships clients need to navigate.
2. Choose clear, stable relation names for each navigation direction.
3. Decide between links, embedded resources, or a combination based on read needs and response size.
4. Create endpoints for target resources or related collections.
5. Use `WebMvcLinkBuilder` to generate URIs from controller mappings.
6. Attach links to `EntityModel` or `CollectionModel` in the assembler.
7. Expose links based on state and capabilities while keeping authorization checks on endpoints.
8. Control data queries to avoid lazy loading and N+1 queries when building collections.
9. Test relations, `href` values, optional associations, and link traversal to target resources.

## Conclusion

Links to related resources turn domain associations into navigation paths that clients can discover via hypermedia. Spring HATEOAS helps build links from controller mappings and attach them to representations using `EntityModel`, `CollectionModel`, or assemblers. When relations are named stably, links are exposed according to capabilities, embedded data is bounded, and target endpoints still enforce permissions, the API can represent one-to-many and many-to-many relationships without forcing clients to depend on internal data structures.
