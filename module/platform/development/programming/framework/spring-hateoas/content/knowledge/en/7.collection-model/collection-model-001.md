# What Is CollectionModel in Spring HATEOAS?

An API often returns a list of resources, such as a list of orders, customers, or products. If a controller only returns a `List<T>`, the response primarily describes the elements in the list. The client can read the data, but it has no clear place to discover links at the collection level, such as a link to the list itself, the next page, or an operation to create a new resource.

Spring HATEOAS provides `CollectionModel<T>` to represent a collection of resources along with collection-level hypermedia links. Each element inside can also be a representation model and carry its own links. As a result, the API can describe both the list and how the client continues navigating from the list to each resource.

## 1. What Problem Does CollectionModel Solve?

Suppose an order management API has the endpoint `GET /orders`. A simple JSON list response might look like this:

```json
[
  { "id": "42", "status": "PENDING", "total": 125000 },
  { "id": "43", "status": "SHIPPED", "total": 98000 }
]
```

The client can read the elements, but this structure has no standard place to hold the collection's `self` link, `next` for pagination, or other navigation links. If the client needs to request the next page, it may have to assemble the query string itself or know the server's URL rules in advance.

With `CollectionModel`, the collection becomes a hypermedia representation. At the collection level, the server can advertise:

- `self`: the URI of the collection itself.
- `next` and `prev`: navigation between pages when the API supports pagination.
- `create` or `search`: domain-defined relations if the client needs to discover those capabilities.
- Other links that help the client continue the workflow.

Each element in the collection can also carry `self`, `customer`, `cancel`, or other relations appropriate to that resource. The client can move from the collection to an item and then follow the links on that item without having to infer paths on its own.

## 2. CollectionModel Is a Representation Model

`CollectionModel<T>` is a Spring HATEOAS type used to wrap a collection of elements and the collection's links. It extends `RepresentationModel`, so it can use link-management methods such as `add`, `getLinks`, `hasLink`, and `getLink`.

Components to distinguish:

| Type | Meaning | Link Scope |
| --- | --- | --- |
| `List<T>` | A standard Java list. | No dedicated hypermedia API at the list level. |
| `EntityModel<T>` | Wraps a single data object along with links. | A single resource. |
| `CollectionModel<T>` | Wraps multiple elements along with the collection's links. | The entire list; each element can carry its own links. |
| `PagedModel<T>` | Represents a collection with pagination metadata. | The collection, page metadata, and page navigation links. |

`CollectionModel` does not replace `List` in every situation. A Java list remains appropriate for internal data, service results, or APIs that do not need hypermedia. Use `CollectionModel` when the response needs to expose the collection as a navigable resource.

## 3. Creating a Basic CollectionModel

Spring HATEOAS provides the static method `CollectionModel.of(...)` to create a model from a collection of elements. For example, if you already have order models:

```java
List<OrderModel> orders = List.of(
        new OrderModel(UUID.fromString("00000000-0000-0000-0000-000000000042"), "PENDING"),
        new OrderModel(UUID.fromString("00000000-0000-0000-0000-000000000043"), "SHIPPED")
);

CollectionModel<OrderModel> collection = CollectionModel.of(orders);
```

The collection now contains the elements, but it does not yet have collection-level links. Links can be added after creation:

```java
collection.add(Link.of("/orders", "self"));
```

Or links can be passed when creating it:

```java
CollectionModel<OrderModel> collection = CollectionModel.of(
        orders,
        Link.of("/orders", "self")
);
```

In a Spring MVC application, you should build URIs from controller mappings instead of hardcoding paths:

```java
CollectionModel<OrderModel> collection = CollectionModel.of(
        orders,
        linkTo(methodOn(OrderController.class).all()).withSelfRel()
);
```

The example above assumes the controller has an `all()` method mapped to the order collection. `linkTo` and `methodOn` keep the link aligned with the controller mapping when the path changes.

## 4. Elements Inside a Collection Can Have Their Own Links

Collection links and item links describe two different levels of navigation. The collection's `self` link points to the list; each item's `self` link points to a specific resource.

For example, `OrderModel` extends `RepresentationModel<OrderModel>`:

```java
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

When creating each item, add its corresponding `self` link:

```java
OrderModel first = new OrderModel(orderId, "PENDING");
first.add(linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel());

CollectionModel<OrderModel> collection = CollectionModel.of(List.of(first));
collection.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

When serialized to HAL, the response typically has the following general structure:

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

In this example, the outermost `_links` belongs to the collection; the `_links` inside each item belongs to the order resource. The client can read the `orders` relation under `_embedded` to obtain the list, and then look up `self` on each item.

## 5. Defining the Relation for a Collection

In HAL, embedded elements are grouped under `_embedded` by a relation. The relation name must be stable so clients can locate the collection items. Spring HATEOAS provides the `@Relation` annotation to customize the relation name for a representation type.

For example:

```java
@Relation(value = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {
    // Model properties and getters.
}
```

With this configuration, the collection can use the `orders` relation for the list and `order` for the item according to the model's relation convention. The actual names should be verified through the application's HAL response, especially when using multiple model types or custom serialization configurations.

Do not choose a relation solely based on the Java class name. Treat the relation as part of the API contract: it should accurately describe the resource type, be used consistently, and carry a meaning that clients can understand. If you rename a relation, clients looking for the old name may no longer find the collection.

## 6. Converting Collections with RepresentationModelAssembler

When the input data consists of domain objects, the controller should not iterate over the list and convert each element itself. `RepresentationModelAssembler<T, D>` supports converting a single object into a model via `toModel(...)` and converting multiple objects into a collection model via `toCollectionModel(...)`.

Assembler example:

```java
@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return EntityModel.of(
                view,
                linkTo(methodOn(OrderController.class).one(order.getId())).withSelfRel()
        );
    }
}
```

The controller can call the assembler to convert the entire collection:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        CollectionModel<EntityModel<OrderView>> model =
                assembler.toCollectionModel(service.findAll());

        model.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
        return model;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable UUID id) {
        return assembler.toModel(service.getRequired(id));
    }
}
```

In this example, the assembler builds the link for each order; the controller adds the `self` link for the collection. Collection link creation can be moved to a separate component if multiple controllers need to share the same rules. The `Order`, `OrderView`, `OrderService` types and the mappings are application-specific examples.

## 7. An Empty Collection Is Still a Representation

A collection may contain no elements at all. For example, a new user may not have any orders yet, or a search result may have no matching records. This is still a valid result for a collection endpoint.

You can create an empty collection with:

```java
CollectionModel<OrderModel> empty = CollectionModel.empty();
empty.add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

The `self` link is still useful even when the list has no items. If the API advertises creation or search relations, the appropriate collection-level links can also appear in an empty response.

When using HAL, how the serializer represents an empty collection can depend on type information and relation configuration. The `_embedded` section may be absent when there are no elements. Therefore, clients should not assume that `_embedded` always exists or always has at least one item. Clients should handle the case where there are no elements and still be able to read collection-level links.

For empty collections, check the following points:

- The endpoint returns the status code and media type defined by the contract.
- The response still includes the `self` link or required collection-level links.
- The client handles the case where `_embedded` is absent or the list is empty.
- There are no invalid page navigation links such as `next` when there is no next page.

## 8. CollectionModel and PagedModel

`CollectionModel` is suitable for a general collection of resources. If the results are paginated, `PagedModel<T>` provides additional page metadata and appropriate navigation links.

| Need | Choice |
| --- | --- |
| Returning a list of resources without page information | `CollectionModel<T>` |
| Returning a list with current page number, page size, and total elements | `PagedModel<T>` |
| Wrapping an individual resource with links | `EntityModel<T>` or a class extending `RepresentationModel` |
| Returning internal data that does not need hypermedia | `List<T>` or an appropriate Java collection type |

Do not manually add `page`, `size`, and `totalElements` fields to a `CollectionModel` and treat that as complete hypermedia pagination. If the API needs page metadata and `first`, `prev`, `self`, `next`, `last` links, use the appropriate pagination model or integrate with Spring Data according to the project's configuration.

## 9. CollectionModel in Controllers and Content Negotiation

A controller can return `CollectionModel` directly:

```java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
CollectionModel<EntityModel<OrderView>> all() {
    return assembler.toCollectionModel(service.findAll());
}
```

In a Spring Boot application with Spring HATEOAS configured, the model can be serialized into HAL. The client can send:

```http
GET /orders HTTP/1.1
Accept: application/hal+json
```

The server returns a representation with `_embedded` and `_links` sections according to HAL. If the application supports multiple media types, clearly define how content negotiation works and test the response for each format.

Do not assume every controller returning `CollectionModel` will automatically satisfy every client. Hypermedia configuration, relation metadata, and converters must match the media types advertised by the application. Testing the HTTP response is the way to confirm the final structure the client actually receives.

## 10. Testing CollectionModel

You should test both the data inside the model and the serialized response. In unit tests, you can verify the element count and collection links:

```java
CollectionModel<OrderModel> model = CollectionModel.of(List.of(first, second));
model.add(Link.of("/orders", "self"));

assertThat(model.getContent()).hasSize(2);
assertThat(model.hasLink("self")).isTrue();
assertThat(model.getRequiredLink("self").getHref()).isEqualTo("/orders");
```

With MockMvc, verify the HAL response at both the collection and item levels:

```java
mockMvc.perform(get("/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
```

The name `orders` in the JSONPath must match the collection relation configured by the application. The test suite should cover an empty list, a single element, multiple elements, and pages if the endpoint supports pagination.

Verify links by their semantics rather than comparing the entire JSON as a string. Property order or link order may change without changing the hypermedia contract. Confirm the relation, `href`, content type, and the data fields that the client is allowed to use.

## 11. Common Mistakes When Using CollectionModel

**Returning `List<T>` when clients need collection navigation.** A plain list does not provide a collection object with its own links. Use `CollectionModel` when you need to advertise `self`, `next`, or collection-level relations.

**Adding links only to the collection and forgetting links for each item.** Clients need to move from the list to the details of individual resources. Add `self` for each item when required by the contract.

**Adding links only to items and forgetting collection-level links.** Items can navigate to their details, but clients still need to know the URI of the list or the next page. Define which collection-level relations must be advertised.

**Confusing a collection with pagination.** `CollectionModel` does not automatically provide page metadata. When pagination information is needed, use `PagedModel` or the corresponding integration.

**Assuming a collection always has elements.** A collection endpoint can return an empty result. Clients and tests must handle the case where `_embedded` is absent or there are no items.

**Unstable relation names.** Renaming a collection relation can cause clients to no longer find the list. Define and test relations as part of the contract.

**Hardcoding URIs in code.** Hand-written paths break easily when mappings change. Use `WebMvcLinkBuilder` or a link-building mechanism appropriate for the web stack.

## 12. Hands-On Exercise and Completion Criteria

Complete the `GET /orders` endpoint according to the following requirements:

1. Create `OrderModel` or `EntityModel<OrderView>` for each order.
2. Use `CollectionModel.of(...)` to wrap the elements.
3. Add the `self` relation at the collection level.
4. Add the `self` relation to each item.
5. Configure an explicit collection relation name, such as `orders`.
6. Return the response in HAL and verify `_embedded` and `_links`.
7. Test an empty collection and confirm that the client can still read collection-level links.
8. If pagination is needed, switch to `PagedModel` or the appropriate integration mechanism and test the page links.
9. Build a small client that reads the relation from the response and calls the retrieved URI.

You understand `CollectionModel` when you can explain the difference between collection links and item links, build a collection from representation models, define relations for HAL, handle empty collections, and know when `PagedModel` is needed. This is the foundation for building list APIs that clients can discover and navigate using hypermedia.
