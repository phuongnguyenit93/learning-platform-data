# To-Many Association

A **to-many association** is a relationship in which one resource is linked to zero or more other resources. For example, an order has many line items, a customer has many shipping addresses, or a blog post has many comments. In a REST API using Spring HATEOAS, this relationship can be exposed via a link to a collection resource; clients follow the link to discover the related items.

An order response can provide a self link to the order itself and an `items` relation pointing to the line-item collection. The collection endpoint returns a `CollectionModel`, in which each line item can have its own self link. If the collection is large, the API can return a `PagedModel` to include pagination metadata and navigation links.

A to-many association describes a relationship at the resource and HTTP contract level. It does not mean directly serializing a JPA collection or embedding every element in the parent response. The API needs to decide which relationships are exposed, whether child resources have independent identifiers, how pagination works, and how adding or removing associations behaves.

After this lesson, you will be able to:

- Explain to-many relationships and how to represent them in a REST API.
- Design collection endpoints for related resources.
- Expose associations using link relations in Spring HATEOAS.
- Use `CollectionModel`, `EntityModel`, and `PagedModel` for collections and items.
- Distinguish child resources from association resources that carry their own attributes.
- Choose between embedded data and links to collections.
- Design add, remove, and authorization checks for associations.
- Test relations, URIs, empty collections, pagination, and business rules.

## What Is a To-Many Relationship?

In a domain model, a to-many relationship indicates that one object can be associated with many other objects. An order can have many line items:

~~~text
Order 42
  |
  +-- OrderItem 101
  +-- OrderItem 102
  +-- OrderItem 103
~~~

This relationship can have zero, one, or more elements. For instance, a newly created order may not have any items yet; a confirmed order may have many items.

Other examples:

| Parent resource | To-many relationship | Example collection |
| --- | --- | --- |
| Customer | Addresses | /customers/7/addresses |
| Order | Order items | /orders/42/items |
| Blog post | Comments | /posts/18/comments |
| Project | Members | /projects/5/members |
| Product | Reviews | /products/900/reviews |

### To-Many in the Domain Does Not Dictate JSON Structure

A `@OneToMany` relationship in JPA can be represented in several ways in an API:

- A link to a collection resource.
- A separate collection response with embedded items.
- A summary list embedded inside the parent representation.
- An independent association resource if the relationship has its own data or lifecycle.

Do not let persistence structure dictate the REST contract. The API should reflect business semantics, client needs, and how resources are managed.

### Resource Relationships Differ from Table Relationships

REST/HATEOAS describes relationships between resources discoverable via URIs and relations. JPA describes storage relationships and how the ORM loads data. The two models can correspond without having to be identical.

For example, `Order` might store `OrderItem` within the same domain aggregate, while the API still exposes the `/orders/{id}/items` collection. Conversely, an API might aggregate multiple tables into a single collection resource without a corresponding JPA collection.

## Representing To-Many with a Collection Resource

A common approach is providing an endpoint for a collection belonging to the parent resource:

~~~text
GET /orders/42
GET /orders/42/items
GET /orders/42/items/101
~~~

Meaning:

- `/orders/42` represents the order.
- `/orders/42/items` represents the set of line items belonging to order 42.
- `/orders/42/items/101` represents a single line item in the context of order 42.

The order response exposes the `items` relation:

~~~json
{
  "id": 42,
  "orderNumber": "ORD-0042",
  "status": "DRAFT",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "items": {
      "href": "/orders/42/items"
    }
  }
}
~~~

Clients do not need to construct `/orders/{id}/items` themselves. They locate the `items` relation in `_links` and follow `href`.

The collection response can contain items under `_embedded`:

~~~json
{
  "_embedded": {
    "items": [
      {
        "id": 101,
        "sku": "KB-001",
        "quantity": 1,
        "_links": {
          "self": {
            "href": "/orders/42/items/101"
          }
        }
      },
      {
        "id": 102,
        "sku": "MS-008",
        "quantity": 2,
        "_links": {
          "self": {
            "href": "/orders/42/items/102"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders/42/items"
    },
    "order": {
      "href": "/orders/42"
    }
  }
}
~~~

The collection resource has its own self link; each item has its own self link; the `order` link helps clients return to the parent resource. The `items` relation navigates from the order to the collection, while the `order` relation navigates from the collection back to the order.

## Choosing URIs for Items in an Association

There are two common ways to assign URIs to child resources:

| URI style | Example | Best suited when |
| --- | --- | --- |
| Nested under parent | /orders/42/items/101 | The item is managed within the context of an order |
| Standalone URI | /order-items/101 | The item has an independent identifier and lifecycle |

Nested URIs express context and ownership boundaries. Standalone URIs are useful when clients need to reference an item from multiple places or when items can exist independently of the parent collection.

If you support both URIs for the same item, specify which URI is self/canonical in the contract. Avoid making clients guess whether two URIs refer to the same resource.

### When an Association Has Its Own Attributes

A relationship can carry business data. For instance, an order line item is not just a link to a product, but also carries `quantity`, `unitPrice`, `discount`, and `position`.

~~~text
Order 42
  |
  +-- OrderItem 101
        +-- product -> Product 900
        +-- quantity = 2
        +-- unitPrice = 125000
~~~

In this case, `OrderItem` is an association resource with its own semantics. It can have a self link, business attributes, and a link to the product. Do not represent the relationship merely as a list of product IDs, as that loses the attributes of the association itself.

If a relationship is purely membership with no extra attributes, a link to the member resource may suffice. If the relationship has its own attributes or lifecycle, consider creating an explicit association resource.

## Exposing a To-Many Association with Spring HATEOAS

Spring HATEOAS provides models for representing resources and collections:

| Type | Role in an association |
| --- | --- |
| `EntityModel<T>` | A single child resource along with its own links |
| `CollectionModel<T>` | A collection of child resources and collection-level links |
| `PagedModel<T>` | A paginated collection with metadata and navigation links |
| `RepresentationModel<T>` | A custom model capable of holding links |

In the parent response, add a link to the collection endpoint. In the collection endpoint, return a `CollectionModel` containing item models.

### Domain and DTOs

Example domain model:

~~~java
public record Order(Long id, String orderNumber, String status) {}

public record OrderItem(
    Long id,
    Long orderId,
    Long productId,
    String sku,
    int quantity,
    long unitPrice
) {}

public record OrderResponse(
    Long id,
    String orderNumber,
    String status
) {}

public record OrderItemResponse(
    Long id,
    String sku,
    int quantity,
    long unitPrice
) {}
~~~

These types only illustrate the data needed for this lesson. In a real application, domain entities can be classes with behavior and relationships; DTOs are designed separately for API exposure.

### Assembler for the Parent Resource

The order assembler creates the self link and the link to the items collection:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        OrderResponse content = new OrderResponse(
            order.id(), order.orderNumber(), order.status());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).items(order.id()))
                .withRel("items"));
    }
}
~~~

The `items` link points to the collection endpoint. Creating the link does not load the line items; it simply advertises where clients can discover them.

### Assembler for Items

Each line item can have a self link and a link to the product:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderItemModelAssembler
        implements RepresentationModelAssembler<OrderItem, EntityModel<OrderItemResponse>> {

    @Override
    public EntityModel<OrderItemResponse> toModel(OrderItem item) {
        OrderItemResponse content = new OrderItemResponse(
            item.id(), item.sku(), item.quantity(), item.unitPrice());

        return EntityModel.of(content,
            linkTo(methodOn(OrderController.class)
                .item(item.orderId(), item.id()))
                .withSelfRel(),
            linkTo(methodOn(ProductController.class)
                .one(item.productId()))
                .withRel("product"));
    }
}
~~~

The example assumes `OrderItem` provides `orderId()` and `productId()`, and `ProductController.one(id)` is the product endpoint. If an item does not need a product link, you can omit the `product` relation.

### Controller for the Collection and Items

~~~java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderAssembler;
    private final OrderItemModelAssembler itemAssembler;

    OrderController(
            OrderService orderService,
            OrderModelAssembler orderAssembler,
            OrderItemModelAssembler itemAssembler) {
        this.orderService = orderService;
        this.orderAssembler = orderAssembler;
        this.itemAssembler = itemAssembler;
    }

    @GetMapping("/{orderId}")
    EntityModel<OrderResponse> one(@PathVariable Long orderId) {
        Order order = orderService.findById(orderId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return orderAssembler.toModel(order);
    }

    @GetMapping("/{orderId}/items")
    CollectionModel<EntityModel<OrderItemResponse>> items(
            @PathVariable Long orderId) {
        orderService.requireOrder(orderId);

        List<EntityModel<OrderItemResponse>> content =
            orderService.findItems(orderId).stream()
                .map(itemAssembler::toModel)
                .toList();

        return CollectionModel.of(content,
            linkTo(methodOn(OrderController.class).items(orderId)).withSelfRel(),
            linkTo(methodOn(OrderController.class).one(orderId)).withRel("order"));
    }

    @GetMapping("/{orderId}/items/{itemId}")
    EntityModel<OrderItemResponse> item(
            @PathVariable Long orderId,
            @PathVariable Long itemId) {
        OrderItem item = orderService.findItem(orderId, itemId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
        return itemAssembler.toModel(item);
    }
}
~~~

The example assumes `OrderService.requireOrder` verifies the order exists and `findItems` returns only items belonging to the specified order. `findItem(orderId, itemId)` must also scope by both IDs so clients cannot access an item from another order by swapping path parameters.

The controller returns `CollectionModel<EntityModel<OrderItemResponse>>`. When serialized to HAL, the serializer places items under `_embedded` using the collection relation and preserves each item's individual links.

The relation name in `_embedded` depends on `LinkRelationProvider` and the representation type. If you want a fixed name `items`, use a custom model annotated with `@Relation(collectionRelation = "items")` as shown in the next section, or configure an appropriate relation provider for your representation type.

## Naming Collection Relations

Relation names are part of the hypermedia contract. For the link from an order to its collection, the example uses `items`. For collection responses, the embedded relation can be inferred from the model type or explicitly configured.

If using a custom model for items:

~~~java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(value = "orderItem", collectionRelation = "items")
public class OrderItemModel extends RepresentationModel<OrderItemModel> {

    private final Long id;
    private final String sku;
    private final int quantity;

    public OrderItemModel(Long id, String sku, int quantity) {
        this.id = id;
        this.sku = sku;
        this.quantity = quantity;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public int getQuantity() {
        return quantity;
    }
}
~~~

`@Relation` lets you define the single-item relation with `value` and the collection relation with `collectionRelation`. Spring HATEOAS's `LinkRelationProvider` uses this metadata when resolving relations for representations.

Choose relation names by API semantics, not just Java class names. If clients already depend on `items`, changing the relation to `orderItems` can prevent clients from discovering the association even though the URI still exists.

## Empty Collections and Associations Without Elements

A to-many association is valid even when it has zero elements. For example, a draft order has no line items yet. Distinguish between:

- The collection exists but currently has 0 items.
- The association is not exposed or does not apply to that resource.
- The parent resource does not exist.
- The user lacks permission to view the collection.

If the order exists yet has no items, the collection endpoint typically returns `200 OK` with an empty collection and a self link:

~~~json
{
  "_links": {
    "self": { "href": "/orders/42/items" },
    "order": { "href": "/orders/42" }
  }
}
~~~

Do not return `404 Not Found` just because a collection has no items. `404` is appropriate when the parent resource or collection endpoint does not exist according to the contract. An empty collection is still a valid representation.

For an empty collection model, the serializer may need a fallback type to determine the embedded relation. You can provide a fallback type:

~~~java
CollectionModel<OrderItemModel> empty =
    CollectionModel.<OrderItemModel>empty()
        .withFallbackType(OrderItemModel.class)
        .add(linkTo(methodOn(OrderController.class).items(orderId)).withSelfRel());
~~~

Test empty responses to ensure relations and links remain consistent.

## Pagination for To-Many Associations

An association can contain thousands of items. You should not always load the entire collection just because the relationship is modeled as to-many.

When page-based pagination is needed, replace the collection method in the controller example above with a version accepting `Pageable` and using `PagedResourcesAssembler`:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;

@GetMapping("/{orderId}/items")
PagedModel<EntityModel<OrderItemResponse>> items(
        @PathVariable Long orderId,
        Pageable pageable,
        PagedResourcesAssembler<OrderItem> pagedAssembler) {

    Page<OrderItem> page = orderService.findItems(orderId, pageable);
    return pagedAssembler.toModel(page, itemAssembler);
}
~~~

The example assumes `OrderItemModelAssembler` implements `RepresentationModelAssembler<OrderItem, EntityModel<OrderItemResponse>>` and the service returns `Page<OrderItem>`. `PagedResourcesAssembler` converts the page into a `PagedModel`, generating pagination metadata and navigation links.

When replacing the collection method signature with the paginated version, update the `methodOn(OrderController.class).items(...)` call inside the order assembler to match the new signature, or use an appropriate link builder to generate the default collection URI. Do not keep two methods with the same `@GetMapping` and same path differing only in Java parameters, as their mappings will collide at runtime.

Clients should follow the `self`, `next`, `prev`, `first`, or `last` relations provided by the server instead of constructing query parameters manually. If total item counts are unnecessary, you can use `Slice` or a cursor-based collection with a `next` link.

## Embed the Association or Only Provide Links?

A to-many association does not have to embed all items inside the parent response. You can choose:

| Approach | Parent response | When appropriate |
| --- | --- | --- |
| Link to collection | Contains `_links.items` | Collection is large, loaded separately, or requires pagination |
| Embed summary | Contains summary data of items | Clients typically need a few small fields immediately |
| Embed full collection | Contains complete representations of items | Collection is small, tightly bounded, and usually read alongside the parent |

Link-first example:

~~~json
{
  "id": 42,
  "status": "DRAFT",
  "_links": {
    "self": { "href": "/orders/42" },
    "items": { "href": "/orders/42/items" }
  }
}
~~~

For example, a DTO having an array field named `items` does not automatically become a HAL embedded resource. That may simply be nested JSON data. In HAL, embedded resources are rendered by the serializer under `_embedded` by relation. If you need a HAL embedded collection, return the appropriate representation model and inspect the actual HAL output.

Linking to the collection is usually the more flexible option for large or paginated relationships. Embedding saves requests, yet makes the parent response larger and can leave embedded data stale when child resources change.

## Adding Elements to an Association

A collection resource often provides an endpoint for adding elements. For order items, the API can accept a command to add a line item:

~~~java
public record AddOrderItemRequest(
    Long productId,
    int quantity
) {}
~~~

The controller can declare:

~~~java
import java.net.URI;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;

@PostMapping("/{orderId}/items")
ResponseEntity<EntityModel<OrderItemResponse>> addItem(
        @PathVariable Long orderId,
        @RequestBody AddOrderItemRequest request) {

    OrderItem created = orderService.addItem(orderId, request);
    EntityModel<OrderItemResponse> body = itemAssembler.toModel(created);

    return ResponseEntity
        .created(URI.create(body.getRequiredLink("self").getHref()))
        .body(body);
}
~~~

The example assumes the service verifies the product exists, the order still allows modifications, the quantity is valid, and the user has edit permission. The `PostMapping`, `RequestBody`, `ResponseEntity`, and `URI` imports must be declared in the controller.

An order response can expose the `items` link to the collection; the client follows the link and sends a POST to the collection endpoint when the contract permits adding items. If you want to describe HTTP methods and request fields for clients, attach affordances to the link and negotiate an affordance-capable media type.

## Removing Elements and Distinguishing Item Deletion from Unlinking

`DELETE` requires clear semantics:

- Removing an association means severing the link between parent and child resources.
- Deleting a child resource means the resource itself no longer exists.

These two actions are not the same. If a product is used across many orders, removing a line item from one order must not delete the product.

With `OrderItem` as an association resource owned by an order, the endpoint:

~~~http
DELETE /orders/42/items/101
~~~

can mean removing line item 101 from order 42. The service must verify that the item actually belongs to order 42, the order still allows changes, and the user is authorized to perform the action.

If an association is purely a membership between two independent resources, you can use a dedicated relationship endpoint, such as `/projects/5/members/12`, so delete semantics only remove the membership. Document clearly what gets deleted.

## Security and Integrity of Associations

Never rely on published links to conclude a client is authorized to act. The server must check:

- Does the user have access to the parent resource?
- Does the child resource belong to the parent resource?
- Does the user have permission to view or modify the association?
- Does the current state allow adding or removing elements?
- Does the operation violate business limits such as maximum quantity or duplicate membership?
- Do the tenants or owners of both sides match?

In particular, endpoints like `/orders/{orderId}/items/{itemId}` must verify both identifiers. If you look up an item solely by `itemId` and ignore `orderId`, a client could use one order's path to access an item belonging to a different order.

For sensitive data, enforce item-level permissions before including items in a collection. Omitting a link or skipping embedding does not replace authorization.

## Performance and Consistency

To-many associations can produce large responses and expensive queries. Consider:

- Using projections/DTOs containing only fields clients need.
- Avoiding N+1 queries when loading items and related entities; use batch queries or appropriate fetch strategies.
- Paginating large collections.
- Enforcing a maximum page size so clients cannot request excessive data.
- Using stable sorting with a unique tie-breaker to reduce duplicate or missing items when data changes.
- Considering caching and ETags if collections are read frequently.
- Defining how collections update when parent resources or items change.

If a collection changes continuously, clients paging by offset can observe items shifting across pages. For large or rapidly changing datasets, cursor pagination may be a better fit.

If multiple users modify an association concurrently, define conflict rules. You can use ETag/If-Match on the parent or association resource, transactions, and domain/database constraints.

## Testing To-Many Associations

Tests should cover links from the parent resource, collection responses, item links, and business rules.

Example with Spring MVC Test:

~~~java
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
class OrderAssociationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void orderExposesItemsCollectionLink() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.items.href")
                .value(endsWith("/orders/42/items")));
    }

    @Test
    void itemsCollectionEmbedsEachItemWithSelfLink() throws Exception {
        mockMvc.perform(get("/orders/{orderId}/items", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._embedded.items").isArray())
            .andExpect(jsonPath("$._embedded.items[0]._links.self.href").exists());
    }
}
~~~

The example assumes order 42 exists, has at least one line item, and the collection relation is configured as `items`. If your application's default relation differs, adjust the JSONPath to match the actual contract.

Cases worth testing:

1. Parent resource exposes the relation to the collection with the right URI.
2. Collection contains exactly the items belonging to the parent resource.
3. Each item has a self link pointing to the right endpoint.
4. Empty collections return a valid response with a self link.
5. Large collections return proper pagination metadata and links.
6. Items not belonging to the parent cannot be accessed via the nested endpoint.
7. Adding a valid item returns the appropriate status and Location header.
8. Removing an association does not accidentally delete an independent resource.
9. Unauthorized users cannot read or modify the association.
10. Relations and schemas do not change unintentionally when refactoring class or controller names.

## Common Pitfalls

**Directly serializing JPA collections.** This can leak persistence structure, trigger serialization cycles, or load unintended data. Use DTOs, assemblers, and HATEOAS models.

**Assuming to-many must always be embedded.** Relationships with many elements usually fit a dedicated collection endpoint and a link from the parent resource.

**Confusing an association with a child resource.** If the relationship has attributes such as quantity or role, the association itself may need to be a standalone resource.

**Using IDs so clients assemble URIs themselves.** Expose relations and hrefs so clients discover collections, items, and operations.

**Returning 404 when a collection is empty.** If the parent exists and the collection is valid yet currently has zero items, return an empty collection instead of treating the collection as nonexistent.

**Failing to verify that an item belongs to its parent.** Always verify both the parent ID and the item ID on nested endpoints.

**Confusing unlinking an association with deleting a resource.** Define DELETE semantics clearly to avoid accidentally deleting resources used elsewhere.

**Not paginating large collections.** Large payloads and deep queries can slow down the API. Use `PagedModel`, `Slice`, or a suitable cursor.

**Treating links as access permissions.** The server must authenticate, authorize, and validate state when handling requests.

## Conclusion

A to-many association represents a relationship from one resource to zero or more related resources. In REST/HATEOAS, the flexible pattern is exposing a link relation from the parent resource to a collection endpoint, returning the collection via `CollectionModel` or `PagedModel`, and providing self links for each item. When an association carries its own data or lifecycle, treat it as an association resource.

Make explicit decisions about item URIs, relation names, embed/link policies, pagination, and add/remove semantics. Use assemblers to build representations, enforce permissions on both parent and item, avoid N+1 queries, and test empty collections, item links, and conflict cases. This design lets clients discover relationships without depending on JPA structures or hand-built URL rules.
