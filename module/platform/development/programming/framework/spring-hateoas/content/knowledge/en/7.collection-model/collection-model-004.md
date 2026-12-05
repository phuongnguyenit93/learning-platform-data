# Elements in a Collection

## Objectives

A collection in a REST API typically contains multiple resources of the same type, such as a list of orders, customers, or products. With Spring HATEOAS, CollectionModel<T> represents that set of elements and can also carry links at the collection level. Each element can also be its own hypermedia model containing data along with navigation links to the resource itself or available actions.

After this lesson, you will be able to:

- Understand the role of CollectionModel<T> and the element type T.
- Choose the appropriate element type: DTO, EntityModel, or custom RepresentationModel.
- Convert each element into a hypermedia model using RepresentationModelAssembler.
- Control the relations used for embedded collections in HAL.
- Handle empty collections and test both item-level and collection-level links.

## CollectionModel and Its Elements

CollectionModel<T> is a representation containing a set of elements of type T along with collection-level links. CollectionModel itself also extends RepresentationModel, so you can attach a self link, search link, creation link, or other navigation links.

The type T determines the content of each element:

| Element Type | Characteristics | When Suitable |
|---|---|---|
| Plain DTO, such as OrderSummary | Contains data only; does not carry links on its own. | The collection only needs data and collection-level links. |
| EntityModel<OrderSummary> | Wraps the DTO and per-item links. | The DTO is already suitable, but each element needs self or action links. |
| Custom model, such as OrderModel extends RepresentationModel<OrderModel> | A dedicated response type containing both data and links. | The API needs a specialized representation used consistently across multiple endpoints. |

For example, CollectionModel<OrderSummary> can represent a list of simple DTOs. If clients need to open each order via a self link, use CollectionModel<EntityModel<OrderSummary>> or CollectionModel<OrderModel>. Then each element can provide its own navigation, while CollectionModel provides navigation for the entire collection.

Do not place JPA entities directly into a collection response. Convert entities into DTOs or representation models to control exposed data, avoid serializing unwanted persistence relationships, and keep the HTTP contract independent of the storage schema.

## Representing an Element with Links

An element can be wrapped with EntityModel without requiring the DTO to extend Spring HATEOAS:

~~~java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

OrderSummary summary = OrderSummary.from(order);

EntityModel<OrderSummary> item = EntityModel.of(summary)
        .add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());
~~~

When there are state-dependent actions, you can add links directly to the item:

~~~java
if (order.canBeCancelled()) {
    item.add(linkTo(methodOn(OrderController.class)
            .cancel(order.getId(), null)).withRel("cancel"));
}
~~~

This allows the client to find the self or cancel link directly on the corresponding element. The client does not have to assemble URLs from an ID or infer actions from the status field. The endpoint must still check permissions and the latest state when the request is executed.

If a dedicated representation type is needed, create a custom model extending RepresentationModel:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
~~~

Each OrderModel holds the data of a single order and its own set of links. The @Relation annotation declares the item and collection relation names so the hypermedia relation resolver can use them during serialization. Keep these names stable because clients may rely on the relation to locate elements in HAL.

## Using an Assembler to Build a Collection

RepresentationModelAssembler<T, D> defines how to convert a source object into a representation. When using a custom OrderModel, the assembler can build links for each element and provide the toCollectionModel method to convert the entire collection:

~~~java
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotal());

        model.add(linkTo(methodOn(OrderController.class)
                .findById(order.getId())).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId(), null)).withRel("cancel"));
        }

        return model;
    }
}
~~~

The default toCollectionModel method calls toModel for each element and wraps the results in a CollectionModel. Because toModel attaches the self and cancel links, the elements in the collection also have those exact links according to each order's individual state. You can keep the default implementation and avoid overriding this method if you do not need to change how the collection is converted.

The controller adds collection-level links:

~~~java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    OrderModel findById(@PathVariable UUID id) {
        return assembler.toModel(orderService.findById(id));
    }

    @GetMapping
    CollectionModel<OrderModel> findAll() {
        return assembler.toCollectionModel(orderService.findAll())
                .add(linkTo(methodOn(OrderController.class)
                        .findAll()).withSelfRel());
    }
}
~~~

There are two levels of navigation here:

- Links at the collection level, such as self, describe the list being returned.
- Links inside each OrderModel, such as self and cancel, describe the corresponding order resource.

Do not place all links of individual orders onto the collection root. If each item has a different state or different permissions, links must reside on the corresponding item so clients do not confuse actions of one resource with those of another.

## Collections in HAL

When CollectionModel is serialized to HAL JSON, elements are typically placed inside _embedded, while collection links reside in _links. With @Relation(itemRelation = "order", collectionRelation = "orders"), the collection relation is orders:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PENDING",
        "total": 125.50,
        "_links": {
          "self": {
            "href": "/api/orders/order-42"
          },
          "cancel": {
            "href": "/api/orders/order-42/cancellation"
          }
        }
      },
      {
        "id": "order-43",
        "status": "SHIPPED",
        "total": 80.00,
        "_links": {
          "self": {
            "href": "/api/orders/order-43"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/api/orders"
    }
  }
}
~~~

The two items share a similar data structure, but their links differ because their states differ. The client reads orders under _embedded, then reads _links on each item to navigate. The orders relation is part of the API contract; renaming the relation can prevent clients from finding the collection even if the endpoint URI remains unchanged.

itemRelation describes the relation of an individual element; collectionRelation describes the relation of the collection in the hypermedia representation. Choose clear singular and plural names following the API's conventions. When using DTOs or EntityModel instead of a custom model, check the actual relation resolver or configure an appropriate relation provider; do not assume the class name will always produce the desired embedded key.

## Empty Collections and Fallback Types

An empty collection is still a valid response. It can carry a self link and other collection-level links even when there are no items:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders"
    }
  }
}
~~~

When a collection has no elements, the serializer cannot infer the element type from an actual item. If you need to keep a stable relation for an empty collection, provide a fallback type to CollectionModel:

~~~java
CollectionModel<OrderModel> model = CollectionModel
        .<OrderModel>empty()
        .withFallbackType(OrderModel.class)
        .add(linkTo(methodOn(OrderController.class)
                .findAll()).withSelfRel());
~~~

The fallback type tells the serializer the expected item type even when the collection has no elements yet. As a result, the relation can be resolved consistently based on OrderModel's metadata. Test both populated collections and empty collections to verify the relation names the client receives. Depending on the Spring HATEOAS version in use, check the corresponding CollectionModel API if overloads or generic declarations differ.

## Pagination and Collection-Level Links

CollectionModel represents a set of elements. If the API needs page metadata such as current page number, page size, and total element count, use PagedModel or an appropriate Spring Data integration rather than adding ad-hoc pagination fields directly into DTOs.

A paged collection can advertise the following relations:

- first: the first page.
- prev: the previous page, if it exists.
- self: the current page.
- next: the next page, if it exists.
- last: the last page.

These links belong at the collection level, while self or cancel links on each OrderModel remain on the item. When queries, filters, or sorts change, page links must preserve the necessary parameters so clients continue navigating within the same result set. Do not build page URLs by string concatenation; use Spring HATEOAS/Spring Data link builders or pagination assemblers.

## Testing Item Relations and Collection Relations

Testing a collection response should verify the _embedded structure, collection links, and per-element links. Example with MockMvc:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders")
                .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._embedded.orders").isArray())
        .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
        .andExpect(jsonPath("$._embedded.orders[0]._links.cancel.href").exists());
~~~

Create fixtures with at least two different states and verify that an un-cancellable item does not have a cancel link. For an empty collection, verify that the response still returns the appropriate status and self link; if the contract requires a stable _embedded relation even when empty, also verify the fallback type and actual relation according to the serializer configuration.

These tests protect the hypermedia contract at both levels. When refactoring an assembler or renaming @Relation, tests will catch changes that affect clients.

## Common Mistakes

- **Using plain DTOs while expecting links on each item:** DTOs do not carry links on their own. Wrap each DTO in EntityModel or use a custom RepresentationModel.
- **Placing item links on the collection root:** clients cannot tell which resource a link belongs to. Attach links to the item itself.
- **Confusing collection-level links with item-level links:** the collection's self points to the list; an item's self points to an individual resource.
- **Unstable collection relations:** renaming orders to purchases can break clients reading _embedded.orders.
- **Overlooking empty collections:** the serializer may lack element type information to determine the relation. Use a fallback type when needed and test empty responses.
- **Using CollectionModel for paginated data without advertising navigation:** if page metadata exists, consider PagedModel and first/prev/next/last links.
- **Returning JPA entities directly in a collection:** this can expose internal fields or trigger lazy loading. Map through public DTOs/models.
- **Assuming links replace authorization:** endpoints must still verify permissions and state when clients send requests.

## Workflow for Building a Collection Representation

1. Choose the element type: plain DTO, EntityModel, or custom RepresentationModel.
2. If items need links, build them in an assembler based on each element's state.
3. Use toCollectionModel or CollectionModel.of to create the element collection.
4. Attach collection-level links such as self, search, or page navigation.
5. Define stable item and collection relations for HAL; handle the fallback type if the collection can be empty.
6. Test populated collections, empty collections, per-item links, and collection-level links.

CollectionModel helps APIs represent a resource collection as a complete hypermedia resource. When each element holds links appropriate to its own state and the collection has its own navigation links, clients can discover both the list and individual resources without building URLs themselves or guessing actions.
