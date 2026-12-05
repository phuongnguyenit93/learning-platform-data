# Collection resource link

## Objectives

After this lesson, you will be able to explain collection resources in hypermedia REST, create links to collections using Spring HATEOAS's `EntityLinks`, distinguish collection links from item links, configure controllers so the library recognizes resource types, and test relations in HAL responses.

## 1. What is a collection resource?

A collection resource represents a set of resources of the same type. For example, `/orders` is the entry point to the order collection, while `/orders/42` is the order resource with identifier 42.

These two URIs serve different roles:

- **Collection resource:** allows clients to browse or search the set of orders.
- **Item resource:** allows clients to access a specific order.

A HAL response for an item may include a link to the collection:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "collection": {
      "href": "/orders"
    }
  }
}
```

The `self` relation points to the current order; the `collection` relation leads to the collection containing the order. Clients can navigate back to the list via the collection link without constructing URLs from IDs or endpoint names.

A collection link can also appear on the representation of the collection itself:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
```

In this response, `_links.self` at the outer level is the collection's self link. `_links.self` inside each element is the item's self link. Do not confuse these two link levels.

## 2. EntityLinks in Spring HATEOAS

Spring HATEOAS provides the `EntityLinks` abstraction to build links to collection resources or item resources based on resource type. Instead of referencing a controller method directly in every place, an assembler can request a link by the domain resource class.

Two commonly used methods:

| Method | Purpose |
|---|---|
| `linkToCollectionResource(Order.class)` | Creates a link to the orders collection |
| `linkToItemResource(Order.class, id)` | Creates a link to an order by identifier |

Example:

```java
Link orders = entityLinks
        .linkToCollectionResource(Order.class)
        .withRel(IanaLinkRelations.COLLECTION);

Link order = entityLinks
        .linkToItemResource(Order.class, orderId)
        .withSelfRel();
```

`EntityLinks` decouples link creation rules from how controllers are organized. If the collection mapping changes, the implementation can build links from the configured mapping instead of forcing every assembler to hold URL strings.

Note that the name `EntityLinks` here is a Spring HATEOAS API. It is not a JPA collection or a Spring Data entity relationship.

## 3. Declaring controllers with @ExposesResourceFor

So that the controller-based implementation knows which controller exposes a given resource type, annotate the controller with `@ExposesResourceFor`.

Example:

```java
@RestController
@RequestMapping("/orders")
@ExposesResourceFor(Order.class)
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    public CollectionModel<EntityModel<Order>> getOrders() {
        return assembler.toCollectionModel(orderService.findAll());
    }

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

The `@ExposesResourceFor(Order.class)` annotation declares that this controller provides endpoints for the `Order` resource. The class-level `/orders` mapping combines with method mappings to determine the collection and item paths.

Key imports:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.ExposesResourceFor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
```

The application must enable Spring HATEOAS infrastructure to have an appropriate `EntityLinks` implementation. In a Spring Boot application using the HATEOAS starter, hypermedia components are typically auto-configured. With manual Spring configuration, ensure the controller-based implementation is registered and can discover controllers annotated with `@ExposesResourceFor`.

## 4. Injecting EntityLinks into an assembler

An assembler is the right place to centralize how representations and resource links are built. You can inject `EntityLinks` into an assembler via its constructor:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<Order>> {

    private final EntityLinks entityLinks;

    public OrderModelAssembler(EntityLinks entityLinks) {
        this.entityLinks = entityLinks;
    }

    @Override
    public EntityModel<Order> toModel(Order order) {
        Link self = entityLinks
                .linkToItemResource(Order.class, order.getId())
                .withSelfRel();

        Link collection = entityLinks
                .linkToCollectionResource(Order.class)
                .withRel(IanaLinkRelations.COLLECTION);

        return EntityModel.of(order, self, collection);
    }
}
```

Related imports:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.EntityLinks;
import org.springframework.hateoas.server.RepresentationModelAssembler;
```

When the assembler converts an order into an `EntityModel`, it creates two links:

1. `linkToItemResource(...)` generates the href to the specific order and attaches the `self` relation.
2. `linkToCollectionResource(...)` generates the href to the collection and attaches the `collection` relation.

The controller only needs to call the assembler. This keeps link creation logic centralized and avoids duplicating mappings across multiple endpoints.

## 5. Adding a self link for the collection resource

When returning a list, the collection representation also needs a self link at the outer level. You can use `EntityLinks` itself:

```java
@GetMapping
public CollectionModel<EntityModel<Order>> getOrders() {
    CollectionModel<EntityModel<Order>> model =
            orderAssembler.toCollectionModel(orderService.findAll());

    model.add(entityLinks
            .linkToCollectionResource(Order.class)
            .withSelfRel());

    return model;
}
```

In this case, `EntityLinks` is injected into the controller or a component that builds the collection model. If you want a leaner controller, move building the collection representation into a dedicated assembler.

Sample HAL output structure:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "_links": {
          "self": {
            "href": "/orders/42"
          },
          "collection": {
            "href": "/orders"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
```

Here, the `collection` link inside each item lets clients return to the collection. The outer `self` link identifies the URI of the current collection response. If the API supports filtering or pagination, the collection's self link should reflect the current request, including relevant query parameters.

## 6. Collection links and pagination links

A collection resource does not have to be an unpaginated list. For paginated results, Spring HATEOAS can represent the collection as a `PagedModel` and generate navigation links such as `first`, `prev`, `next`, and `last`.

Abbreviated response example:

```json
{
  "_links": {
    "self": {
      "href": "/orders?page=1&size=20"
    },
    "first": {
      "href": "/orders?page=0&size=20"
    },
    "prev": {
      "href": "/orders?page=0&size=20"
    },
    "next": {
      "href": "/orders?page=2&size=20"
    },
    "last": {
      "href": "/orders?page=4&size=20"
    }
  },
  "page": {
    "size": 20,
    "totalElements": 85,
    "totalPages": 5,
    "number": 1
  }
}
```

`collection` typically points to the collection resource, whereas `self` on a paginated response points to the URI of the current page. `next` and `prev` links allow clients to step through pages. These links should preserve filtering and sorting criteria so clients do not accidentally lose search context when changing pages.

If using Spring Data, `PagedResourcesAssembler` can convert a `Page<T>` into a `PagedModel` and generate page metadata. `EntityLinks` remains useful for creating collection or item links in representations not automatically generated by the pagination assembler.

## 7. When to use EntityLinks vs. linkTo(methodOn)?

Both link-building approaches have similar goals but fit different situations:

| Link-building approach | Best suited when |
|---|---|
| `EntityLinks` | You want to build collection/item links based on a resource type exposed by a controller |
| `linkTo(methodOn(...))` | You want to reference a specific controller method, including specific parameters and mappings |
| `Link.of(...)` | The target URI is an explicit value, such as a link to documentation or an external system |

Use `EntityLinks` when an assembler only needs to know the resource type and its identifier. This reduces dependency on controller names and methods.

Use `linkTo(methodOn(...))` when a link points to a specific operation or mapping, such as a search endpoint with query parameters, an update endpoint, or an endpoint that does not follow standard collection/item conventions.

For external URIs outside the application, you can use `Link.of(...)` or retrieve the URI from configuration. Do not use `EntityLinks` to create links to endpoints not managed by your application's controllers.

## 8. Testing collection resource links

Tests should verify that relations and hrefs are properly exposed in the HAL response.

For the item endpoint:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith(
                    "/orders/" + orderId)))
    .andExpect(jsonPath("$._links.collection.href")
            .value(org.hamcrest.Matchers.endsWith("/orders")));
```

For the collection endpoint:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href")
            .value(org.hamcrest.Matchers.endsWith("/orders")))
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
            .exists());
```

Additional checks to include:

1. An empty collection still has a collection-level self link.
2. An item has a self link pointing to the right ID.
3. The item's `collection` relation points to the right collection.
4. When the collection mapping changes, links produced by EntityLinks change accordingly.
5. When the collection is paginated or filtered, the self link preserves current query parameters.

These tests protect the hypermedia structure that clients rely on. Do not merely assert that the JSON has a `_links` property; verify the actual relations and targets.

## 9. Common pitfalls

**Forgetting to declare the resource type on the controller.** If the controller-based implementation does not know which controller exposes `Order`, building links by `Order.class` may fail to locate the mapping. Declare `@ExposesResourceFor(Order.class)` and ensure the EntityLinks infrastructure is configured.

**Confusing a collection link with an item self link.** `linkToCollectionResource(Order.class)` points to the list; `linkToItemResource(Order.class, id)` points to a single order. Choose the method matching the resource level.

**Only adding a self link to each item.** A collection response still needs its own self link at the outer level if the API contract requires clients to re-access the collection.

**Hardcoding the collection path.** The string `"/orders"` can drift when controller mappings change or when the application has a context path. Use EntityLinks when the path belongs to a declared controller.

**Using EntityLinks for arbitrary action endpoints.** EntityLinks focuses on collection and item resources. For endpoints like `/orders/{id}/cancellations`, use a link builder referencing the controller method or an appropriate affordance.

**Ignoring collection query parameters.** For filtered or paginated collections, the self link should reflect the current request. A link to the root collection is not necessarily equivalent to a link to the current page or filtered result.

## 10. Design principles

- Explicitly declare which resource type a controller exposes using `@ExposesResourceFor`.
- Use `linkToCollectionResource` for collections and `linkToItemResource` for individual items.
- Centralize link creation in assemblers so responses stay consistent.
- Keep the collection's self link separate from each element's self link.
- Use `PagedModel` and `PagedResourcesAssembler` when collections are paginated.
- Use `linkTo(methodOn(...))` for specific endpoints or actions outside collection/item conventions.
- Test relations and hrefs as part of the API contract.

## Conclusion

`EntityLinks` enables Spring HATEOAS to generate links to collection resources and item resources based on the resource type exposed by a controller. Annotate controllers with `@ExposesResourceFor`, inject `EntityLinks` into assemblers, and use `linkToCollectionResource` or `linkToItemResource` to avoid repeating URLs in code. When returning a collection, distinguish the collection's self link from each item's self link; when testing, verify both the relations and the actual hrefs that clients will follow.
