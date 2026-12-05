# Self Links in Nested Resources

A resource can exist within the context of a parent resource. For example, an order (`Order`) contains multiple line items (`OrderItem`), a project contains tasks, or a post contains comments. When an API represents a child resource, its self link must accurately identify that child resource within the context published by the API.

With Spring HATEOAS, you can build a self link for a child resource using `linkTo(...)` and `methodOn(...)` by passing both the parent resource identifier and the child resource identifier into the controller method. If the route is `/api/orders/{orderId}/items/{itemId}`, a line item's link must contain the exact `orderId` and `itemId`. The link to the collection `/api/orders/{orderId}/items` and the link to the parent order `/api/orders/{orderId}` are separate relations, not the line item's self link.

## Identifying each resource level accurately

Suppose order `o-42` contains two line items `i-17` and `i-18`. The API has three levels of addresses:

| Resource | Example URI | Relation when linked |
| --- | --- | --- |
| Parent order | `/api/orders/o-42` | `order`, or `self` when representing the order |
| Order's line-item collection | `/api/orders/o-42/items` | `items` when linked from the order; `self` when representing the collection |
| Individual line item | `/api/orders/o-42/items/i-17` | `self` when representing the line item |

Navigation diagram:

```mermaid
flowchart TD
    O[Order o-42] -->|items| C[Collection OrderItems]
    C --> I1[OrderItem i-17]
    C --> I2[OrderItem i-18]
    I1 -->|order| O
    I2 -->|order| O
```

The self link changes depending on the current representation. In the order response, `self` points to the order; in the line-item collection response, `self` points to the collection; in the representation of `i-17`, `self` points to line item `i-17` itself. Never use the parent's or collection's self link as a child item's self link.

## Designing routes for nested resources

A nested route expresses that the child item is accessed within the scope of the parent item:

```text
GET /api/orders/{orderId}/items/{itemId}
GET /api/orders/{orderId}/items
```

`orderId` identifies the order; `itemId` identifies the line item within that order. This design is useful when a line item has no independent meaning outside an order or when line-item IDs are only unique within an order.

A controller can define the detail endpoint as follows:

```java
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderItemController {

    private final OrderItemService service;
    private final OrderItemResourceAssembler assembler;

    OrderItemController(
            OrderItemService service,
            OrderItemResourceAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{orderId}/items/{itemId}",
            produces = MediaTypes.HAL_JSON_VALUE)
    OrderItemResource one(
            @PathVariable UUID orderId,
            @PathVariable UUID itemId) {
        OrderItem item = service.findItem(orderId, itemId);
        return assembler.toModel(orderId, item);
    }
}
```

The critical detail is that `findItem(orderId, itemId)` must retrieve the line item belonging to that exact order. For example, the repository layer can query with both `item.id = itemId` and `item.order.id = orderId`. If the line item exists but belongs to a different order, the endpoint must not return a representation under the current order's URI.

Verifying the parent-child relationship in the service layer ensures nested URIs have consistent semantics. Putting both IDs into a link without checking the actual relationship could produce a self link pointing to a resource that does not belong to the stated parent.

## Building a resource model for child items

The line item resource model carries public data along with links to itself and the parent order:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "orderItem", collectionRelation = "orderItems")
public class OrderItemResource extends RepresentationModel<OrderItemResource> {

    private final UUID id;
    private final String productCode;
    private final int quantity;

    public OrderItemResource(UUID id, String productCode, int quantity) {
        this.id = id;
        this.productCode = productCode;
        this.quantity = quantity;
    }

    public UUID getId() {
        return id;
    }

    public String getProductCode() {
        return productCode;
    }

    public int getQuantity() {
        return quantity;
    }
}
```

`@Relation` specifies the item and collection relation names when line items are embedded in HAL. It does not create a self link; the assembler is responsible for adding links to the resource model. `OrderItemResource` also does not need to hold the entire `Order` entity or JPA relationships. Needed fields can be copied explicitly from the domain object to the resource.

## Creating a self link with both parent ID and child ID

The assembler must accept `orderId` alongside `OrderItem`, because the nested route requires both parameters. Example:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.stereotype.Component;

@Component
class OrderItemResourceAssembler {

    OrderItemResource toModel(UUID orderId, OrderItem item) {
        OrderItemResource resource = new OrderItemResource(
                item.getId(), item.getProductCode(), item.getQuantity());

        resource.add(linkTo(methodOn(OrderItemController.class)
                .one(orderId, item.getId())).withSelfRel());

        resource.add(linkTo(methodOn(OrderController.class)
                .one(orderId)).withRel("order"));

        return resource;
    }
}
```

In this example:

- `one(orderId, item.getId())` is the controller method that reads a line item within the parent order's scope.
- `withSelfRel()` marks that URI as the line item's self link.
- `one(orderId)` on `OrderController` creates the `order` link so clients can navigate back to the parent order.

The assembler accepts the parent ID explicitly instead of inferring it from a URL or concatenating strings. If you implement `RepresentationModelAssembler<OrderItem, OrderItemResource>`, the standard `toModel(item)` method only accepts the item; you can add an overloaded method accepting the parent ID as shown above, or design the model/service so the parent context is supplied explicitly. Avoid hiding the parent ID in global variables or implicit request state.

## Returning the child collection and a self link per item

The collection endpoint uses the nested route and returns `CollectionModel<OrderItemResource>`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

// Place inside the OrderItemController declared above.
@GetMapping(value = "/{orderId}/items", produces = MediaTypes.HAL_JSON_VALUE)
CollectionModel<OrderItemResource> items(@PathVariable UUID orderId) {
    List<OrderItemResource> resources = service.findItems(orderId).stream()
            .map(item -> assembler.toModel(orderId, item))
            .toList();

    return CollectionModel.of(resources,
            linkTo(methodOn(OrderItemController.class).items(orderId)).withSelfRel(),
            linkTo(methodOn(OrderController.class).one(orderId)).withRel("order"));
}
```

The collection has a self link to `/api/orders/{orderId}/items`. Each element in the collection has a self link to `/api/orders/{orderId}/items/{itemId}` and an `order` link back to the parent. Thus, clients can navigate from the order to the line-item collection, and from the collection to a specific line item.

In `OrderController`, you can publish the link to the child collection directly in the order's representation:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping(value = "/{orderId}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderDto> one(@PathVariable UUID orderId) {
        Order order = service.findById(orderId);
        OrderDto dto = new OrderDto(order.getId(), order.getStatus().name());

        return EntityModel.of(dto,
                linkTo(methodOn(OrderController.class)
                        .one(orderId)).withSelfRel(),
                linkTo(methodOn(OrderItemController.class)
                        .items(orderId)).withRel("items"));
    }
}
```

The snippet above illustrates the `items` link from the parent resource to the child collection. `OrderDto` is an example DTO containing order ID and status; `Order`, `OrderService`, `OrderItem`, and `OrderItemService` represent the application's domain and service layers. When integrating into a real project, controllers and assemblers should use your project's actual services, DTOs, and constructors.

## HAL shape of a nested resource

The line-item collection response can look like this:

```json
{
  "_embedded": {
    "orderItems": [
      {
        "id": "i-17",
        "productCode": "KB-100",
        "quantity": 2,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/o-42/items/i-17"
          },
          "order": {
            "href": "https://shop.example/api/orders/o-42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42/items"
    },
    "order": {
      "href": "https://shop.example/api/orders/o-42"
    }
  }
}
```

`_embedded.orderItems` holds the line items. The self link inside each item identifies that item itself; the outer self link identifies the collection. The `order` link lets clients return to the parent resource. These three link types serve distinct roles and should not be used interchangeably.

## Nested URI or canonical URI?

Not every child resource needs a self URI nested inside the parent's URI. Choose the URI based on identity and domain lifecycle:

| Design choice | Example item self URI | Suitable when |
| --- | --- | --- |
| Nested URI | `/api/orders/{orderId}/items/{itemId}` | The item only makes sense within an order or identifying the item requires parent context. |
| Canonical URI | `/api/order-items/{itemId}` | The item has an independent identity and is referenced or manipulated from multiple contexts. |

If you use a canonical URI, the collection can still be accessed via `/api/orders/{orderId}/items`, while each item's self link points to `/api/order-items/{itemId}`. The item can still provide an `order` link back to the parent order. This is helpful when a resource can be linked from multiple parents or has its own lifecycle.

If you use a nested URI, moving an item to a different parent can change its identifying URI. Clients then need to read the new self link from the representation after the move. If an item's URI must remain stable across parent-child changes, consider a canonical URI.

## Checking parent-child scope

A nested self link is only valid when the item genuinely belongs to the parent in the URI. The endpoint must verify this relationship on every request. For example, the service can query by both `orderId` and `itemId` and throw `NotFound` if no match exists within that order's scope:

```java
OrderItem findItem(UUID orderId, UUID itemId) {
    return repository.findByIdAndOrderId(itemId, orderId)
            .orElseThrow(() -> new OrderItemNotFoundException(itemId));
}
```

The repository method name depends on how your data layer maps entities. What matters is ensuring the query enforces both conditions, or the service checks `item.getOrder().getId().equals(orderId)` before returning data. Never look up an item solely by ID and construct a URL using a client-supplied parent ID.

Checking scope also prevents information leakage. If the item does not belong to the parent or the user lacks permission, the server must return a response consistent with its security policy and avoid emitting links that imply the item belongs to that parent.

## Testing self links in nested resources

MockMvc can verify the collection's self link, each item's self link, and the link back to the parent:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderItemControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void nestedItemsHaveSelfLinksInParentScope() throws Exception {
        String orderId = "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042";
        String itemId = "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10017";

        mockMvc.perform(get("/api/orders/{orderId}/items", orderId)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/api/orders/" + orderId + "/items")))
                .andExpect(jsonPath("$._embedded.orderItems[0]._links.self.href")
                        .value(endsWith("/api/orders/" + orderId + "/items/" + itemId)))
                .andExpect(jsonPath("$._embedded.orderItems[0]._links.order.href")
                        .value(endsWith("/api/orders/" + orderId)));
    }

    @Test
    void itemCannotBeReadThroughAnotherOrder() throws Exception {
        mockMvc.perform(get("/api/orders/{orderId}/items/{itemId}",
                        "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10099",
                        "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10017")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isNotFound());
    }
}
```

The test fixture must set up an order containing the stated item ID and another order that does not contain that item. The first test verifies the HAL link structure; the second verifies that the server enforces the parent-child boundary. If the API uses canonical URIs, replace the self `href` assertion with the canonical URI and verify that the `order` link still points to the appropriate parent.

Common mistakes:

| Mistake | Consequence | How to fix |
| --- | --- | --- |
| Item's self link points to the collection URI | Clients cannot access the item directly. | Build the link to the detail method with both parent ID and child ID. |
| Missing parent ID in the nested link | The URI cannot identify the item's proper context. | Pass the parent ID explicitly to the assembler. |
| Looking up the child by ID alone | The item can be accessed through an unrelated parent. | Query or verify parent and child together. |
| Using the parent's self link for the item | Clients confuse resource identities. | Build a dedicated self link for each representation. |
| Using a nested URI for an item with an independent lifecycle | The item's URI changes when moved to another parent. | Consider a canonical URI and an `order` relation link. |

## Design principles

- Clarify whether a nested resource has a parent-dependent identity or its own canonical URI.
- Build the item's self link from the detail controller method, passing both parent ID and child ID when required by the route.
- Keep the parent link and collection link as separate relations.
- Ensure the service verifies that the item belongs to the parent before returning a representation.
- Build links inside an assembler or resource mapper with explicit parent context.
- Test both the nested item's `href` and the case where an item does not belong to the parent.

Self links in nested resources help clients accurately identify each child resource in a hierarchy. When URIs, relations, and parent-child rules are designed consistently, clients can move from a parent resource to a child collection, open individual items, and navigate back to the parent without assembling URLs manually.
