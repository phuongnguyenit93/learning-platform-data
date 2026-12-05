# What is LinkRelation?

`LinkRelation` in Spring HATEOAS represents **the semantics of the relationship between the current resource and the linked resource**. A link has a target URI (`href`) and a relation (`rel`). The URI tells the client where it can go; the relation tells the client what that link means in the context of the representation.

For example, an order might contain a `self` link pointing to the order itself, a `collection` link pointing to the orders collection, and a `cancel` link pointing to the order cancellation endpoint. Spring HATEOAS uses the `LinkRelation` type to represent relations explicitly in code, while also providing standard relations via `IanaLinkRelations` and a mechanism to resolve relation names for resources via `LinkRelationProvider`.

## Objectives

After this lesson, you will be able to:

- Distinguish between `rel` and `href` in a hypermedia link.
- Use `LinkRelation` and `IanaLinkRelations` in Spring HATEOAS.
- Choose a standard relation or define an extension relation for business logic.
- Use `LinkRelationProvider` and `@Relation` to resolve relations for items and collections.
- Attach relations to `Link`, `EntityModel`, and HAL representations.
- Test relations to keep the API contract stable.

## What does a relation describe?

A hypermedia link can be understood through two core components:

| Component | Question answered | Example |
|---|---|---|
| `href` | Which URI does the client navigate to? | `/orders/42` |
| `rel` | What relationship does this link have with the current resource? | `self`, URI relation `orders`, URI relation `cancel` |

Example of a HAL representation:

```json
{
  "id": 42,
  "status": "NEW",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "https://api.example.test/rels/orders": {
      "href": "https://api.example.test/orders"
    },
    "https://api.example.test/rels/order/cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

`self` and the other two URI relations are relation names. The value in `href` is the target address. When the server changes the mapping from `/orders/42` to `/sales/orders/42`, the client can still look up the `self` relation and follow the new `href`. Therefore, a relation should have stable semantics within the API contract.

A relation is not an HTTP method. `cancel` might point to an endpoint that accepts `POST`, but the relation itself does not tell the client the method, request body schema, or required fields. If you need to describe operation details, use affordances and a media type that supports operation descriptions, such as HAL-FORMS.

## `LinkRelation` in Spring HATEOAS

`org.springframework.hateoas.LinkRelation` is a value type used to represent the relation of a `Link`. You can create a relation using `LinkRelation.of(...)`:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

LinkRelation selfRel = LinkRelation.of("self");
LinkRelation ordersRel = LinkRelation.of("https://api.example.test/rels/orders");

Link self = Link.of("https://api.example.test/orders/42", selfRel.value());
Link orders = Link.of("https://api.example.test/orders", ordersRel.value());
```

`LinkRelation` helps separate the relation value from the string used when creating links. This is useful when relations are shared across assemblers, controllers, and test components. When you need the string value, call `value()`.

Spring HATEOAS also lets you set the relation directly on the link builder:

```java
Link self = linkTo(methodOn(OrderController.class).one(42L))
    .withSelfRel();

Link collection = linkTo(methodOn(OrderController.class).all())
    .withRel("https://api.example.test/rels/orders");
```

`withSelfRel()` creates the standard `self` relation. `withRel(...)` sets a custom relation. If the relation is already represented as a `LinkRelation`, you can pass its value with `.withRel(relation.value())`.

## Standard Relations and `IanaLinkRelations`

IANA maintains a registry of standard link relations shared across the Web. Spring HATEOAS provides the `IanaLinkRelations` class with corresponding constants to avoid retyping relation names and reduce typos.

Some common relations:

| Spring Constant | Relation Value | Common Meaning |
|---|---|---|
| `IanaLinkRelations.SELF` | `self` | The current resource |
| `IanaLinkRelations.NEXT` | `next` | The next page or item |
| `IanaLinkRelations.PREV` | `prev` | The previous page or item |
| `IanaLinkRelations.FIRST` | `first` | The first page of a paginated collection |
| `IanaLinkRelations.LAST` | `last` | The last page of a paginated collection |
| `IanaLinkRelations.ALTERNATE` | `alternate` | An alternate representation or resource |
| `IanaLinkRelations.RELATED` | `related` | A related resource |

Example of using standard relations:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link self = Link.of("/orders/42", IanaLinkRelations.SELF.value());
Link next = Link.of("/orders?page=1", IanaLinkRelations.NEXT.value());
Link previous = Link.of("/orders?page=0", IanaLinkRelations.PREV.value());
```

In code that creates links from controllers, you can use the corresponding builder method directly such as `withSelfRel()`, or use `withRel(IanaLinkRelations.NEXT.value())` when the relation is chosen dynamically.

You should prefer standard relations when the link meaning is already defined by IANA. Clients can understand `self`, `next`, or `related` with common semantics without needing an API-specific definition.

## Extension Relations for Business Logic

APIs often have domain-specific relations such as `approve`, `cancel`, `submit`, `shipment`, or `invoice`. If a relation is not in the standard registry, you should identify the extension relation using an absolute URI controlled by the API's organization.

Example:

```java
import org.springframework.hateoas.LinkRelation;

final class OrderRelations {

    static final LinkRelation CANCEL = LinkRelation.of(
        "https://api.example.test/rels/order/cancel"
    );

    static final LinkRelation APPROVE = LinkRelation.of(
        "https://api.example.test/rels/order/approve"
    );

    private OrderRelations() {
    }
}
```

The assembler uses the named relations:

```java
record Order(long id, String status) {
    boolean canCancel() {
        return status.equals("NEW");
    }

    boolean canApprove() {
        return status.equals("SUBMITTED");
    }
}

record OrderView(long id, String status) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status());
    }
}

interface OrderService {
    Order findById(long id);
    void cancel(long id);
    void approve(long id);
}
```

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler {

    EntityModel<OrderView> toModel(Order order) {
        EntityModel<OrderView> model = EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()
        );

        if (order.canCancel()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel(OrderRelations.CANCEL.value()));
        }

        if (order.canApprove()) {
            model.add(linkTo(methodOn(OrderController.class).approve(order.id()))
                .withRel(OrderRelations.APPROVE.value()));
        }

        return model;
    }
}
```

The controller declares the methods referenced by the assembler so Spring HATEOAS can inspect the mappings and generate URIs:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orders, OrderModelAssembler assembler) {
        this.orders = orders;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        return assembler.toModel(orders.findById(id));
    }

    @PostMapping("/{id}/cancellation")
    void cancel(@PathVariable long id) {
        orders.cancel(id);
    }

    @PostMapping("/{id}/approval")
    void approve(@PathVariable long id) {
        orders.approve(id);
    }

    @GetMapping
    String all() {
        return "orders";
    }
}
```

The `canCancel()` and `canApprove()` methods represent the business rules in this example. In a real application, the condition for advertising a link may also depend on the current principal's permissions. The service must still re-validate state and permissions when the client calls the endpoint.

You should not use arbitrary short relation names like `cancel` as part of a public contract without a clear namespacing convention. Two independent APIs might accidentally assign different meanings to the same name. URI relations help avoid namespace collisions and can point to documentation describing the relationship.

## `LinkRelationProvider` and Item/Collection Relations

Spring HATEOAS provides `LinkRelationProvider` to determine the relation used for a single resource and a collection of resources. This is especially useful when creating a `CollectionModel`, where HAL needs a relation for the items inside `_embedded`.

The `LinkRelationProvider` interface provides the main methods:

- `getItemResourceRelFor(Class<?>)`: retrieves the relation for a single item.
- `getCollectionResourceRelFor(Class<?>)`: retrieves the relation for a collection of items.
- `supports(Class<?>)`: checks whether the provider supports the requested type.

For example, an assembler can receive the provider via dependency injection:

```java
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;
import org.springframework.stereotype.Component;

@Component
class OrderRelationNames {

    private final LinkRelationProvider relations;

    OrderRelationNames(LinkRelationProvider relations) {
        this.relations = relations;
    }

    LinkRelation itemRelation() {
        return relations.getItemResourceRelFor(OrderModel.class);
    }

    LinkRelation collectionRelation() {
        return relations.getCollectionResourceRelFor(OrderModel.class);
    }
}
```

Spring HATEOAS has a default provider that uses singular/plural rules to infer relation names. However, automatic inference does not always work well for irregular words or domain terminology. You can declare them explicitly using the `@Relation` annotation.

```java
import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(
    itemRelation = "https://api.example.test/rels/order",
    collectionRelation = "https://api.example.test/rels/orders"
)
public class OrderModel extends RepresentationModel<OrderModel> {

    private final long id;
    private final String status;

    public OrderModel(long id, String status) {
        this.id = id;
        this.status = status;
    }

    public long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

With the annotation above, both the item relation and the collection relation are identified by URIs. `LinkRelationProvider` reads this metadata to return the appropriate relation. If a representation has a domain name that does not follow regular pluralization rules, declaring it explicitly avoids relying on inference.

## Using Relations When Creating Collection Models

When returning a collection, the collection relation determines the property name inside `_embedded`. You can create a `CollectionModel` along with a link to the collection endpoint:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.LinkRelationProvider;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

class OrderCollectionAssembler {

    private final LinkRelationProvider relations;

    OrderCollectionAssembler(LinkRelationProvider relations) {
        this.relations = relations;
    }

    CollectionModel<OrderModel> toCollectionModel(List<OrderModel> orders) {

        LinkRelation collectionRel = relations
            .getCollectionResourceRelFor(OrderModel.class);

        Link self = linkTo(methodOn(OrderController.class).all())
            .withRel(collectionRel.value());

        return CollectionModel.of(orders, self);
    }
}
```

In a real API, a `RepresentationModelAssembler` can convert each domain object into an `EntityModel`, and then `CollectionModel` wraps the items and adds collection-level links. For pagination, `PagedResourcesAssembler` creates a `PagedModel` with metadata and page navigation relations such as `first`, `prev`, `next`, `last`.

## Relations in HAL

HAL represents links inside the `_links` property. Each key inside `_links` is a relation; each relation has one or more link objects depending on the response structure.

Example:

```json
{
  "id": 42,
  "status": "NEW",
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "https://api.example.test/rels/order/cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

URI-based extension relations can be long. HAL supports CURIEs (Compact URIs) to represent URI relations with a shorter name, provided the API declares the corresponding CURIE in the `curies` link. When using CURIEs, clients need to understand how to expand the shortened name back to the original URI relation. Do not change the meaning of a CURIE prefix or published relation without managing contract compatibility.

## Testing Relations

Tests should verify that expected relations are present and unavailable relations do not appear. Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderRelationControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @Test
    void publishesSelfAndCancelRelationsForCancellableOrder() throws Exception {
        given(orders.findById(42L)).willReturn(new Order(42L, "NEW"));

        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links['https://api.example.test/rels/order/cancel'].href")
                .exists());
    }
}
```

In this example, `@Import` registers the assembler in the test slice and the mocked `OrderService` returns a `NEW` order, so the assembler advertises the `cancel` relation. If the API uses CURIEs, test both `curies` and the shortened relation name received by the client.

Additional tests should cover:

- The standard `self` relation always points to the current resource's URI.
- Collection relations use the exact name declared in `@Relation`.
- Action relations only appear when state and permissions allow.
- Custom relations preserve the published URI or CURIE.
- Clients can look up relations semantically and follow `href` without constructing URIs.

## Contract Evolution and Common Pitfalls

Relations are part of the hypermedia contract. Changing `rel` can prevent older clients from finding a link, even if `href` still works. Conversely, changing `href` while keeping the relation unchanged can remain compatible with clients that discover links dynamically.

| Mistake | Consequence | How to Handle |
|---|---|---|
| Confusing `rel` with `href` | Clients treat the relation name as an access address | Use `rel` to understand meaning and `href` to navigate |
| Using a standard relation with wrong semantics | Clients misinterpret the link | Pick the IANA relation with the right meaning or define an extension relation |
| Using unnamespaced short custom names | Easy collisions between APIs | Use absolute URI relations or CURIEs with a convention |
| Renaming a relation without version management | Old clients cannot find the action | Keep relations stable or publish a compatible transition |
| Assuming a relation describes the HTTP method | Clients do not know how to send the request | Use appropriate affordances/media types when describing operations |
| Letting the provider infer unsuitable names | Item/collection relations have wrong semantics | Declare `@Relation` explicitly |

## Key Takeaways

`LinkRelation` represents the meaning of a link; `href` is the target URI. Use `IanaLinkRelations` for standard relations like `self`, `next`, `prev`, `first`, and `last`. For domain-specific relationships, use stable URI relations and manage namespaces. `LinkRelationProvider` resolves relations for items and collections; `@Relation` helps explicitly declare singular and plural names. When serializing HAL, relations become keys in `_links` or collection names in `_embedded`, so test them and keep their semantics stable so clients can evolve alongside the API.
