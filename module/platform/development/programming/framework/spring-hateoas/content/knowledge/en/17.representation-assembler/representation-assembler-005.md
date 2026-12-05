# Assembler for Collections

An order management API typically returns two kinds of representations: a single order and a collection of orders. Each item needs data along with a `self` link; the collection needs its own links so clients can identify the current list, return to search results, or discover operations applicable to the entire collection. If controllers map each item and build links separately across multiple endpoints, logic easily becomes duplicated and inconsistent.

Spring HATEOAS provides `RepresentationModelAssembler` to centralize converting a domain object into a representation model. This interface has `toModel(...)` for a single item and `toCollectionModel(...)` for a collection. When you need to add links at both the item level and the collection level, you can use `SimpleRepresentationModelAssembler<T>` with two `addLinks(...)` hooks. That way, the controller only needs to fetch data and ask the assembler to build the collection representation.

## What Is the Role of RepresentationModelAssembler?

`RepresentationModelAssembler<T, D>` is an interface that converts a source object of type `T` into a representation model of type `D`, where `D` extends `RepresentationModel<?>`.

The interface has two main methods:

| Method | Role |
| --- | --- |
| `toModel(T entity)` | Converts a single source object into an item representation model. |
| `toCollectionModel(Iterable<? extends T> entities)` | Converts multiple source objects into item models and wraps them in a `CollectionModel<D>`. |

`toCollectionModel(...)` is a default method. It calls `toModel(...)` for each element and creates a `CollectionModel` containing the results. Thus, item mapping logic only needs to be written once and is reused when returning a collection.

For example, if an assembler declares:

```java
RepresentationModelAssembler<Order, EntityModel<OrderView>>
```

then the source type is `Order`, the item model type is `EntityModel<OrderView>`, and the result of `toCollectionModel(...)` is `CollectionModel<EntityModel<OrderView>>`.

## Separating Item Links and Collection Links

A collection representation can contain two independent levels of links:

- **Item links:** placed on each `EntityModel` or custom model, such as `self` pointing to `/api/orders/{id}`.
- **Collection links:** placed on the `CollectionModel`, such as `self` pointing to `/api/orders`, or `search` pointing to a search endpoint.

These two levels do not automatically replace each other. Having a `self` link on each item does not mean the collection has a `self` link. Conversely, a collection `self` link does not help clients open individual order details.

Abbreviated HAL example:

```json
{
  "_links": {
    "self": { "href": "/api/orders" }
  },
  "_embedded": {
    "orders": [
      {
        "id": "ord-1042",
        "_links": {
          "self": { "href": "/api/orders/ord-1042" }
        }
      },
      {
        "id": "ord-1043",
        "_links": {
          "self": { "href": "/api/orders/ord-1043" }
        }
      }
    ]
  }
}
```

In this example, `._links.self` at the root is the collection link; `._embedded.orders[n]._links.self` is the link of the `n`-th item.

## Approach 1: Using RepresentationModelAssembler<T, D>

This is the flexible approach when an item needs a dedicated DTO or custom model. The assembler implements `toModel(...)`; the default `toCollectionModel(...)` method reuses that logic for every element.

Suppose the application has a DTO for the API:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderView(
    UUID id,
    String status,
    BigDecimal total
) {
}
```

Assembler converting `Order` to `EntityModel<OrderView>`:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
            order.getId(),
            order.getStatus().name(),
            order.getTotal());

        return EntityModel.of(view,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }
}
```

The assembler is only responsible for representing a single item. The `self` link is generated from `OrderController`'s mapping, while the DTO selects the fields to expose to the API. The domain entity is not returned directly to clients.

The controller can call `toCollectionModel(...)` and then add collection-level links:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;

@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    CollectionModel<EntityModel<OrderView>> collection =
        assembler.toCollectionModel(orderService.findAll());

    collection.add(
        linkTo(methodOn(OrderController.class).all()).withSelfRel());

    return collection;
}
```

Each item is mapped via `toModel(...)`; then the controller adds the self link for the collection. This approach works well when collection links depend on request context such as filters, sorting, or pagination, because the controller holds the endpoint parameters.

## Approach 2: Using SimpleRepresentationModelAssembler<T>

If the item representation only needs to wrap the source object itself in `EntityModel<T>`, you can use `SimpleRepresentationModelAssembler<T>`. This interface extends `RepresentationModelAssembler<T, EntityModel<T>>` and provides two hooks:

| Hook | When Used | Purpose |
| --- | --- | --- |
| `addLinks(EntityModel<T> resource)` | When building the representation for each item | Adds links to each item. |
| `addLinks(CollectionModel<EntityModel<T>> resources)` | When building the representation for the collection | Adds collection-level links. |

The default `toModel(...)` and `toCollectionModel(...)` methods call these corresponding hooks. This allows the assembler to centralize both item links and collection links so the controller does not need to add common links manually.

Example:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.SimpleRepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements SimpleRepresentationModelAssembler<OrderView> {

    @Override
    public void addLinks(EntityModel<OrderView> resource) {
        OrderView order = resource.getContent();

        resource.add(linkTo(methodOn(OrderController.class).one(order.id()))
            .withSelfRel());
    }

    @Override
    public void addLinks(CollectionModel<EntityModel<OrderView>> resources) {
        resources.add(
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

With this assembler, the controller only needs:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all() {
    return assembler.toCollectionModel(orderService.findAllViews());
}
```

When `toCollectionModel(...)` runs, the assembler creates an `EntityModel` for each `OrderView`, calls `addLinks(EntityModel<T>)` to add item links, wraps the models into a `CollectionModel`, and then calls `addLinks(CollectionModel<...>)` to add collection links.

`SimpleRepresentationModelAssembler` is suitable when the item representation is the source object itself. If you need to convert `Order` into an `OrderView` with a different structure, using `RepresentationModelAssembler<Order, EntityModel<OrderView>>` is more flexible.

## Choosing Between the Two Assembler Types

| Criterion | `RepresentationModelAssembler<T, D>` | `SimpleRepresentationModelAssembler<T>` |
| --- | --- | --- |
| Item model type | Any type `D` extending `RepresentationModel<?>` | Fixed as `EntityModel<T>` |
| DTO mapping | Can convert domain entities to DTOs or custom models | Typically wraps the source object `T` directly |
| Item links | Written in `toModel(...)` | Written in `addLinks(EntityModel<T>)` |
| Collection links | Added after calling `toCollectionModel(...)`, or by overriding this method | Written in `addLinks(CollectionModel<EntityModel<T>>)`. |
| When to choose | Need control over the target model type or data structure | Simple items, only need to wrap the source and add links. |

There is no need to create a complex assembler if a DTO already fits and only needs a few links. Conversely, do not force `SimpleRepresentationModelAssembler` when you need a custom model or significant domain-object transformation.

## Customizing toCollectionModel in RepresentationModelAssembler

`toCollectionModel(...)` is a default method, so it can be overridden when every collection produced by the assembler needs the same set of collection-level links.

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = OrderView.from(order);

        return EntityModel.of(view,
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel());
    }

    @Override
    public CollectionModel<EntityModel<OrderView>> toCollectionModel(
            Iterable<? extends Order> orders) {

        CollectionModel<EntityModel<OrderView>> collection =
            RepresentationModelAssembler.super.toCollectionModel(orders);

        collection.add(
            linkTo(methodOn(OrderController.class).all()).withSelfRel());

        return collection;
    }
}
```

The call `RepresentationModelAssembler.super.toCollectionModel(orders)` uses the default implementation to map each item via `toModel(...)`. Then the assembler adds collection-level links. This avoids rewriting the item-mapping loop.

You should only override it when the collection-level link is a universal rule for every use of the assembler. If the self link needs to preserve filters, sorting, page, or cursor specific to the current request, the controller is usually the better place to add the link because the assembler does not automatically know the full request context.

## Integrating with Controllers and Services

A controller typically has three clear responsibilities:

1. Receive request parameters and determine the query to execute.
2. Call the service to retrieve domain data or DTOs.
3. Use the assembler to build the representation model and return the response.

Controller example:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        return assembler.toCollectionModel(orderService.findAll());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.get(id));
    }
}
```

The example assumes `OrderService.findAll()` returns `Iterable<Order>` and `get(...)` returns `Order`. If using `SimpleRepresentationModelAssembler<OrderView>`, the controller passes an `Iterable<OrderView>` accordingly. The assembler's generic signature must match the actual data type returned by the service.

## Collection Links with Query Context

An assembler can add generic collection links, while the `self` link for a filtered or sorted request needs to preserve the current parameters. For example:

```java
@GetMapping
CollectionModel<EntityModel<OrderView>> all(
        @RequestParam(required = false) String status,
        @RequestParam(defaultValue = "createdAt,desc") String sort) {

    Iterable<Order> result = orderService.findAll(status, sort);
    CollectionModel<EntityModel<OrderView>> collection =
        assembler.toCollectionModel(result);

    collection.add(linkTo(methodOn(OrderController.class).all(status, sort))
        .withSelfRel());

    return collection;
}
```

In this case, the controller adds the self link according to request parameters instead of using a default unfiltered link. If the assembler already adds a generic self link, avoid creating two links with the same `self` relation and different URIs; standardize on one place responsible for creating collection links.

Other collection-level links such as `search`, `create`, or `profile` can be added in the assembler if they always share the same meaning and conditions. Links depending on user permissions, state, or request parameters should be built where full context is available.

## Empty Collections and Fallback Types

An empty collection is still a valid representation. When calling `toCollectionModel(...)` with an iterable that has no elements, the assembler has no items to map, yet it can still build the collection model and add collection-level links.

```java
CollectionModel<EntityModel<OrderView>> empty =
    assembler.toCollectionModel(List.of());
```

An advanced note: `RepresentationModelProcessor` is usually selected based on model type and element type. For an empty collection, due to Java type erasure, the infrastructure may not be able to infer the payload type from items; a collection processor might not be invoked by default. If the application relies on a processor for empty collections, declare a fallback payload type using the `withFallbackType(...)` API or initialize the collection model with an appropriate fallback type.

This is an issue related to generic-based processor selection, not a reason for an empty collection to lose links. If the `self` link is required, the assembler should still add it directly or the controller should append it before returning the response.

## Pagination: When Do You Need PagedModel?

`toCollectionModel(...)` accepts an `Iterable` and builds a `CollectionModel`. It does not automatically add pagination metadata such as current page number, page size, total elements, or total pages.

If the service returns `Page<Order>`, use Spring Data's `PagedResourcesAssembler` to create a `PagedModel` and reuse the same item assembler:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(Pageable pageable) {
    Page<Order> page = orderService.findAll(pageable);
    return pagedResourcesAssembler.toModel(page, assembler);
}
```

The example assumes `assembler` implements `RepresentationModelAssembler<Order, EntityModel<OrderView>>` and the controller has `PagedResourcesAssembler<Order>` injected. The paged assembler uses the item assembler to build each element while adding page metadata and navigation links.

Do not call `toCollectionModel(page.getContent())` and return it as a complete collection if clients need to know the current page and how to reach the next page. Doing so drops pagination information from the contract.

## Relations for Embedded Collections

When serialized as HAL, `CollectionModel` typically represents elements inside `_embedded`. The relation name of the embedded collection should be stable and clear, such as `orders`.

You can configure the relation for a model with `@Relation`:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(UUID id, String status, BigDecimal total) {
}
```

`itemRelation` describes the relation name for an individual item when embedded; `collectionRelation` describes the collection name in `_embedded`. This name differs from link relations inside `_links`. Test the actual HAL JSON to ensure clients use the exact published name.

## Testing an Assembler for Collections

You should test two layers of behavior separately: item mapping and collection creation. Assembler unit tests verify that each item has the appropriate data and links, and that the collection has its own links.

Example assertion using AssertJ:

```java
CollectionModel<EntityModel<OrderView>> model =
    assembler.toCollectionModel(List.of(order1, order2));

assertThat(model.getContent()).hasSize(2);
assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();

for (EntityModel<OrderView> item : model.getContent()) {
    assertThat(item.hasLink(IanaLinkRelations.SELF)).isTrue();
}
```

The test above assumes the assembler is responsible for adding the self link for both the collection and the items. If the controller adds the collection self link instead, verify that link in controller tests rather than expecting the assembler to add it automatically.

With MockMvc, verify the serialized HAL response:

```java
mockMvc.perform(get("/api/orders")
        .accept(MediaType.parseMediaType("application/hal+json")))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

`orders` is an illustrative embedded relation; if the application uses another name or an empty collection, adjust the JSON path according to the contract. Additionally, test empty collections, filters/sorting, links unavailable due to permissions, and pagination cases.

## Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Writing item mapping logic in each controller | Endpoints produce inconsistent representations and links. | Move shared logic into `RepresentationModelAssembler`. |
| Assuming `toCollectionModel()` generates all collection links | Collection may only contain item links and miss collection-level `self`. | Add collection links in hooks, an override, or the controller. |
| Confusing item links with collection links | Clients lack the right URI for the collection or individual items. | Verify links at both representation levels. |
| Using `SimpleRepresentationModelAssembler` when a different DTO is needed | Model type is forced to `EntityModel<T>`, making data transformation awkward. | Use `RepresentationModelAssembler<T, D>` with the appropriate target type. |
| Adding the self link in both the assembler and the controller | Response may have multiple `self` links with different URIs. | Choose one place to create the collection self link and keep the rule consistent. |
| Using `CollectionModel` for `Page` and dropping metadata | Clients do not know total elements or the next page. | Use `PagedResourcesAssembler` and `PagedModel`. |
| Not testing empty collections | Bugs only appear when there are no items or processors are skipped. | Test empty collections and declare a fallback type if using a processor. |
| Relying on default embedded relation names | Java type changes can alter the HAL structure. | Configure `@Relation` and test the JSON contract. |

## Key Takeaways

- `RepresentationModelAssembler<T, D>` converts a source object into an item model via `toModel(...)`.
- `toCollectionModel(...)` by default calls `toModel(...)` for each item and wraps the results in `CollectionModel<D>`.
- Item links and collection links belong to two different levels; create both if required by the contract.
- `SimpleRepresentationModelAssembler<T>` provides `addLinks(...)` hooks for items and collections when using `EntityModel<T>`.
- Override `toCollectionModel(...)` when every collection shares the same link rules; keep request-dependent links in the controller.
- Empty collections still need to be represented and may need a fallback type when using `RepresentationModelProcessor`.
- Use `PagedResourcesAssembler` and `PagedModel` when pagination metadata and links are needed.
- Test both the model in unit tests and the serialized HAL response with MockMvc.

## References

- [Spring HATEOAS Reference Documentation – Representation Model Assembler](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.representation-model-assembler)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [Spring HATEOAS API – SimpleRepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/SimpleRepresentationModelAssembler.html)
- [Spring HATEOAS API – CollectionModel](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/CollectionModel.html)
- [Spring HATEOAS API – RepresentationModelProcessor](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelProcessor.html)
