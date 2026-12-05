# Resource Relationship

In a REST API, a **resource relationship** is how relationships between resources are modeled and exposed. A customer can have many orders; an order belongs to one customer and has many line items; each line item references a product. These relationships form the business structure of the API and help clients discover related data.

With Spring HATEOAS, relationships between resources are typically expressed as hypermedia links attached to representations. A link has a target URI and a relation (*link relation*) describing the meaning of that path. Clients use the relation to recognize links as `customer`, `orders`, `items`, or `product`, rather than inferring them from URL structure.

## 1. Resource Relationships Are Part of the API Contract

Suppose a sales system has resources `Customer`, `Order`, `OrderItem`, and `Product`. The business model might have these relationships:

```mermaid
flowchart TD
    C[Customer] -->|orders: 1..n| O[Order]
    O -->|customer: 1| C
    O -->|items: 1..n| I[OrderItem]
    I -->|product: 1| P[Product]
```

The diagram illustrates business relationships. When designing the API, you must decide how clients access each relationship. For example:

| Relation | Source resource | Target resource | Meaning |
| --- | --- | --- | --- |
| `customer` | Order | Customer | Customer who owns the order |
| `orders` | Customer | Collection of Order | The customer's orders |
| `items` | Order | Collection of OrderItem | Line items in the order |
| `product` | OrderItem | Product | Product referenced by the line item |

Relations are part of the API contract. Their names and meanings should be stable, clear, and used consistently across responses. A client may not need to know how actual URIs are structured if it can start from a known resource and follow the provided relations.

Resource relationships are not synonymous with database foreign keys. A relationship may be aggregated from multiple sources, traverse another service, or exist only at the business level. Conversely, not every internal foreign key needs to be exposed as a public link. The API should express relationships that are meaningful to clients and business workflows.

## 2. Representing Relationships with Links

A common approach is to return the URI of the related resource as a link. For example, an order representation can contain links to the customer and the list of line items:

```json
{
  "id": "ORD-2048",
  "status": "PROCESSING",
  "total": 890000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-2048"
    },
    "customer": {
      "href": "https://api.example.test/customers/C-105"
    },
    "items": {
      "href": "https://api.example.test/orders/ORD-2048/items"
    }
  }
}
```

The client reads the `customer` relation to access the associated customer, or `items` to retrieve the line items. A link does not need to carry the full data of the target resource. When the client needs customer details, it follows the `customer` link and receives the customer representation via a separate request.

A link typically includes:

- `href`: the target URI the client can access.
- `rel`: the relation name describing the link's role in the current representation.
- Optional format or library attributes, such as `type`, `title`, `hreflang`, or other metadata where appropriate.

The `self` relation points to the resource currently being represented. Other relations express relationships to related resources or navigation capabilities. Prefer standard relations that already carry the right meaning, such as `next` and `prev` for pagination. For domain-specific relationships such as `customer` or `items`, the API can use custom names and must document their semantics in the contract documentation.

## 3. One-to-Many Relationships and Collection Resources

A one-to-many relationship is typically represented by a link to a collection. For example, a customer can expose an `orders` relation pointing to the list of orders:

```json
{
  "id": "C-105",
  "name": "Nguyen An",
  "_links": {
    "self": {
      "href": "https://api.example.test/customers/C-105"
    },
    "orders": {
      "href": "https://api.example.test/customers/C-105/orders"
    }
  }
}
```

The collection accessed through the `orders` relation can return items with their own `self` links:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-2048",
        "status": "PROCESSING",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-2048"
          }
        }
      },
      {
        "id": "ORD-2051",
        "status": "SHIPPED",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-2051"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/customers/C-105/orders"
    }
  }
}
```

In HAL, `_embedded` is used to include representations of related resources in the response. A collection can be paginated and provide `next`, `prev`, or `first`, `last` links depending on API policy. Including a large list directly inside the customer response is usually inappropriate; a link to the collection lets clients load data on demand, apply filters, and paginate.

## 4. Link or Embedded Resource?

Not every relationship needs target resource data embedded inside the source representation. There are two main options:

| Representation style | Characteristics | Best suited when |
| --- | --- | --- |
| Link to resource | Response provides URI and relation; client makes another request when target data is needed | Target resource is large, changes independently, is paginated, or is reused in many places |
| Embedded resource | Response contains the related resource's representation inside `_embedded` | Clients usually need related data at the same time and embedded data has reasonable size |

For example, an order representation can embed a customer summary containing display name and customer code while still providing a `customer` link to the full customer resource. This lets the UI display immediately while preserving a navigation path to the authoritative resource.

When deciding whether to embed, consider response size, data freshness, how often clients need the related data, and cacheability. Embedded data can become stale relative to the authoritative resource. If clients need to act on the target resource or need fresh data, a separate link is usually clearer. If you embed a large collection, the response becomes heavy and hard to paginate.

Links and embedding are also not mutually exclusive. A representation can include `_embedded` to provide summary data while also providing links with the same or another relation so clients can access the resource independently per the media type contract.

## 5. Building Resource Relationships with Spring HATEOAS

Spring HATEOAS lets you attach links to `EntityModel`, `CollectionModel`, or custom types extending `RepresentationModel`. With Spring MVC, `linkTo(...)` and `methodOn(...)` derive URIs from controller mappings.

For example, a controller returning an order with links to the customer and line items:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable String id) {
        OrderView order = orderService.findViewById(id);

        return EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer"),
                linkTo(methodOn(OrderItemController.class)
                        .allForOrder(id)).withRel("items"));
    }
}
```

In the example, `customerId()` retrieves the related customer identifier from the view model. `CustomerController.one(...)` and `OrderItemController.allForOrder(...)` are handlers assumed to have corresponding mappings in the application. `withRel("customer")` and `withRel("items")` name the relations clients will use for discovery.

If a target controller's URI changes, Spring HATEOAS can regenerate links according to the updated mapping when the application is updated. This avoids duplicating URI strings in multiple places. Relations must still keep stable semantics so clients continue to understand the response.

## 6. Representing Collections and Relationships in an Assembler

When the same resource type appears across multiple endpoints, `RepresentationModelAssembler` helps centralize representation and link creation logic. For example, an order assembler can always add `self` and `customer`, then add other relations depending on state:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        EntityModel<OrderView> model = EntityModel.of(order,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer"),
                linkTo(methodOn(OrderItemController.class)
                        .allForOrder(order.id())).withRel("items"));

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
```

This example illustrates link organization; the referenced controllers and methods must exist in the application. `canBeCancelled()` is an illustrative business rule. The cancellation endpoint must still authenticate, authorize, and re-verify current state when receiving requests. Links only help clients discover capabilities; they do not replace server-side checks.

For collections, you can wrap each item with the assembler and construct a `CollectionModel`:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

CollectionModel<EntityModel<OrderView>> model =
        CollectionModel.of(orders.stream()
                .map(orderAssembler::toModel)
                .toList());
```

Then add the collection's `self` link or pagination links such as `next` and `prev` if the endpoint supports pagination. Pagination link generation should use the API's exact pagination parameters so the next URI preserves active filters and sort order.

## 7. Resource Relationships and URI Design

URIs often reflect part of the relationship structure, but relationships should not be inferred solely from paths. For example, `/customers/C-105/orders` expresses the orders collection in the context of a customer. This is a reasonable design choice when querying orders scoped to a customer is a primary use case.

However, an order can still be a standalone resource with URI `/orders/ORD-2048`. The two URIs serve different purposes:

- `/orders/ORD-2048` directly identifies the order.
- `/customers/C-105/orders` identifies the collection of orders in the customer's context.

Link relations connect these resources according to business semantics. A client can start at the customer, follow `orders` to obtain the collection, and then follow an item's `self` link to open an order. From the order, the client can follow `customer` back to the customer.

When designing nested URIs, avoid overly deep paths such as `/customers/{customerId}/orders/{orderId}/items/{itemId}/product`. Deep paths expose internal structure and make changing relationships difficult. You can provide standalone URIs for resources that need direct access, then use hypermedia links to express relationships among them.

## 8. Design Decisions to Consider

**Lifecycle and ownership:** if a child resource has no independent meaning outside its parent, a nested endpoint may fit. If the child resource has its own lifecycle, is referenced from multiple places, or needs independent access, consider giving it its own URI.

**Relation consistency:** use one relation for the same meaning across the entire API. Avoid alternating between `customer`, `owner`, and `client` across controllers when all refer to the same customer relationship.

**Authorization:** seeing a link to a resource does not mean the current user is permitted to access it. The server must check permissions on every request to the target resource as well as collection operations.

**Large datasets and pagination:** for one-to-many relationships that may hold thousands of items, provide a link to a paginated collection instead of embedding everything inside the parent resource.

**Concurrent updates:** returned relationships may change after the response is produced. Clients must handle cases where the target resource was deleted, the relationship changed, or an action is no longer valid when following a link.

**Contract stability:** URIs can change when needed, but relations and their meanings must be preserved or evolved along an intentional compatibility path. Clients should follow links instead of constructing URIs from unpublished conventions.

## 9. Testing Resource Relationships

Tests should verify both the presence and semantics of links. With Spring MVC, `MockMvc` can call the endpoint and assert on the JSON response. For example, assertions can verify:

```java
mockMvc.perform(get("/orders/ORD-2048")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.customer.href").exists())
    .andExpect(jsonPath("$._links.items.href").exists());
```

This is an illustrative snippet; real tests require mocks or test fixtures for `OrderService` and application configuration that produces HAL. Beyond checking link existence, verify:

- Relations have the exact expected names and target URIs.
- Following the `customer` link returns the order's actual customer.
- Following the `items` link returns the line-item collection belonging to that order.
- Each item in the collection has a valid `self` link.
- Large collections include pagination links and preserve required filters.
- Unauthorized users receive appropriate errors when accessing target resources, even if the link URI is known.
- When relationships or business states change, the updated representation accurately reflects currently available links.

An API with well-designed resource relationships helps clients explore business structure step by step. Spring HATEOAS supplies the abstractions to expose those relationships in representations, while choosing resources, relations, URIs, and embedding strategies remains an API design decision.
