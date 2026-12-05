# Nested Resources

In a REST API, a **nested resource** is a resource accessed in the context of a parent resource. For example, line items belonging to an order can be accessed at `/orders/{orderId}/items`, while a specific line item inside that order can be accessed at `/orders/{orderId}/items/{itemId}`. The URI structure expresses the relationship between the parent resource and the child resource.

Spring HATEOAS helps the API expose this relationship through hypermedia links. Controllers can use nested mappings, assemblers build links to items and collections, and clients discover `items`, `order`, `product`, or `self` links from responses. When designing nested resources, clarify ownership between parent and child, which URI identifies the resource, and whether data is embedded in responses or linked.

## 1. What Is a Nested Resource?

Suppose an e-commerce system has `Order` and `OrderItem` resources. An order has many line items; each line item only has meaning within the scope of that order. The API can represent this relationship as:

```text
/orders/{orderId}
/orders/{orderId}/items
/orders/{orderId}/items/{itemId}
```

Meaning of these URIs:

| URI | Resource accessed |
| --- | --- |
| `/orders/ORD-101` | A single order |
| `/orders/ORD-101/items` | Collection of line items belonging to order ORD-101 |
| `/orders/ORD-101/items/ITEM-7` | Line item ITEM-7 in the context of order ORD-101 |

Nested resources express relationship context via paths. When a client accesses `/orders/ORD-101/items/ITEM-7`, the server must verify that `ITEM-7` actually belongs to `ORD-101`. Checking only that `itemId` exists is insufficient when the same endpoint can receive arbitrary `orderId` values.

## 2. When Should You Use Nested URIs?

Nested URIs fit well when child resources are managed or interpreted within the scope of a parent resource. Examples include:

- `/customers/{customerId}/addresses`: addresses managed within a customer profile.
- `/projects/{projectId}/tasks`: tasks belonging to a project.
- `/orders/{orderId}/items`: line items comprising an order.
- `/accounts/{accountId}/transactions`: transactions within an account's scope.

Consider the degree of dependency of the child resource:

| Characteristic | Usually appropriate design |
| --- | --- |
| Child has no independent meaning and is always accessed through parent | Use nested URIs |
| Child has a stable identifier and is referenced by multiple parents | Give child its own URI while providing relationship links from parents |
| Child can be moved from one parent to another | Consider an independent canonical URI so moving relationships does not alter primary identity |
| Relationship spans many levels without intermediate levels adding meaning | Use shorter URIs and express relationships with links |

Nesting is not a goal in itself. Do not nest URIs across many levels just because the database model has many relationships. Paths should convey useful context to clients and help the server bound operation scope cleanly.

## 3. Nested URIs Do Not Mean Embedded Resources

These two concepts are often confused:

- **Nested URI** describes how a resource is addressed, such as `/orders/ORD-101/items/ITEM-7`.
- **Embedded representation** describes another resource's data placed directly inside a response, such as HAL `_embedded`.

A nested resource can be returned independently via a nested URI without embedding its data in the parent response. Conversely, a resource response can embed related data even when the embedded resource has an independent URI.

For example, an order response might only provide a link to its line-item collection:

```json
{
  "id": "ORD-101",
  "status": "PROCESSING",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-101"
    },
    "items": {
      "href": "https://api.example.test/orders/ORD-101/items"
    }
  }
}
```

The client follows the `items` link to fetch the collection separately. Another response might embed line items inside `_embedded.items`. Choosing links or embedding depends on data size, navigation patterns, change frequency, and the API contract.

## 4. Designing Parent-Child Relationships

Before creating controllers and links, define the relationship rules:

1. Which parent owns or contains the child?
2. Can the child exist independently, or does it only make sense inside the parent?
3. Can the child be moved to another parent?
4. When the parent is deleted, is the child deleted, archived, or retained?
5. Does access to the child depend on access to the parent?
6. Does the API need a separate canonical URI for the child?

For example, `OrderItem` is a line item within an order. A common design treats line items as owned by the order, routing all updates/deletes through URIs containing both `orderId` and `itemId`. The service must verify that relationship within the same query or business flow.

If `Product` is referenced by many line items, do not create a URI like `/orders/{orderId}/items/{itemId}/product` as if the product were a child owned exclusively by the line item. You can provide a `product` relation pointing to the canonical URI `/products/{productId}`.

## 5. Declaring Controllers for Nested Resources

Spring MVC allows placing a prefix with path variables at the class level using `@RequestMapping`. Example controller managing line items inside an order:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders/{orderId}/items")
class OrderItemController {

    private final OrderItemService itemService;
    private final OrderItemModelAssembler assembler;

    OrderItemController(
            OrderItemService itemService,
            OrderItemModelAssembler assembler) {
        this.itemService = itemService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderItemRepresentation>> allForOrder(
            @PathVariable("orderId") UUID orderId) {
        return assembler.toCollectionModel(
                orderId, itemService.findAllForOrder(orderId));
    }

    @GetMapping("/{itemId}")
    EntityModel<OrderItemRepresentation> one(
            @PathVariable("orderId") UUID orderId,
            @PathVariable("itemId") UUID itemId) {
        return assembler.toModel(
                itemService.getRequired(orderId, itemId));
    }
}
```

The class-level mapping establishes the parent context. The `allForOrder(...)` handler serves the collection; the `one(...)` handler serves a single child within that collection. The service accepts both `orderId` and `itemId` when retrieving an item to ensure the child belongs to the right parent.

`OrderItemService`, `OrderItemModelAssembler`, and the DTOs in the example are application components that must be implemented. The controller is responsible for binding path variables and dispatching requests; relationship and permission checks should reside in the service or appropriate business layer.

## 6. Building Links for Nested Resources with WebMvcLinkBuilder

When generating links in Spring HATEOAS, `WebMvcLinkBuilder` can reference controller handlers and supply all path variables:

The DTO type can declare relations for embedded collections so HAL uses the name `items`:

```java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "item", collectionRelation = "items")
public record OrderItemRepresentation(UUID id, String sku, int quantity) {

    static OrderItemRepresentation from(OrderItem item) {
        return new OrderItemRepresentation(
                item.getId(), item.getSku(), item.getQuantity());
    }
}
```

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderItemModelAssembler implements
        RepresentationModelAssembler<OrderItem, EntityModel<OrderItemRepresentation>> {

    @Override
    public EntityModel<OrderItemRepresentation> toModel(OrderItem item) {
        return EntityModel.of(
                OrderItemRepresentation.from(item),
                linkTo(methodOn(OrderItemController.class)
                        .one(item.getOrderId(), item.getId())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .one(item.getOrderId())).withRel("order"),
                linkTo(methodOn(ProductController.class)
                        .one(item.getProductId())).withRel("product"));
    }
}
```

The assembler creates three links:

- `self` pointing to the line item via the nested URI.
- `order` pointing back to the parent resource.
- `product` pointing to the product referenced by the line item.

`methodOn(...)` creates a proxy describing the handler invocation so Spring HATEOAS can read mappings and construct URIs; it does not execute the controller's business logic. For a controller mapped with `@RequestMapping("/orders/{orderId}/items")` and `@GetMapping("/{itemId}")`, calling `one(orderId, itemId)` supplies values for both path variables.

`OrderController` and `ProductController` need corresponding `one(...)` handlers. If the application uses WebFlux, choose `WebFluxLinkBuilder` and compose reactive results according to WebFlux patterns.

## 7. Links at the Nested Collection Level

The collection of line items is also a resource that can have a `self` link and a link back to the parent. Because the collection may be empty, pass `orderId` explicitly into the model-building method instead of inferring it from the first element:

```java
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

CollectionModel<EntityModel<OrderItemRepresentation>> toCollectionModel(
        UUID orderId, List<OrderItem> items) {

    List<EntityModel<OrderItemRepresentation>> content = items.stream()
            .map(this::toModel)
            .collect(Collectors.toList());

    return CollectionModel.of(content,
            linkTo(methodOn(OrderItemController.class)
                    .allForOrder(orderId)).withSelfRel(),
            linkTo(methodOn(OrderController.class)
                    .one(orderId)).withRel("order"));
}
```

Here, `orderId` is required context for the collection, even when the collection has no items yet. `toModel(...)` is the assembler method shown in the previous section.

## 8. HAL Representation for Nested Resources

An individual returned line item can be serialized in HAL as follows:

```json
{
  "id": "ITEM-7",
  "sku": "SKU-RED-01",
  "quantity": 2,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-101/items/ITEM-7"
    },
    "order": {
      "href": "https://api.example.test/orders/ORD-101"
    },
    "product": {
      "href": "https://api.example.test/products/PROD-9"
    }
  }
}
```

The nested collection can have this structure:

```json
{
  "_embedded": {
    "items": [
      {
        "id": "ITEM-7",
        "sku": "SKU-RED-01",
        "quantity": 2,
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-101/items/ITEM-7"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/ORD-101/items"
    },
    "order": {
      "href": "https://api.example.test/orders/ORD-101"
    }
  }
}
```

`_embedded.items` holds item representations; `_links.self` at the root points to the nested collection. Each item's `self` link points to that specific child resource. The `items` relation name should remain stable in the API contract; customize the collection relation with `@Relation` on the representation type when needed.

## 9. Nested URIs and Canonical Child URIs

A child may be accessible via a nested URI while also having its own canonical URI. For example:

```text
/orders/ORD-101/items/ITEM-7
/order-items/ITEM-7
```

The first URI expresses the child in the context of an order. The second URI identifies the line item independently. You can expose both links if the application needs access from both contexts:

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderItemRepresentation> model = EntityModel.of(
        OrderItemRepresentation.from(item),
        linkTo(methodOn(OrderItemController.class)
                .one(item.getOrderId(), item.getId())).withSelfRel(),
        linkTo(methodOn(OrderItemResourceController.class)
                .one(item.getId())).withRel("canonical"));
```

In this example, `self` represents the nested address currently being used; the `canonical` relation points to the child's standalone URI. The `canonical` relation name is a custom relation in this contract; document it so clients understand it.

If a child can move between parents, decide which URI is the stable identifier. If only a nested URI exists, changing parents alters the child's URI. If the child has an independent identifier, the canonical URI can stay stable while parent relationships change.

You do not always need to expose both URI forms. Provide multiple addresses only when they represent meaningful business access patterns, avoiding unnecessary aliases.

## 10. Ownership Rules and Preventing Cross-Parent Access

With nested resources, a critical risk is a client swapping `orderId` in the URI while keeping `itemId` to try accessing a line item from another order. This is an ownership-check or object-level access control flaw.

Do not write a service that queries solely by `itemId`:

```java
// Insufficient to confirm the item belongs to the order in the URI.
OrderItem item = repository.findById(itemId).orElseThrow();
```

Query by both parent and child:

```java
OrderItem getRequired(UUID orderId, UUID itemId) {
    return repository.findByOrderIdAndId(orderId, itemId)
            .orElseThrow(OrderItemNotFoundException::new);
}
```

The repository method name illustrates Spring Data JPA; with reactive repositories or other persistence layers, apply the same query-scoping principle. If no matching relationship is found, the API returns a consistent policy response, usually `404 Not Found` or an access-denied response matching security requirements.

Beyond checking parent-child membership, the server must still authenticate callers and check permissions on both parent and child. Having `self`, `items`, or `delete` links in a response grants no access permission and does not replace endpoint authorization.

## 11. HTTP Operations on Nested Resources

A nested collection can support familiar operations:

| Request | Common meaning |
| --- | --- |
| `GET /orders/{orderId}/items` | List line items of the order |
| `POST /orders/{orderId}/items` | Add a line item to the order |
| `GET /orders/{orderId}/items/{itemId}` | Retrieve a single line item within the order |
| `PUT /orders/{orderId}/items/{itemId}` | Replace the line item representation if permitted by the API |
| `PATCH /orders/{orderId}/items/{itemId}` | Partially update the line item |
| `DELETE /orders/{orderId}/items/{itemId}` | Remove the line item from the order if business rules allow |

When creating a child via `POST` to the collection, the response typically returns `201 Created` and a `Location` header pointing to the new resource's URI. You can use the self link produced by the assembler as the Location value. If the API returns the representation with links, clients can continue navigating immediately after creation.

Update and delete operations must verify the child belongs to the exact parent in the URI. If children cannot move between parents, `orderId` in the URI is part of the required context. If moving is allowed, define a dedicated endpoint and semantics so ordinary updates do not accidentally change ownership.

## 12. Paginating Nested Collections

Nested collections can grow large, so they should support pagination and filtering just like top-level collections:

```http
GET /orders/ORD-101/items?page=0&size=20&sort=sku,asc
Accept: application/hal+json
```

Paged responses should preserve the parent path along with query parameters in `self`, `next`, and `prev` links. For example:

```text
/orders/ORD-101/items?page=1&size=20&sort=sku,asc
```

With Spring Data, you can use `PagedResourcesAssembler` to convert `Page<OrderItem>` into `PagedModel<EntityModel<OrderItemRepresentation>>`. The per-item assembler still generates nested self links containing both `orderId` and `itemId`; the page assembler creates collection-level navigation links. Test to ensure next-page links do not drop the parent path, filters, or sort criteria.

## 13. Testing Nested Resources and Hypermedia Links

Tests should confirm nested mappings, parent-child relationships, and serialized links. With Spring MVC, you can use `MockMvc`:

```java
mockMvc.perform(get("/orders/{orderId}/items/{itemId}", orderId, itemId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/" + orderId + "/items/" + itemId)))
    .andExpect(jsonPath("$._links.order.href")
            .value(org.hamcrest.Matchers.endsWith("/orders/" + orderId)));
```

Testing the collection:

```java
mockMvc.perform(get("/orders/{orderId}/items", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.order.href").exists())
    .andExpect(jsonPath("$._embedded.items[0]._links.self.href").exists());
```

These test snippets assume the application has HAL configured, populated data, and appropriate assemblers. Beyond happy-path cases, test:

- `orderId` does not exist.
- `itemId` does not exist.
- `itemId` exists but belongs to a different `orderId`.
- User lacks permission to access the parent or child.
- An empty collection still generates the proper self link based on `orderId`.
- `POST` creating a child returns `201 Created` and the right Location.
- Pagination links preserve the parent path, filters, and sort order.
- `_embedded.items` and the `order` relation remain consistent.

## 14. Common Pitfalls

**Nesting URIs too deeply:** paths become long and tightly coupled to internal relationship structures. Only nest when the parent supplies meaningful context; use links for other relationships.

**Confusing nested URIs with embedded resources:** nesting describes addressing; embedding describes data included inline in responses. Make each decision separately.

**Checking only the child ID:** the child might belong to another parent. Query and verify by both parent ID and child ID.

**Omitting a link back to the parent:** clients can reach the child yet struggle to discover the parent resource. Consider an `order` relation or another suitable relation.

**Taking the parent ID from the first collection element:** an empty collection has no element from which to infer context. Pass the parent ID separately when building the collection.

**Assuming a nested URI is always the canonical URI:** if a child has an independent identity or can move across parents, define a stable address and expose appropriate links.

**Having clients build URIs manually:** clients should follow `items`, `self`, and server-published relations instead of hardcoding nested path templates.

## 15. Nested Resource Design Checklist

- Clarify the semantics and lifecycle of parent-child relationships.
- Use nested URIs only when parent context adds value for clients or business logic.
- Keep URI depth reasonable and avoid mechanically mirroring database schemas.
- Distinguish nested URIs from HAL `_embedded`.
- Use class-level `@RequestMapping` and explicit path variables for nested controllers.
- Build links with `WebMvcLinkBuilder`/`methodOn` supplying both parent ID and child ID.
- Provide a link back to the parent and links to related resources when useful.
- Pass parent ID explicitly when constructing collections so empty collections are handled properly.
- Verify child ownership by the parent in the service and enforce access control at endpoints.
- Preserve parent path, filters, sort order, and page in navigation links.
- Define a canonical URI if the child can be accessed or moved independently.
- Test mappings, relations, URIs, empty collections, and cross-parent access.

Nested resources help a REST API express parent-child relationships through semantic URIs and hypermedia links. When paths reflect real business boundaries, assemblers create links at the proper levels, and the server validates parent-child ownership on every request, clients can discover related resources without guessing endpoint structures.
