# Metadata for Collections

## Objectives

After this lesson, you will be able to explain collection-level metadata in Spring HATEOAS, build navigation links for the entire collection, distinguish collection metadata from individual element data, use `PagedModel` for pagination information, and test the HAL structure that clients rely on.

## 1. What Is Collection-Level Metadata?

A list API typically returns multiple resources of the same type, such as a list of orders. Each order has its own data and links. In addition, the collection itself needs information so clients can understand and navigate the collection:

- A `self` link pointing to the current collection.
- Links to related collections or resources, such as `create`, `search`, or `categories`.
- Pagination links such as `first`, `prev`, `next`, and `last`.
- Pagination metadata such as page size, total element count, and total pages.

Distinguish collection-level metadata from properties of each element. An order's status and ID belong to an individual order. The `next` link or total element count belongs to the list result.

Spring HATEOAS provides `CollectionModel<T>` to wrap a collection of representations and collection-level links. When pagination metadata is needed, `PagedModel<T>` extends the collection model with page information.

## 2. Collection Structure in HAL

A HAL response for a list of orders typically has two main parts:

- `_embedded`: contains the representations of the elements in the collection.
- `_links`: contains the collection-level links.

Example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      },
      {
        "id": "43",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "/orders/43"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    },
    "create": {
      "href": "/orders"
    }
  }
}
```

The name `orders` inside `_embedded` is the collection relation. The relation name is determined from the representation type and the application's relation configuration. The outer `self` link points to the list; each element's `self` link points to a specific order.

A client can follow the collection link to reload the list, follow an element's link to view details, or follow a domain relation to discover related functionality. Relations should have stable names and clear meanings.

## 3. Creating CollectionModel and Adding Collection-Level Links

`CollectionModel<T>` represents a collection of elements along with links. You can create the model using `CollectionModel.of(...)`, or use `RepresentationModelAssembler` to convert multiple source objects into a collection representation.

Example assembler for each order:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    @Override
    public EntityModel<Order> toModel(Order order) {
        return EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class)
                        .getOrder(order.getId())).withSelfRel()
        );
    }
}
```

The controller builds the collection and adds collection-level links:

```java
@GetMapping
public CollectionModel<EntityModel<Order>> getOrders() {
    CollectionModel<EntityModel<Order>> model =
            orderModelAssembler.toCollectionModel(orderService.findAll());

    model.add(linkTo(methodOn(OrderController.class)
            .getOrders()).withSelfRel());

    model.add(linkTo(methodOn(OrderController.class)
            .createOrder(null)).withRel("create"));

    return model;
}
```

In this example, `toCollectionModel(...)` creates `EntityModel<Order>` elements. Each element has its own `self` link. The two `add(...)` calls then append collection-level links:

- `self` leads to the list endpoint.
- `create` leads to the order creation endpoint.

`null` is a placeholder argument so `methodOn` can inspect the method signature that takes a request body; it does not send an order creation request. A regular `create` link indicates the target and relation. If the client needs to know the HTTP method and input schema, attach an affordance and use a format capable of expressing interaction metadata such as HAL-FORMS.

Key imports in the example:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

## 4. Naming the Relation for Embedded Elements

HAL uses relations to name entries inside `_embedded`. Spring HATEOAS can infer relation names from the representation type and relation discovery mechanisms. When you need to control the published name, declare `@Relation` on the representation type:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(value = "order", collectionRelation = "orders")
public class OrderRepresentation
        extends RepresentationModel<OrderRepresentation> {

    private final UUID id;
    private final OrderStatus status;

    public OrderRepresentation(UUID id, OrderStatus status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

Here:

- `value = "order"` is the relation for a single element.
- `collectionRelation = "orders"` is the relation used for the embedded collection.

The relation name is part of the hypermedia contract. If clients read `_embedded.orders`, renaming it to another relation can prevent clients from finding the collection. Therefore, choose clear names and keep them stable across internal changes.

Do not rely on automatic pluralization rules if the API contract requires a specific relation name. Using the annotation or appropriate relation configuration gives you control over the published name.

## 5. Empty Collections and Fallback Type

An empty collection is still a valid collection. The response may contain no elements in `_embedded`, yet still needs to preserve collection-level links so clients can continue navigating or retry.

Example:

```java
CollectionModel<EntityModel<Order>> emptyOrders =
        CollectionModel.empty(Order.class);

emptyOrders.add(linkTo(methodOn(OrderController.class)
        .getOrders()).withSelfRel());

return emptyOrders;
```

When there are no elements, the serializer may lack type information to determine the collection relation in `_embedded`. The fallback type supplies the expected element type, helping Spring HATEOAS infer relation metadata for empty collections when needed.

You can use `CollectionModel.empty(...)` with the appropriate element type or configure a fallback type on the model. Inspect the actual JSON produced in your application's version of Spring HATEOAS, especially when the API requires keeping the empty collection structure stable.

Do not turn an empty collection into `null` or arbitrarily return HTTP 204 if the contract expects a list response. A list with no elements can still carry `self`, `create`, `search`, and other navigation links.

## 6. Pagination Metadata with PagedModel

`CollectionModel` fits a general collection. When a list is paginated, clients need additional information about the current page and the overall result set. Spring HATEOAS provides `PagedModel<T>`, a collection representation with pagination metadata.

Metadata typically includes:

| Field | Meaning |
|---|---|
| `size` | Maximum number of elements in a page |
| `number` | Current page index |
| `totalElements` | Total number of elements across the entire result |
| `totalPages` | Total number of pages |

Abbreviated HAL example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING"
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders?page=0&size=20"
    },
    "first": {
      "href": "/orders?page=0&size=20"
    },
    "next": {
      "href": "/orders?page=1&size=20"
    },
    "last": {
      "href": "/orders?page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 85,
    "totalPages": 5,
    "number": 0
  }
}
```

The `page` section describes the page metadata. Navigation links allow the client to jump to the first page, previous page, next page, or last page depending on the current position. The `next` link does not appear on the last page; the `prev` link does not appear on the first page.

Do not confuse `size` with the actual number of elements on the last page. `size` is the requested or configured page size; the last page may contain fewer elements. `totalElements` is the total number of elements in the query result, not the number of elements on the current page.

## 7. Building PagedModel with PagedResourcesAssembler

In a Spring Data MVC application, `PagedResourcesAssembler` converts `Page<T>` into `PagedModel` and builds metadata along with pagination links.

Controller example:

```java
@GetMapping
public PagedModel<EntityModel<Order>> getOrders(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);

    return pagedAssembler.toModel(page, orderModelAssembler);
}
```

Here:

- `Pageable` receives page and page size information from the request.
- The service returns `Page<Order>`, containing the page content and total element information.
- `PagedResourcesAssembler` converts the page into a `PagedModel`.
- `OrderModelAssembler` builds the representation and links for each order.

Commonly used imports:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;
```

This reduces manual page calculation and URL assembly for `next`, `prev`, `first`, or `last`. Links are constructed based on the request and page information provided by Spring Data.

If you need to create it manually, you can use `PagedModel.PageMetadata` along with the content and links:

```java
PagedModel.PageMetadata metadata = new PagedModel.PageMetadata(
        page.getSize(),
        page.getNumber(),
        page.getTotalElements(),
        page.getTotalPages()
);

PagedModel<EntityModel<Order>> model =
        PagedModel.of(orderModels, metadata, pageLinks);
```

Manual creation is appropriate when you need fine-grained control over how the response is constructed, though the application must ensure links accurately reflect query parameters and the current page. If you already use Spring Data, prefer the assembler to avoid discrepancies when generating pagination links.

## 8. Custom Domain Metadata

`CollectionModel` focuses on the collection of elements and links. It does not automatically provide arbitrary fields such as `countByStatus`, `filters`, `generatedAt`, or `summary`.

If clients need domain metadata, clearly determine whether it belongs to the collection or to individual elements. For example:

- `totalElements` and `totalPages` are pagination metadata.
- An order's `status` is element data.
- `availableFilters` or order counts by status can be domain metadata of a search result.

You can create a custom representation extending `RepresentationModel` to hold summary fields and links. Example class shape:

```java
public class OrderSearchResult
        extends RepresentationModel<OrderSearchResult> {

    private final long totalMatchingOrders;
    private final List<OrderSummary> summary;

    public OrderSearchResult(
            long totalMatchingOrders,
            List<OrderSummary> summary) {
        this.totalMatchingOrders = totalMatchingOrders;
        this.summary = summary;
    }

    public long getTotalMatchingOrders() {
        return totalMatchingOrders;
    }

    public List<OrderSummary> getSummary() {
        return summary;
    }
}
```

This is a composite representation for search results. If you also need to return a list of orders, add an explicit collection property or design a wrapper representation that matches the API contract. Do not try to cram domain metadata into links or use `PagedModel` simply because it has a `page` field available.

When aggregate metadata can be computed from a query, let the service or query layer supply that data. The assembler is responsible for converting results into representations and attaching links, not executing multiple domain queries itself.

## 9. Testing Collection Metadata and Links

Tests should verify both embedded data and collection-level links. Example with MockMvc and HAL:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

For paginated endpoints:

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$.page.totalElements").exists())
    .andExpect(jsonPath("$._links.self.href").exists());
```

Also test the following cases:

1. An empty collection still returns the correct status and collection-level links according to the contract.
2. The first page does not have a `prev` link; the last page does not have a `next` link.
3. Middle pages have navigation links to both the previous and next pages when those pages exist.
4. Total elements and total pages match the query data.
5. Relations in `_embedded` preserve the exact names clients use.
6. Filter and sort parameters are preserved in pagination links if the API supports them.

Do not check only a specific hardcoded URL. Verify relations and metadata semantics so tests focus on the hypermedia contract.

## 10. Design Principles for Collection Metadata

When designing collection responses, follow these principles:

- **Separate collection level and element level:** a list's `self` link is different from each resource's `self` link.
- **Use PagedModel for pagination:** page metadata and navigation links must be consistent with query results.
- **Keep relations stable:** names in `_embedded` and `_links` are part of the contract with clients.
- **Handle empty collections intentionally:** keep navigation links and supply a fallback type if the serializer needs to know the element type.
- **Add only meaningful domain metadata:** use a custom representation when aggregate fields beyond the collection or pagination model are required.
- **Do not confuse metadata with security:** links only guide clients; endpoints must still verify permissions and business conditions.

## Conclusion

`CollectionModel<T>` allows representing a collection along with collection-level links, while `PagedModel<T>` adds pagination metadata. In HAL, elements typically reside in `_embedded`, navigation links reside in `_links`, and page information resides in `page`. Distinguish individual element data from collection-level metadata, define stable relation names, handle empty collections, and use custom representations when dedicated domain metadata is needed.
