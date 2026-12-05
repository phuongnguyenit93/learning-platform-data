# Item Relations

When Spring HATEOAS represents a collection, clients need to know the relation name used both for the collection and for an individual resource. These two concepts are related yet distinct. `itemRelation` names the relation of a single item; `collectionRelation` names the relation of the collection containing those items. Spring HATEOAS lets you declare both names using the `@Relation` annotation on the resource type.

For example, a single order is the `order` item, while a set of orders is `orders`. When the API returns a HAL collection, the key under `_embedded` is typically `orders`; the elements inside the array are individual order representations. If an order representation is embedded as a single resource elsewhere, the item's relation is `order`. Explicit naming helps clients understand what kind of resource they are receiving.

## Item Relation and Collection Relation

Relations describe the meaning of a resource or link in a hypermedia context. For a resource type that can appear individually or inside a collection, you should define both an item name and a collection name:

| Property | Meaning | Example |
| --- | --- | --- |
| `itemRelation` | Relation used to identify a single resource of that type. | `order` |
| `collectionRelation` | Relation used to identify a collection of resources of the same type. | `orders` |

With the order example, `order` describes one specific order; `orders` describes the collection of orders. Relation names are typically short, stable, domain-meaningful tokens. Do not leave clients guessing names inferred from Java class names or English pluralization rules.

These two relations also differ from the relation of a `Link`. `withRel("self")` or `withRel("orders")` creates a link inside `_links`. `@Relation` supplies names for representations embedded in hypermedia. The annotation neither adds links to the model automatically nor replaces `withRel(...)`.

## Declaring `@Relation`

Spring HATEOAS provides the `org.springframework.hateoas.server.core.Relation` annotation. You can declare both the item relation and the collection relation on a resource model:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal totalAmount;

    public OrderModel(UUID id, String status, BigDecimal totalAmount) {
        this.id = id;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

`OrderModel` is the API-facing representation. It extends `RepresentationModel` so it can carry links; data fields are exposed via getters. `@Relation` declares the two relation names for this model type. It does not affect the class name, endpoint paths, or database table structure.

If the application uses a DTO wrapped in `EntityModel`, you can declare `@Relation` on the content type that the relation provider inspects to identify the resource. Whether you choose a custom `RepresentationModel` or `EntityModel<DTO>`, ensure the annotation is placed on the resource type used when constructing embedded representations.

## How Relations Are Used in HAL

HAL represents embedded resources inside `_embedded`. When an order collection is returned, the collection relation determines the key holding the array of items:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042",
        "status": "PENDING",
        "totalAmount": 125000,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders"
    }
  }
}
```

Here, `orders` is the collection relation and the key inside `_embedded`. Each element is an `OrderModel` representation; each element itself can carry a `self` link so clients can access it individually. HAL does not wrap each array element with an `order` key. `itemRelation` still matters when the relation provider needs the name of a single resource, while `collectionRelation` names the collection.

Distinguishing `_embedded` and `_links`:

- `_embedded.orders` holds representations of the embedded orders.
- `_links.self` points to the orders collection itself.
- `_links` inside each item can contain `self`, `customer`, `invoice`, or other order relations.

If the API only wants to provide a link to the collection without embedding its contents, add a link using `withRel("orders")`. When the client follows that link, the collection endpoint returns `_embedded.orders`.

## Building Collections with CollectionModel

The assembler converts the domain entity into an `OrderModel` and creates a `self` link for each item:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());

        model.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());

        return model;
    }
}
```

The controller builds the collection with `CollectionModel` and adds a `self` link for the collection:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<OrderModel> all() {
        List<OrderModel> orders = service.findAll().stream()
                .map(assembler::toModel)
                .toList();

        return CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    OrderModel one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }
}
```

When Spring HATEOAS serializes `CollectionModel<OrderModel>` to HAL, the relation provider determines the collection name from the item type. `@Relation(collectionRelation = "orders")` ensures the collection has an explicit name; item models still carry their own links added by the assembler.

## Relation Providers and Default Names

Spring HATEOAS uses `LinkRelationProvider` to resolve item and collection relations. The provider can read `@Relation` metadata or apply default rules to Java types. Without the annotation, names are inferred from the resource type and the provider's rules; this is convenient for simple examples, but may produce names that do not fit the API contract.

For APIs consumed long-term by clients, declare relations explicitly with `@Relation`. That way, renaming the `OrderModel` class to `PurchaseResource` does not accidentally change the published `order` and `orders` relations.

You can verify the relations returned by the provider in a unit test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.LinkRelation;
import org.springframework.hateoas.server.LinkRelationProvider;

@SpringBootTest
class OrderRelationTest {

    @Autowired
    LinkRelationProvider relationProvider;

    @Test
    void declaresSingularAndCollectionRelations() {
        assertThat(relationProvider.getItemResourceRelFor(OrderModel.class))
                .isEqualTo(LinkRelation.of("order"));
        assertThat(relationProvider.getCollectionResourceRelFor(OrderModel.class))
                .isEqualTo(LinkRelation.of("orders"));
    }
}
```

This test confirms that relation metadata is resolved according to the annotation. If the application configures its own provider, verify the actual provider injected by Spring, because default rules or custom providers can change the returned names.

## Distinguishing Item Relations from Link Relations

An item inside a collection can also carry links. Embedded item relations and link relations are two distinct layers of information:

| Component | Typical Location in HAL | Purpose |
| --- | --- | --- |
| Item relation | Relation name resolved by the relation provider for a single resource. | Identifies the type of an embedded resource. |
| Collection relation | Key of the collection inside `_embedded`. | Identifies a collection of items of the same type. |
| Link relation | Key inside `_links`, such as `self`, `next`, `customer`. | Describes the navigation relationship to a target URI. |

For example, `orders` in `_embedded.orders` identifies the orders collection; `self` in `_links.self` identifies the URI of the current collection or item; `customer` in `_links.customer` leads to the related customer. Never use `itemRelation` to construct a `self` link or as a substitute for a navigation relation.

## Naming Relations Stably

Relations are part of the contract clients rely on to locate resources. Therefore, choose names by business semantics and keep them consistent across endpoints:

- Use singular nouns for items, such as `order`, `product`, `customer`.
- Use clear collection names, such as `orders`, `products`, `customers`.
- Use standard IANA relations when semantics match, such as `self`, `next`, `prev`, or `collection` for links.
- For domain-specific relationships, choose meaningful tokens or URI relations and document them in the API contract.
- Never change a relation solely because a class, package, or storage structure was renamed.

Do not derive relations from database table names. An API resource may aggregate multiple entities, and one entity can be represented from multiple perspectives. Relation names should describe the resource as seen by the client.

## Testing Relations in HAL Responses

HTTP tests confirm that the collection is serialized under the expected relation and each item has a `self` link:

```java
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
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void collectionUsesConfiguredRelation() throws Exception {
        mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._embedded.orders").isArray())
                .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
                .andExpect(jsonPath("$._links.self.href").exists());
    }
}
```

The test fixture must contain at least one order if the test accesses element `[0]`. For empty collections, check the response according to your application's HAL rules without assuming the first element exists. Combining unit tests for `LinkRelationProvider` with MockMvc tests protects both the configured relation names and the actual JSON received by clients.

Common pitfalls:

| Mistake | Consequence | How to Handle |
| --- | --- | --- |
| Declaring only `collectionRelation` | The collection name is explicit, but the item relation may fall back to defaults. | Declare both `itemRelation` and `collectionRelation` when a clear contract is needed. |
| Confusing `itemRelation` with `withRel` | Expecting the annotation to add a link automatically when the response lacks it. | Use an assembler and `withRel` to create navigation links. |
| Renaming a class changes default relations | Clients depend on names inferred from implementation. | Declare relations explicitly using `@Relation`. |
| Using an item name for the collection key | Clients struggle to distinguish a single item from a collection of items. | Use singular for items, plural or collective names for collections. |
| Testing solely against Java annotations | HAL JSON may use a different provider or configuration. | Test both the provider and actual HTTP responses. |

## Design Principles

- Define the item relation and the collection relation separately.
- Use `@Relation(itemRelation = "...", collectionRelation = "...")` on the appropriate resource type.
- Use `CollectionModel` to represent collections; add navigation links separately via the `Link` API.
- Treat `itemRelation` and `collectionRelation` as resource-naming metadata; do not confuse them with `rel` of links inside `_links`.
- Keep relations stable when renaming classes or internal structures.
- Test the relation provider and the HAL JSON received by clients.

When item relations and collection relations are clearly defined, representations of individual resources and collections can be recognized consistently. Clients rely on relation names to interpret hypermedia content, while the application remains free to change internal classes and structures without breaking the public contract.
