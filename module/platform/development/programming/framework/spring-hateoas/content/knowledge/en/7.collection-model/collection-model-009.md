# Serializing Collections

In Spring HATEOAS, `CollectionModel<T>` represents a collection of resources along with the hypermedia links of that collection itself. When a controller returns `CollectionModel` through Spring MVC, Spring HATEOAS works with Jackson and HTTP message converters to serialize the elements, per-element links, and collection navigation links into an HTTP response.

With HAL JSON, collection elements are usually placed inside `_embedded`, while links are placed inside `_links`. If the collection is paginated, the response also includes page metadata. Clients can read the list, follow the `self` link, navigate to other pages, and access individual resources through each element's links.

## What Does CollectionModel Contain?

`CollectionModel<T>` is the representation model for a collection. It inherits the link mechanism from `RepresentationModel` and provides two main parts:

- **Content:** a collection of representations of type `T`, such as `OrderModel` or `EntityModel<OrderResponse>`.
- **Links:** links describing the collection such as `self`, `search`, `create`, or other navigation relations.

Each element in the collection can carry its own links, such as `self`, `customer`, or `cancel`. Distinguish collection links from element links: `self` at the collection level points to the list, while `self` at the element level points to a specific resource.

Create a simple collection with `CollectionModel.of(...)`:

```java
List<OrderModel> orders = orderService.findAll().stream()
        .map(orderAssembler::toModel)
        .toList();

CollectionModel<OrderModel> model = CollectionModel.of(orders);
```

You can add links to the collection after creating it:

```java
model.add(linkTo(methodOn(OrderController.class).all())
        .withSelfRel());
```

Or pass links directly when calling `CollectionModel.of(content, links...)`:

```java
CollectionModel<OrderModel> model = CollectionModel.of(
        orders,
        linkTo(methodOn(OrderController.class).all()).withSelfRel()
);
```

## Defining Relations for Elements in HAL

HAL places collection elements inside `_embedded`. The key inside `_embedded` is the collection relation, and each element is an individual representation.

To define explicit relation names, you can use the `@Relation` annotation on the representation class:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;

    public OrderModel(UUID id, String status) {
        this.id = id;
        this.status = status;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

In this example, `collectionRelation = "orders"` defines the collection key in `_embedded`; `itemRelation = "order"` sets the relation name for each element when a format or client needs to use that relation. Explicit naming keeps responses stable and easier to read. If relations are not explicitly configured, Spring HATEOAS uses a relation provider to infer names from the representation type; the inferred name might not match the domain terminology the API intends.

## Serializing a Collection to HAL JSON

Suppose the collection has two orders. When the client requests `application/hal+json`, an illustrative response looks like this:

```http
GET /api/orders HTTP/1.1
Accept: application/hal+json
```

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "a101",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/a101"
          },
          "cancel": {
            "href": "http://localhost:8080/api/orders/a101/cancel"
          }
        }
      },
      {
        "id": "a102",
        "status": "SHIPPED",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/a102"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
```

`_embedded.orders` holds the elements. Each element carries its own content and `_links`. The outermost `_links` describes the collection. In this example, the `PENDING` order has a `cancel` link, while the `SHIPPED` order does not advertise that link.

Unpaginated collections generally do not have `page` metadata. For an empty collection, `_embedded` may not appear because there are no elements to embed; collection-level links can still be returned so clients can navigate or start another operation.

## Creating Collections with RepresentationModelAssembler

Once you have a `RepresentationModelAssembler<T, D>`, Spring HATEOAS provides the `toCollectionModel(...)` method to convert an iterable of domain objects into a `CollectionModel<D>`. This guarantees every element is constructed using the same representation and linking rules.

```java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus().name()
        );

        model.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId())).withRel("cancel"));
        }

        return model;
    }
}
```

The assembler is responsible for creating the representation for each order. You can then build the collection and add collection-level links:

```java
CollectionModel<OrderModel> collection = orderAssembler.toCollectionModel(
        orderService.findAll()
);

collection.add(linkTo(methodOn(OrderController.class).all())
        .withSelfRel());
```

The benefit of this approach is that per-element links are built in one central place. When adding a response field or changing the condition under which an action link appears, endpoints using the assembler share the same rules.

## Returning CollectionModel from a Controller

The controller calls the service to retrieve data, uses the assembler to convert each element, and returns the collection. Example:

```java
import java.util.Collection;

import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(produces = "application/hal+json")
    public CollectionModel<OrderModel> all() {
        Collection<Order> orders = service.findAll();

        CollectionModel<OrderModel> model = assembler.toCollectionModel(orders);
        model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
        return model;
    }
}
```

This is a simplified example; the `Order`, `OrderService`, and `OrderModelAssembler` types are defined in the application. `@GetMapping` returns `CollectionModel<OrderModel>` instead of a `List<Order>`, so the response can carry collection links alongside per-element links.

## Distinguishing Collection Links and Element Links

A collection response has two levels of links:

| Level | Example Relations | Purpose |
|---|---|---|
| Collection | `self` | Points to the current list |
| Collection | `create` | Points to the flow for creating a new resource if advertised by the API |
| Collection | `next`, `prev` | Navigates between pages |
| Element | `self` | Points to a specific resource |
| Element | `customer` | Points to a related resource |
| Element | `cancel` | Advertises an operation available for the element |

Do not confuse the outer `self` link with an element's `self` link. If the client needs to open a specific order, it must read the `self` link inside that order element. If it needs to reload the collection, it uses the outer `self` link.

## Serializing Paginated Collections

For large datasets, avoid returning all elements in a single response. Spring HATEOAS integrates with Spring Data to convert `Page<T>` into `PagedModel<D>` via `PagedResourcesAssembler<T>`.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;

@GetMapping
public PagedModel<OrderModel> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pages
) {
    Page<Order> result = service.findAll(pageable);
    return pages.toModel(result, assembler);
}
```

`PagedResourcesAssembler` uses the assembler to convert each element on the page and generates the corresponding navigation links. A paginated HAL response can contain `_embedded`, `_links`, and `page` metadata:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "a101",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/a101"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders?page=0&size=20"
    },
    "next": {
      "href": "http://localhost:8080/api/orders?page=1&size=20"
    },
    "last": {
      "href": "http://localhost:8080/api/orders?page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 81,
    "totalPages": 5,
    "number": 0
  }
}
```

The values in the example only illustrate the structure. `page.number` is typically zero-indexed according to Spring Data `Pageable`. Links `next`, `prev`, `first`, and `last` appear depending on the current page position and total available pages. Clients should follow URLs provided by the server to preserve filter, sort, and pagination parameters.

If the API supports filters such as `status=PENDING`, ensure the next page link preserves the filter. If the response uses cursor pagination instead of page numbers, advertise cursor-based continuation links so clients do not need to infer internal pagination logic.

## Empty Collections and Metadata

When the service finds no elements, the controller can still return an empty `CollectionModel` along with a `self` link:

```java
CollectionModel<OrderModel> empty = CollectionModel.empty();
empty.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
return empty;
```

An empty response can still provide collection-level links. This tells the client which collection it is viewing and lets it navigate or perform another operation if advertised by the server.

For paginated collections, metadata can indicate a total element count of 0 and the corresponding page count. Test the empty collection case as well to ensure clients handle responses without `_embedded`.

## Content Negotiation and HAL Configuration

To receive a collection in HAL JSON, the client sends the header:

```http
Accept: application/hal+json
```

Spring Boot with the `spring-boot-starter-hateoas` dependency usually configures hypermedia support automatically. In manual Spring MVC configurations, HAL can be enabled with `@EnableHypermediaSupport(type = HypermediaType.HAL)`. When a controller returns `CollectionModel`, the hypermedia converter serializes the collection relation, elements, and links according to the HAL structure.

If an endpoint restricts media types with `produces = "application/hal+json"`, a client requesting an unsupported format may receive `406 Not Acceptable`. Agree on media types between server and client, and verify the actual `Content-Type` of the response.

## Testing CollectionModel Serialization

Tests should verify the collection relation, per-element data, collection-level links, and element-level links. Example with MockMvc:

```java
import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0].id").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

For paginated collections, verify metadata and navigation links:

```java
mockMvc.perform(get("/api/orders?page=0&size=20")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.number").value(0))
    .andExpect(jsonPath("$._links.self.href").exists());
```

If the data spans more than one page, you can also check `_links.next`. For an empty collection, tests should confirm a successful response and the presence of the `self` link; do not assume `_embedded.orders` is always present when there are no elements.

## Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning `List<T>` directly | No collection-level links | Return `CollectionModel<T>` when hypermedia is needed |
| Adding links only to the collection | Elements have no links to their individual resources | Use an assembler to add links for each element |
| Confusing collection `self` link with element `self` link | Clients navigate to the wrong resource level | Test `_links` at both levels |
| Not defining the collection relation | `_embedded` key is hard to predict or does not match domain naming | Use `@Relation(collectionRelation = ...)` |
| Returning entire large datasets | Heavy and slow responses | Use `PagedModel` and `PagedResourcesAssembler` |
| Overlooking empty collections | Clients encounter missing `_embedded` unexpectedly | Test empty collections and outer links |
| Pagination links dropping filters | Clients jump to another page with a different query | Preserve filter/sort parameters in navigation links |
| Testing only element counts | Relation or link errors go undetected | Test `_embedded`, `_links`, and `page` |

## Practical Workflow

When building a collection response with Spring HATEOAS, follow this order:

1. Choose the representation type for each element, such as `OrderModel` or `EntityModel<OrderResponse>`.
2. Define stable `itemRelation` and `collectionRelation` names for HAL.
3. Use an assembler to build the content and links for each element.
4. Use `toCollectionModel(...)` or `CollectionModel.of(...)` to create the collection.
5. Add collection-level links such as `self` and necessary navigation links.
6. If data volume is large, convert `Page<T>` into `PagedModel<D>` using `PagedResourcesAssembler`.
7. Negotiate `application/hal+json` and inspect the actual response.
8. Test populated collections, empty collections, and first/last pages.

## Conclusion

`CollectionModel` helps REST APIs represent a collection of resources along with hypermedia links for both the collection and individual elements. When serialized to HAL, elements reside in `_embedded`, links reside in `_links`, and paginated collections include `page` metadata. Combining `@Relation`, `RepresentationModelAssembler`, `PagedResourcesAssembler`, and MockMvc tests keeps collection responses well-structured, easy to navigate, and stable as the API evolves.
