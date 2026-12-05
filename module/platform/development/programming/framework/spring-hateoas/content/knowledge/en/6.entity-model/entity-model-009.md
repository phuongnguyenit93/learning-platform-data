# Nested EntityModel

In a REST API, one resource often relates to other resources. An order has line items, a customer has addresses, a post has comments. When a client reads a parent resource, the API can provide links to discover child resources or return a collection of child resources within the same navigation flow.

Spring HATEOAS uses EntityModel to wrap a single resource's representation along with its links. When you need to represent multiple child resources, you can use CollectionModel<EntityModel<T>>: CollectionModel describes the collection, while each EntityModel describes an individual item with its own data and links. This is an important structure when designing nested relationships in an API.

This lesson uses an order and order-items example to explain how to create a parent EntityModel, how to model child EntityModels, how to expose relationships in HAL, when to embed data, and how to test the returned structure.

## 1. EntityModel represents a single resource

EntityModel<T> is a Spring HATEOAS wrapper for a single content object. It inherits the ability to hold links from RepresentationModel, so it can represent data and related paths in the same model.

For example, an order has data:

~~~java
public record OrderDto(
        Long id,
        String status,
        long total
) {
}
~~~

An assembler can wrap the DTO into EntityModel and attach links:

~~~java
EntityModel<OrderDto> model = EntityModel.of(
        orderDto,
        linkTo(methodOn(OrderController.class)
                .one(orderDto.id())).withSelfRel(),
        linkTo(methodOn(OrderController.class)
                .all()).withRel("orders")
);
~~~

When the controller returns EntityModel<OrderDto> and the application has HAL configured, the response might look like:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
~~~

In this example, EntityModel wraps an order resource. The self link leads to the order itself; the orders link leads to the order collection. EntityModel does not generate URIs on its own and does not decide business logic; the controller or assembler must supply the appropriate links.

## 2. Understanding parent and child structure

Suppose an order has multiple line items. Each line item has an ID, product name, quantity, and price at the time of ordering. A client may need to:

- Read general information about the order.
- Discover the collection of line items belonging to the order.
- Open a specific line item.
- Follow a link from a line item back to the order.

This relationship can be modeled as follows:

~~~mermaid
flowchart TD
    O["Order resource<br/>EntityModel<OrderDto>"]
    I["Items collection<br/>CollectionModel<EntityModel<OrderItemDto>>"]
    I1["Order item 1<br/>EntityModel<OrderItemDto>"]
    I2["Order item 2<br/>EntityModel<OrderItemDto>"]
    I3["Order item n<br/>EntityModel<OrderItemDto>"]
    O -->|"rel: items"| I
    I --> I1
    I --> I2
    I --> I3
    I1 -->|"rel: order"| O
    I2 -->|"rel: order"| O
~~~

In this structure:

- EntityModel<OrderDto> represents the parent order.
- CollectionModel<EntityModel<OrderItemDto>> represents the collection of line items.
- Each EntityModel<OrderItemDto> is a child resource with its own self link and order link.

CollectionModel is the wrapper for the collection. The collection's elements are separate EntityModel instances, so each item can carry different link relations. This is a common pattern for representing a collection of child resources in Spring HATEOAS.

Do not create EntityModel<EntityModel<OrderDto>> to express parent-child relationships. Wrapping an EntityModel inside another EntityModel usually makes the data structure confusing and fails to express collection relations clearly. Choose the wrapper type by resource cardinality: EntityModel for a single resource, CollectionModel<EntityModel<T>> for a collection of resources.

## 3. Designing DTOs for parent and child resources

Domain models and representations do not need to share the exact same structure. DTOs help control the data exposed to clients.

Condensed domain model example:

~~~java
import java.util.List;

public record OrderItem(
        Long id,
        Long orderId,
        String productName,
        int quantity,
        long unitPrice
) {
}

public record Order(
        Long id,
        String status,
        List<OrderItem> items
) {
}
~~~

Order DTO:

~~~java
public record OrderDto(
        Long id,
        String status,
        long total
) {
}
~~~

Order item DTO:

~~~java
import org.springframework.hateoas.server.core.Relation;

@Relation(collectionRelation = "items")
public record OrderItemDto(
        Long id,
        String productName,
        int quantity,
        long unitPrice
) {
}
~~~

The Relation annotation allows specifying the relation name used when Spring HATEOAS represents the collection in a hypermedia format. Here the collection of OrderItemDto is named items. If unspecified, the relation name may be inferred from the content type and the configured rel provider rules; for public APIs, explicitly define relation names and verify the output with tests.

In a real Java project, each public type in the example above is placed in its own source file. The classes are grouped together here to illustrate their relationships.

## 4. Creating EntityModel for each child resource

The line-item assembler converts OrderItem into OrderItemDto and adds the required links:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderItemModelAssembler
        implements RepresentationModelAssembler<OrderItem, EntityModel<OrderItemDto>> {

    @Override
    public EntityModel<OrderItemDto> toModel(OrderItem item) {
        OrderItemDto dto = new OrderItemDto(
                item.id(),
                item.productName(),
                item.quantity(),
                item.unitPrice()
        );

        return EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .item(item.orderId(), item.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .one(item.orderId())).withRel("order")
        );
    }
}
~~~

Each line item has a self link to its own detail endpoint and an order link pointing back to the parent order. As a result, clients can navigate from the collection to an item and then back to the parent resource using advertised relations.

The assembler is only responsible for conversion and link creation. It should not query repositories or decide whether a line item is editable. Those rules belong to the application service and domain model.

## 5. Creating EntityModel for the parent resource

The order assembler can advertise a link to the line-item collection:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderDto>> {

    @Override
    public EntityModel<OrderDto> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.id(),
                order.status(),
                order.items().stream()
                        .mapToLong(item -> item.quantity() * item.unitPrice())
                        .sum()
        );

        return EntityModel.of(
                dto,
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .items(order.id())).withRel("items")
        );
    }
}
~~~

The parent order does not need to embed all line items inside its DTO. The items link indicates that clients can discover the child collection through a separate endpoint. This fits well when the child list can be large, needs pagination, or is accessed independently.

If line items are few and always displayed together with the order, the API can choose to embed summary fields such as productName and quantity inside OrderDto. In that case, child data is part of the parent representation rather than each line item being an independent hypermedia resource. If each line item needs its own links, represent them as EntityModels inside a collection.

## 6. Creating a CollectionModel containing child EntityModels

Spring HATEOAS provides toCollectionModel in RepresentationModelAssembler. This method converts an iterable into a CollectionModel whose elements are produced by toModel.

Service example:

~~~java
import java.util.List;

public interface OrderService {
    Order getRequired(Long orderId);
    List<OrderItem> findItems(Long orderId);
}
~~~

The controller can expose the parent resource, child collection, and individual child item:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;
    private final OrderItemModelAssembler itemAssembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler,
            OrderItemModelAssembler itemAssembler
    ) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
        this.itemAssembler = itemAssembler;
    }

    @GetMapping(value = "/{orderId}", produces = MediaTypes.HAL_JSON_VALUE)
    public EntityModel<OrderDto> one(@PathVariable Long orderId) {
        return orderAssembler.toModel(orderService.getRequired(orderId));
    }

    @GetMapping(
            value = "/{orderId}/items",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public CollectionModel<EntityModel<OrderItemDto>> items(
            @PathVariable Long orderId
    ) {
        orderService.getRequired(orderId);

        return itemAssembler.toCollectionModel(
                orderService.findItems(orderId)
        ).add(
                linkTo(methodOn(OrderController.class)
                        .items(orderId)).withSelfRel(),
                linkTo(methodOn(OrderController.class)
                        .one(orderId)).withRel("order")
        );
    }

    @GetMapping(
            value = "/{orderId}/items/{itemId}",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public EntityModel<OrderItemDto> item(
            @PathVariable Long orderId,
            @PathVariable Long itemId
    ) {
        OrderItem item = orderService.findItems(orderId).stream()
                .filter(candidate -> candidate.id().equals(itemId))
                .findFirst()
                .orElseThrow(() -> new IllegalArgumentException("Item not found"));

        return itemAssembler.toModel(item);
    }
}
~~~

The example focuses on how models are built. In a real application, provide a service method that fetches a single line item by both orderId and itemId to avoid loading the entire collection just to find one element. The service must also verify that the item actually belongs to the requested order and map errors to appropriate HTTP statuses.

When a client calls GET /api/orders/42, the API returns EntityModel<OrderDto> with an items link. The client follows the items href to retrieve the collection. The collection response contains individual EntityModel elements, each carrying self and order links. The client can follow self to open a specific line item.

## 7. How HAL represents nested resources

When a controller returns CollectionModel<EntityModel<OrderItemDto>> and HAL is configured, the collection is represented through the _embedded section. Example:

~~~http
GET /api/orders/42/items
Accept: application/hal+json
~~~

Illustrative response:

~~~json
{
  "_embedded": {
    "items": [
      {
        "id": 1,
        "productName": "Keyboard",
        "quantity": 1,
        "unitPrice": 850000,
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/42/items/1"
          },
          "order": {
            "href": "https://api.example.com/api/orders/42"
          }
        }
      },
      {
        "id": 2,
        "productName": "Mouse",
        "quantity": 2,
        "unitPrice": 200000,
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/42/items/2"
          },
          "order": {
            "href": "https://api.example.com/api/orders/42"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42/items"
    },
    "order": {
      "href": "https://api.example.com/api/orders/42"
    }
  }
}
~~~

In HAL:

- _embedded holds the child resources embedded inside the collection representation.
- Each element has its own data fields and its own _links.
- _links at the collection level describes the collection and its relationship to the parent resource.
- The name items comes from the content type's relation rules, customizable with @Relation.

This is a nested structure following resource relationships: the collection contains child EntityModels and each child carries links. The collection being embedded in the items endpoint response does not mean it automatically lives inside the JSON body of the order resource. The order resource advertises the items link; the client follows the link to fetch the collection representation.

## 8. Distinguishing links to child resources from embedded child data

These two representations address different needs:

| Representation | Outcome | Suitable when |
| --- | --- | --- |
| Link to child collection | Parent has rel items pointing to collection endpoint | Collection is large, needs pagination, or is accessed independently |
| Simple embedded child data | Parent includes a child DTO array in its content | Clients always need summary data alongside the parent |
| CollectionModel<EntityModel<T>> | Collection contains child items with individual links | Each item needs independent identification and navigation |

A List<OrderItemDto> field inside OrderDto is ordinary nested data. It is not automatically equivalent to a hypermedia collection with per-item self links. If clients need to navigate to individual line items, provide an EntityModel for each item and a CollectionModel wrapping them.

If you want to embed a child collection directly inside a parent representation, design the representation type and HAL serialization mechanism intentionally. Do not assume any Java property holding EntityModel or CollectionModel will automatically serialize into _embedded with the right relation. Verify the actual JSON with integration tests. For many APIs, linking to the child collection is simpler and easier to control.

## 9. Naming relations for collections and items

Relations indicate what a link or an embedded collection means. Standard relations such as self, next, prev, first, and last have universal meanings. Relations like items or order in the example are API-defined relations.

For content types used in collections, @Relation(collectionRelation = "items") explicitly sets the collection relation name. Without customization, Spring HATEOAS uses a relation provider to infer the name from the content type. The result depends on the relation provider configuration and the application's naming conventions.

Naming principles:

1. Use short names that accurately describe the relationship and stay consistent across endpoints.
2. Do not use relation names that leak Java class names or persistence table names.
3. Do not change the meaning of a relation already used by clients.
4. For public APIs or to avoid naming collisions, consider relation URIs for extension relations.
5. Test relation names in actual HAL output rather than guessing from class names.

## 10. Paginating child collections

Child collections can grow rapidly over time. For example, an order with a long change history or processing events. In such cases, the items or events endpoint should support pagination.

With Spring Data, PagedResourcesAssembler can convert Page<OrderItem> into PagedModel<EntityModel<OrderItemDto>>:

~~~java
@GetMapping(
        value = "/{orderId}/items",
        produces = MediaTypes.HAL_JSON_VALUE
)
public PagedModel<EntityModel<OrderItemDto>> items(
        @PathVariable Long orderId,
        Pageable pageable,
        PagedResourcesAssembler<OrderItem> pagedAssembler
) {
    orderService.getRequired(orderId);
    Page<OrderItem> page = orderService.findItems(orderId, pageable);

    return pagedAssembler.toModel(page, itemAssembler);
}
~~~

This snippet assumes OrderService has a findItems(Long, Pageable) method returning Page<OrderItem> and the application integrates Spring Data Web. PagedModel includes page metadata and appropriate navigation links such as first, prev, next, and last. Each item is still built by itemAssembler, so self and order links remain consistent.

When a collection is paginated, clients should follow the next or prev links returned by the server. Clients should not increment page numbers manually or construct URIs from query parameter structures.

## 11. Testing nested EntityModels

Tests need to verify collection structure, relation names, and individual item links. Example testing the items endpoint with MockMvc:

~~~java
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import({OrderModelAssembler.class, OrderItemModelAssembler.class})
class OrderItemsControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orderService;

    @Test
    void returnsEmbeddedItemsWithTheirOwnLinks() throws Exception {
        Order order = new Order(42L, "PENDING", List.of());
        List<OrderItem> items = List.of(
                new OrderItem(1L, 42L, "Keyboard", 1, 850000),
                new OrderItem(2L, 42L, "Mouse", 2, 200000)
        );

        when(orderService.getRequired(42L)).thenReturn(order);
        when(orderService.findItems(42L)).thenReturn(items);

        mockMvc.perform(get("/api/orders/42/items")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._embedded.items.length()").value(2))
                .andExpect(jsonPath("$._embedded.items[0].id").value(1))
                .andExpect(jsonPath(
                        "$._embedded.items[0]._links.self.href").exists())
                .andExpect(jsonPath(
                        "$._embedded.items[0]._links.order.href").exists())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.order.href").exists());
    }
}
~~~

This illustrates a test slice structure. Order, OrderItem, OrderService, and the controller must reside in packages accessible to the test. @Import registers the assemblers in WebMvcTest; the service is mocked to control test data.

Beyond a populated collection, also test:

- Empty collections still return valid HAL structure and proper collection links.
- A missing parent resource returns an appropriate status, typically 404.
- Items not belonging to the requested order are never returned.
- The relation name inside _embedded remains items.
- Each item has self and order links pointing to the right resources.
- Clients requesting an unsupported media type receive an error response per the contract.
- Paginated collections have accurate metadata and navigation links.

Test relations and behavior that clients rely on. Hostname, port, and context path can differ across environments, so avoid locking tests to an absolute URL unless required by the contract.

## 12. Common mistakes

**Unnecessary multi-level EntityModel wrapping.** EntityModel<EntityModel<T>> is not the standard structure for expressing parent-child relationships. Use EntityModel for a single resource and CollectionModel<EntityModel<T>> for a child collection.

**Embedding only a DTO List while expecting per-item links.** Plain DTOs have no individual link relations. When each item needs to be navigable, use EntityModel for items.

**Adding collection links without adding self links for each item.** Clients may know where the collection is but cannot reliably discover the URI of each item. Add self links in the item assembler.

**Failing to specify relation names.** Collection names may be inferred using default rules and differ from what clients expect. Use @Relation when explicit names are needed and verify HAL output.

**Embedding large collections in the parent.** Responses can bloat and become difficult to paginate. Provide a link to the child collection when lists are large or accessed independently.

**Assuming embedded resources replace permission checks.** Clients can store URIs and call them later after permissions or state have changed. Endpoints must still authenticate and enforce business rules.

**Letting assemblers query data.** Assemblers should receive domain objects or DTOs prepared by services, then convert them and build links. Queries and business logic belong in application services.

## 13. Key takeaways

EntityModel<T> wraps a single resource along with its links. CollectionModel<EntityModel<T>> represents a collection where each element is an independent resource that can carry self and other relation links. In the order example, EntityModel<OrderDto> advertises the items link; the items endpoint returns CollectionModel<EntityModel<OrderItemDto>>, and each line item has self and order links.

HAL uses _embedded to represent collection elements and _links to represent navigation links. @Relation can customize the collection relation name. Embedding simple DTO data fits when clients only need a snapshot; using EntityModel for each item fits when clients need to navigate to them as independent resources. If you need to embed a collection directly inside a parent representation, design the representation type intentionally and verify actual serialization output.

Keep assemblers focused on conversion and link creation, keep services responsible for queries and business logic, and let controllers expose representations over HTTP. Test the _embedded structure, relation names, per-item links, and behavior when parent or child resources do not exist.
