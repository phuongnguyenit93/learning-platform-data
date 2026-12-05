# Resource Collections

In a REST API, a **resource collection** is a resource that represents a group of resources of the same type or sharing a domain criterion. For example, `/orders` can represent the collection of orders; `/customers/C-105/orders` represents the orders belonging to a customer. A client accesses the collection to browse, filter, or retrieve elements, and can then navigate to each individual resource.

Spring HATEOAS provides `CollectionModel<T>` to represent a hypermedia collection. This model contains the element representations and can carry collection-level links such as `self`, `next`, `prev`, or `create`. Each element can also have its own links such as `self`, `customer`, or `cancel`. Thus, the response describes both the collection and how the client continues interacting with each resource.

## 1. A Collection Is a Resource

A collection is not just a JSON array. It has a URI, can have its own state and access rules, and can provide navigation links. For example, an orders collection can support:

- Listing the orders that the current user is allowed to view.
- Filtering by status, creation date, or customer.
- Paginating and sorting the results.
- Navigating to individual orders.
- Initiating a new order if the API advertises that action.

You can visualize the structure as follows:

```mermaid
flowchart TD
    C[Orders collection] -->|self| C
    C -->|next / prev| C
    C -->|contains| O1[Order 101]
    C -->|contains| O2[Order 102]
    O1 -->|self| O1
    O1 -->|customer| U[Customer]
    O2 -->|self| O2
```

The collection and its elements are two different levels of representation. The `next` link belongs to the collection because it navigates between pages of the same collection. Each order's `self` link belongs to the order's representation because it points to that specific element.

## 2. Why Use CollectionModel?

If a controller returns `List<OrderDto>`, Spring MVC can serialize the list into a JSON array. This works for simple APIs, but the array itself has no standardized place to attach collection-level links. Clients have to rely on external URI conventions to know the next page or how to return to the collection.

`CollectionModel<T>` solves this by wrapping representations as elements and allowing links to be added at the collection level. In Spring HATEOAS, `T` must be a representation type extending `RepresentationModel<?>`, such as `EntityModel<OrderRepresentation>` or a custom model.

| Return Type | Primary Content | Hypermedia Capability |
| --- | --- | --- |
| `List<OrderDto>` | List of DTOs | No Spring HATEOAS API to attach collection links directly |
| `CollectionModel<EntityModel<OrderDto>>` | Collection of elements that can carry links | Has collection-level links and per-element links |
| `PagedModel<EntityModel<OrderDto>>` | Collection with additional pagination metadata | Has navigation links along with page information |

`CollectionModel` is appropriate for a general collection. When you need to describe the page number, page size, and total number of elements, you can use `PagedModel` or integrate with Spring Data to build a paged representation.

## 3. Creating a Basic CollectionModel

Suppose the application has `Order` as a domain object and `OrderRepresentation` as the public DTO:

```java
import java.util.UUID;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(UUID id, String status) {

    static OrderRepresentation from(Order order) {
        return new OrderRepresentation(order.getId(), order.getStatus().name());
    }
}
```

We can convert each DTO into an `EntityModel` and place it into a `CollectionModel`:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

List<EntityModel<OrderRepresentation>> orders = orderService.findAll().stream()
        .map(order -> EntityModel.of(
                OrderRepresentation.from(order),
                linkTo(methodOn(OrderController.class)
                        .one(order.getId())).withSelfRel()))
        .toList();

CollectionModel<EntityModel<OrderRepresentation>> model =
        CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

In this example:

- Each `EntityModel` contains the data of one order and a `self` link to the detail endpoint.
- `CollectionModel.of(...)` accepts the list of models along with the collection's `self` link.
- `linkTo(methodOn(...))` builds URIs from controller mappings, reducing manual URL string concatenation.

The classes `Order`, `OrderService`, `OrderController`, and the invoked methods are illustrative application components. The `one(...)` method needs a mapping for order details; `all()` needs a mapping for the collection. `methodOn(...)` creates a proxy describing the handler invocation to construct the URI without executing the handler's business logic.

## 4. Using CollectionModel in a Controller

In a Spring MVC application, a controller can return `CollectionModel` directly. The following example uses an assembler to build a consistent representation for each order:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderRepresentation>> all() {
        CollectionModel<EntityModel<OrderRepresentation>> model =
                assembler.toCollectionModel(orderService.findAll());

        model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
        return model;
    }
}
```

`RepresentationModelAssembler` provides a default method `toCollectionModel(Iterable<? extends T>)`. This method calls `toModel(...)` for each element and returns a `CollectionModel` containing the created representations. The controller adds the collection-level `self` link so the client can identify the address of the collection.

In a real-world project, `OrderModelAssembler` can add `self`, `customer`, `items`, or action links for each order. The collection controller does not need to repeat that logic. If elements have different states, the assembler decides each element's links based on its corresponding state.

## 5. HAL Structure of a Collection

When the application produces HAL, the elements of the collection are typically placed under `_embedded`, while collection-level links reside in `_links`. Illustrative example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-101",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-101"
          }
        }
      },
      {
        "id": "ORD-102",
        "status": "SHIPPED",
        "_links": {
          "self": {
            "href": "https://api.example.test/orders/ORD-102"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.test/orders"
    },
    "next": {
      "href": "https://api.example.test/orders?page=1"
    }
  }
}
```

In this structure:

- `_embedded.orders` is the list of embedded order representations; `orders` is the relation name of the embedded collection.
- `_links.self` points to the collection itself.
- `_links.next` tells the client it can follow the link to retrieve the next page.
- Each element has its own `_links.self` so the client can access the individual order resource independently.

The relation name inside `_embedded` depends on how Spring HATEOAS resolves the relation for the representation type. You can customize the relation using the `@Relation` annotation on the model type when you need to publish a specific collection name. Therefore, if clients depend on the name `orders`, inspect the actual JSON and keep the relation name stable.

Clients should read the relation and `href` instead of constructing `?page=1` URIs themselves. The server can change how pages are represented, add filter parameters, or switch to a different URI while the client can still continue following the advertised links.

## 6. CollectionModel and PagedModel

`CollectionModel` represents a collection and its related links. It is not required to contain information about the page number or total element count. If the API supports pagination, clients typically also need to know:

- The current page or current position.
- The page size.
- The total number of elements or total number of pages, if provided by the API.
- Navigation links to the previous, next, first, or last page.

`PagedModel<T>` extends the collection concept with page metadata. In an application integrated with Spring Data, `PagedResourcesAssembler` can convert `Page<T>` into `PagedModel` and use a `RepresentationModelAssembler` to build the representation for each element:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
import org.springframework.data.domain.Pageable;

private final PagedResourcesAssembler<Order> pagedResourcesAssembler;
private final OrderModelAssembler orderModelAssembler;

@GetMapping
PagedModel<EntityModel<OrderRepresentation>> all(Pageable pageable) {
    Page<Order> page = orderService.findAll(pageable);
    return pagedResourcesAssembler.toModel(page, orderModelAssembler);
}
```

This snippet illustrates the case where the application has Spring Data Web configured and injects `PagedResourcesAssembler<Order>` along with an appropriate assembler. If Spring Data is not used, you can construct `PagedModel` manually from the page content and `PagedModel.PageMetadata` based on the application's pagination data.

Do not use `CollectionModel` instead of `PagedModel` when the contract needs to publish page metadata. Conversely, if the collection is small or has no concept of pages, `CollectionModel` is simpler and sufficient.

## 7. Empty Collections and Navigation Links

A collection with no elements is still a valid resource. For example, a newly created customer might not have any orders yet. The response can contain an empty collection while still providing the `self` link and meaningful actions such as `create` if the user is allowed to create an order:

```java
CollectionModel<EntityModel<OrderRepresentation>> model =
        CollectionModel.empty();

model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

If the API advertises an order creation action, you can add a `create` relation by referencing the order creation handler matching the controller's actual signature. That link should only appear when the action is valid for the caller's context and permissions. The creation endpoint must still validate authorization and input data.

Do not treat an empty collection as an error simply because it has no elements. Normally, the API returns success with the representation of an empty collection. Errors such as customer not found or lacking permission to access the collection are different situations and require appropriate HTTP status codes.

## 8. Collection-Level Links vs. Element-Level Links

When designing a response, clearly distinguish between the two groups of links:

| Location | Example Relations | Role |
| --- | --- | --- |
| Collection | `self` | Points to the current collection |
| Collection | `next`, `prev`, `first`, `last` | Navigates between pages |
| Collection | `create`, `search` | Actions or entry points that apply to the collection |
| Element | `self` | Points to a specific resource |
| Element | `customer`, `items`, `product` | Accesses related resources |
| Element | `cancel`, `approve` | Actions depending on the element's state |

Do not place a `next` link on individual elements because it does not navigate between individual resources. Likewise, do not place a `cancel` link at the collection level if cancellation only applies to specific orders. Choosing the right level helps clients understand the link's context.

## 9. Filtering, Sorting, and Pagination

Collection endpoints often support query parameters for filtering and sorting. For example:

```http
GET /orders?status=PENDING&sort=createdAt,desc&page=0&size=20
Accept: application/hal+json
```

When the response includes a `next` link, its URI should preserve the `status=PENDING` condition, the `createdAt,desc` sort order, and the page size. If those parameters are dropped, the client could move to a different result set when navigating.

Spring HATEOAS supports building links from URIs or controller mappings; pagination link generation should rely on the `Pageable` object or actual query metadata. Do not manually assemble a `next` link from a hardcoded page number if you can use the pagination information returned by the service.

With continuously changing data, offset pagination can cause duplicate or skipped items across pages when new records are inserted. An API may consider cursor pagination if the domain requires stable traversal over large datasets. Whichever approach is used, the relations and semantics of navigation links must be clear.

## 10. Testing CollectionModel

Testing a collection should verify both the data, collection-level links, and per-element links. With `MockMvc`, you can verify the HAL response:

```java
mockMvc.perform(get("/orders")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

This is an illustrative example; actual tests need data for `OrderService`, HAL configuration, and the collection relation matching the project's representation type. In addition to populated results, you should test:

- An empty collection still returns a valid representation and keeps the `self` link.
- `next` and `prev` links appear appropriately for the current page.
- Pagination links preserve filters and sorting.
- Each element has a `self` link pointing to the correct resource.
- Action links on each element reflect its current state.
- Access permissions for the collection and each element are tested independently.
- The response uses the exact media type advertised by the API.

## 11. Common Mistakes

**Returning List when hypermedia is needed:** a plain array does not carry collection-level links. Use `CollectionModel` when clients need to discover the collection and navigate.

**Adding only a self link to the collection:** clients can open the collection but do not know how to access individual elements. Use an assembler to add links for each element when the API supports independent access.

**Confusing collection-level links with element-level links:** `next` belongs to the collection; `cancel` usually belongs to an order. Place links in the right context to avoid confusing clients.

**Embedding all elements into the response:** large collections produce heavy responses that are difficult to update. Use links to collections and pagination when data volume is large.

**Treating CollectionModel as a pagination mechanism:** `CollectionModel` does not automatically provide page metadata. Use `PagedModel` or an appropriate pagination solution if the contract requires page information.

**Assuming the `_embedded` relation name is always automatically right:** the relation name depends on relation resolution rules or application configuration. Inspect the output and publish stable relation names.

## 12. Collection Resource Design Checklist

- Define the URI and domain scope of the collection.
- Use `CollectionModel` when the response needs collection-level links.
- Use `EntityModel` or a model extending `RepresentationModel` for each element when per-item links are needed.
- Add a `self` link for the collection and for each appropriate resource.
- Use consistent relations for `_embedded` and navigation links.
- Choose `PagedModel` when pagination metadata is required.
- Preserve filters, sorting, and page size in navigation links.
- Return a valid representation for empty collections.
- Verify authorization on both the collection endpoint and the element endpoint.
- Test HAL JSON, relations, URIs, and both populated and empty cases.

`CollectionModel` enables Spring HATEOAS to represent a resource collection as part of the hypermedia contract. By combining collection-level links, element-level links, and appropriate pagination metadata, clients can traverse data using relations advertised by the server instead of relying on hardcoded URL structures.
