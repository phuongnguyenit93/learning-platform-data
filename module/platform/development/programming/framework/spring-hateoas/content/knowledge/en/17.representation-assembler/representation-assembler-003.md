# The toCollectionModel Method in Spring HATEOAS

When an endpoint returns multiple resources, Spring HATEOAS needs to convert each element into a representation model and collect them into a collection-level representation. `RepresentationModelAssembler` provides the `toCollectionModel(...)` method to perform this conversion. The method calls `toModel(...)` for each element and then creates a `CollectionModel` containing the converted models.

`toCollectionModel` helps keep item representations consistent between detail endpoints and list endpoints. If `toModel` already adds a self link and business relations for each item, the resulting collection carries those links per item. However, the collection's own links such as `self`, `next`, or `prev` still need to be added according to the API contract. This lesson focuses on how to use the method, how to organize the assembler, and what to test.

## 1. Role of toCollectionModel

An assembler is typically responsible for converting a domain object into a representation model. For a single resource, the `toModel(T entity)` method creates one model. For multiple resources, `toCollectionModel(Iterable<? extends T> entities)` converts all elements into models and returns a `CollectionModel<D>`.

| Method | Input | Result | Purpose |
| --- | --- | --- | --- |
| `toModel(entity)` | One domain object | One representation model | Converts one item and creates the item's links. |
| `toCollectionModel(entities)` | An `Iterable` of domain objects | `CollectionModel` containing multiple representation models | Converts a collection of items using the same rules. |

For example, with an order API:

- `toModel(order)` creates an `EntityModel<OrderView>` for one order.
- `toCollectionModel(orders)` applies the item-conversion rule to the orders in the collection and returns `CollectionModel<EntityModel<OrderView>>`.

The key point is that the collection model holds the already-created representations. It does not replace the conversion logic for individual items, nor does it decide business rules such as which orders can be cancelled.

## 2. Understanding RepresentationModelAssembler Generics

The `RepresentationModelAssembler<T, D>` interface has two main type parameters:

- `T` is the input data type, usually a domain object or entity returned by a service.
- `D` is the output representation model type, such as `EntityModel<OrderView>` or a class extending `RepresentationModel`.

Example assembler declaration:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        // Convert an Order into EntityModel<OrderView>.
    }
}
```

With this declaration, `toCollectionModel(...)` accepts a collection of `Order` objects and produces `CollectionModel<EntityModel<OrderView>>`. The generic types clearly specify which representation each element in the collection has.

If the application uses `OrderModel extends RepresentationModel<OrderModel>`, the assembler can declare `RepresentationModelAssembler<Order, OrderModel>`. In that case, the collection result is `CollectionModel<OrderModel>`. Keep the output type consistent with the actual model returned by `toModel`.

## 3. Building toModel Before Using toCollectionModel

`toCollectionModel` relies on the single-element conversion method. Therefore, complete `toModel` first: define the public data, build the model, and add links for the item.

Suppose the API has a DTO:

```java
public record OrderView(UUID id, String status, BigDecimal total) {}
```

The assembler can convert `Order` into `EntityModel<OrderView>` as follows:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        UUID id = order.getId();
        OrderView view = new OrderView(
                id,
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel()
        );
    }
}
```

Each generated item contains the order data and a self link to the detail GET endpoint. Additional relations such as `customer` or `cancel` can be added if the API contract requires them and business conditions allow.

When `toModel` is called standalone for the detail endpoint or used inside `toCollectionModel`, the same representation rules are applied. This avoids having the detail endpoint and the list endpoint produce two different item shapes.

## 4. Calling toCollectionModel in a Controller

When the service returns a `List<Order>` or any `Iterable<Order>`, the controller can pass the result directly to the assembler:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        CollectionModel<EntityModel<OrderView>> collection =
                assembler.toCollectionModel(orderService.findAll());

        collection.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
        return collection;
    }
}
```

In this example:

1. `orderService.findAll()` loads the collection of domain objects.
2. `toCollectionModel(...)` converts each `Order` via `toModel(...)`.
3. Each item gets its own self link created by the assembler.
4. The controller adds the collection-level self link.
5. The controller returns the `CollectionModel` for Spring HATEOAS to serialize according to the configured media type.

The collection-level link must be created separately because `toModel` only knows about a single item. An assembler cannot automatically infer the collection URI from an individual item's URI across all APIs.

## 5. What Happens Inside toCollectionModel?

From a usage perspective, `toCollectionModel` performs three steps:

1. Receives an `Iterable` of input objects.
2. Calls `toModel` for each element to build a representation model.
3. Collects those models into a `CollectionModel` and returns the result.

You can visualize the conversion flow:

```mermaid
flowchart TD
    A[Iterable<Order>] --> B[toCollectionModel]
    B --> C[toModel(order 1)]
    B --> D[toModel(order 2)]
    B --> E[toModel(order n)]
    C --> F[CollectionModel]
    D --> F
    E --> F
    F --> G[Add collection-level links]
    G --> H[HAL representation]
```

This means that the rules inside `toModel` are applied to every element. If `toModel` adds a self link, every item in the collection receives a self link. If `toModel` adds a `customer` link, each item can point to its corresponding customer.

The method does not automatically add a collection `self` link, does not automatically create pagination links, and does not automatically add list-level business relations. Those links must be added where sufficient information about the collection and request is available.

## 6. Adding Collection-Level Links After Conversion

After calling `toCollectionModel`, the result is a `CollectionModel` to which you can attach collection-level links using `add(...)`:

```java
CollectionModel<EntityModel<OrderView>> collection =
        assembler.toCollectionModel(orders);

collection.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

The `self` link points to the collection. If the API has a search endpoint, you can add a `search` relation by referencing that endpoint's method and mapping. If a query parameter has a concrete value, pass that value to generate a concrete URI; if the client needs to choose the value itself, consider a URI template.

Do not add an item's self link again after `toCollectionModel` has called `toModel`. If the assembler already creates the self link for each item, the controller should only add collection-level links. This rule prevents duplicate `self` relations.

## 7. CollectionModel and Embedded Item Relations

When a collection is serialized to HAL, items are typically placed inside `_embedded`; collection-level links reside in the top-level `_links`.

Abbreviated response example:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "42",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "/orders/42"
          }
        }
      },
      {
        "id": "43",
        "status": "SHIPPED",
        "total": 98000,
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
    }
  }
}
```

The `orders` relation inside `_embedded` is the collection relation name determined by Spring HATEOAS's relation provider. If a specific name is needed, configure the relation for the model using `@Relation` or the corresponding relation provider mechanism and inspect the actual response.

Clients must distinguish collection-level links from links inside each item. Do not use the `/orders` URI in place of an item's self link `/orders/42`; and do not assume every item shares the same `href`.

## 8. Handling Empty Collections

A service may return an empty collection. `toCollectionModel` still creates a collection model with empty content. The controller can still add the collection's self link:

```java
CollectionModel<EntityModel<OrderView>> collection =
        assembler.toCollectionModel(List.<Order>of());

collection.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
return collection;
```

An empty collection is a valid result, for example when a user has not created any orders yet or a filter finds no matches. Clients should handle the case where there are no items and should not rely on `_embedded` always being present.

When HAL has no elements from which to infer the embedded collection's relation, the `_embedded` structure or relation name may not appear the same way as when the collection has data. If the contract requires a stable relation even when empty, configure a fallback type or relation suitable for your Spring HATEOAS version and write tests for empty responses.

## 9. Keeping Boundaries Between Collection and Pagination

`toCollectionModel` converts a collection into a `CollectionModel`. The method does not generate pagination metadata such as current page number, page size, total elements, or total pages. Nor does it decide `prev` and `next`.

If the service returns `Page<Order>`, you can use `PagedResourcesAssembler` to build a `PagedModel`:

```java
@GetMapping
PagedModel<EntityModel<OrderView>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findAll(pageable);
    return pagedAssembler.toModel(page, assembler);
}
```

`PagedResourcesAssembler` uses the `Page` together with `RepresentationModelAssembler` to build a representation with metadata and page navigation links. Do not simply take `page.getContent()` and call `toCollectionModel` if clients need pagination metadata; that approach only keeps the current page's items and loses page information unless added separately.

## 10. Differences from the Reactive Assembler

`RepresentationModelAssembler.toCollectionModel(...)` takes an `Iterable` and returns a synchronous `CollectionModel`. This method suits Spring MVC flows or data already available as a synchronous collection.

In Spring WebFlux, data is commonly a `Flux<T>`. Spring HATEOAS provides `ReactiveRepresentationModelAssembler` with the method `toCollectionModel(Flux<? extends T>, ServerWebExchange)` returning `Mono<CollectionModel<D>>`. This is a dedicated API for reactive streams.

Do not pass `Flux<T>` directly into `RepresentationModelAssembler.toCollectionModel(...)`, and do not call `.block()` to turn a `Mono<CollectionModel<D>>` into a synchronous result in WebFlux. Use the reactive assembler and compose the publisher within the pipeline.

## 11. Testing toCollectionModel

You should test the element count, converted data, and links on each item. Example with JUnit and AssertJ:

```java
@Test
void convertsEveryOrderToAnEntityModel() {
    List<Order> orders = List.of(firstOrder, secondOrder);

    CollectionModel<EntityModel<OrderView>> result =
            assembler.toCollectionModel(orders);

    assertThat(result.getContent()).hasSize(2);
    assertThat(result.getContent())
            .extracting(item -> item.getContent().id())
            .containsExactly(firstOrder.getId(), secondOrder.getId());

    assertThat(result.getContent()).allSatisfy(item ->
            assertThat(item.hasLink(IanaLinkRelations.SELF)).isTrue()
    );
}
```

The example assumes `OrderView` is a record with an `id()` accessor and that the assembler creates a self link. If the DTO is a regular class, use the corresponding getter. When checking URIs, verify that each item has an `href` matching its own ID.

Testing an empty collection:

```java
@Test
void createsAnEmptyCollectionModel() {
    CollectionModel<EntityModel<OrderView>> result =
            assembler.toCollectionModel(List.<Order>of());

    assertThat(result.getContent()).isEmpty();
}
```

Beyond unit tests, perform HTTP tests with MockMvc to verify HAL serialization:

```java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

The name `orders` must match the relation configured in the application. Include tests for empty collections, single items, and multiple items. If the API uses pagination, test `PagedResourcesAssembler` separately for the first, middle, and last pages.

## 12. Common Mistakes

**Assuming toCollectionModel creates the collection's self link automatically.** The method converts items and collects them into a collection; collection-level links must be added separately.

**Not defining toModel completely.** If `toModel` is missing a self link or data field, every item converted via `toCollectionModel` will be missing that same part.

**Adding item self links twice.** The assembler already creates the self link for each item; the controller should not iterate over the content to add this relation again.

**Using toCollectionModel for pagination and losing metadata.** `CollectionModel` is not `PagedModel`. Use `PagedResourcesAssembler` when page metadata and links are needed.

**Passing a Flux to a synchronous assembler.** `toCollectionModel` on `RepresentationModelAssembler` accepts an `Iterable`; for WebFlux, use `ReactiveRepresentationModelAssembler`.

**Ignoring empty collections.** Tests with only populated data can miss relation or HAL structure issues when no items exist.

**Letting the assembler query the database for each item.** The assembler should convert data already loaded by the service. Avoid causing N+1 queries by accessing lazy relationships inside `toModel`.

## 13. Practice Exercise and Completion Criteria

Complete the `GET /orders` endpoint using `toCollectionModel`:

1. Create `OrderView` containing the fields the API needs to expose.
2. Write `OrderModelAssembler implements RepresentationModelAssembler<Order, EntityModel<OrderView>>`.
3. In `toModel`, build the DTO and self link for each order.
4. Call `toCollectionModel(orderService.findAll())` in the controller.
5. Add the collection-level self link after conversion.
6. Verify that each item has its own self link without duplicates.
7. Verify that the HAL response has the collection relation and items inside `_embedded`.
8. Test empty collections and decide which relation should be exposed when there are no items.
9. If the service returns `Page<Order>`, use `PagedResourcesAssembler` and verify page metadata.
10. If the application uses WebFlux, try a similar conversion using `ReactiveRepresentationModelAssembler`.

You have mastered `toCollectionModel` when you can explain how the method applies `toModel` to each element, builds a collection model from an `Iterable`, distinguishes item links from collection links, handles empty collections, and chooses the right API for pagination or reactive streams. This is the basis for list endpoints to apply the same hypermedia contract across all items.
