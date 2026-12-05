# Relation collection

In hypermedia, a resource may need to indicate the collection it belongs to, and a collection may advertise its member resources. IANA registers two link relations, `collection` and `item`, to express these two link directions. The `collection` relation indicates that the link target is a resource representing a collection; the `item` relation indicates that the target is a member of the collection represented by the resource containing the link.

Spring HATEOAS provides `IanaLinkRelations.COLLECTION` and `IanaLinkRelations.ITEM` to create these links without typing relation names manually. When serialized as HAL, they appear in `_links`. Be sure to distinguish the IANA link relations `collection`/`item` from the relation used as the `_embedded` key, such as `orders`, determined by `@Relation` or `LinkRelationProvider`.

## Meaning of collection in the IANA registry

`collection` and `item` are defined in RFC 6573, *The Item and Collection Link Relations*. They are standard link relations registered in the IANA Link Relation Type Registry.

| Relation | Meaning | Common link direction |
| --- | --- | --- |
| `collection` | Target IRI points to a resource representing a collection. | From a resource to a related collection, typically the collection containing that item. |
| `item` | Target IRI points to a resource that is a member of the collection represented by the context IRI. | From a collection to each member item. |

For example, an individual order can link to the order collection:

```http
GET /api/orders/o-42 HTTP/1.1
Host: shop.example

HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders>; rel="collection"

{
  "id": "o-42",
  "status": "PAID"
}
```

In the response above, the context is the representation of `/api/orders/o-42`; the target of the `collection` relation is `/api/orders`, the resource representing the set of orders. The relation only asserts that the target is a collection; whether that collection contains the context resource is determined by the API's semantics.

In the opposite direction, a collection can link to each item:

```http
GET /api/orders HTTP/1.1
Host: shop.example

HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders/o-42>; rel="item"
Link: </api/orders/o-43>; rel="item"

{
  "count": 2
}
```

Here, the context is the `/api/orders` collection; each `item` target is a member resource. A collection can have multiple links with the `item` relation.

## Distinguishing collection from self, up, and other relations

These relations have distinct meanings, even though they may appear together on a single representation:

| Relation | Meaning | Example |
| --- | --- | --- |
| `self` | URI identifying the current representation itself. | Order `o-42` links to itself at `/api/orders/o-42`. |
| `collection` | URI of a resource representing a collection. | Order `o-42` links to `/api/orders`. |
| `item` | URI of a member within a collection. | The orders collection links to `/api/orders/o-42`. |
| `up` | URI of a parent resource in a hierarchy. | A nested line item within an order links up to the parent order. |
| `next` / `prev` | URI of the next or previous page in paginated navigation. | Page 0 links with `next` to page 1. |

Do not replace `collection` with `up` merely because the collection sits higher in the URL path. `up` expresses a hierarchical relationship; `collection` identifies the target as a collection resource according to RFC 6573 semantics. Similarly, `next` is not a link to a collection in general, but a navigation link to the next page.

A resource can have both `self` and `collection`:

```json
{
  "id": "o-42",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "collection": {
      "href": "https://shop.example/api/orders"
    }
  }
}
```

`self` helps the client identify the order's URI; `collection` tells the client where the related collection resource resides. The client can follow this link instead of deriving `/api/orders` from the item URI.

## The collection relation in HAL

In HAL, link relations are placed under `_links`. An order can advertise `collection` as follows:

```json
{
  "id": "o-42",
  "status": "PAID",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    },
    "collection": {
      "href": "https://shop.example/api/orders"
    }
  }
}
```

A collection can advertise `item` links:

```json
{
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders"
    },
    "item": [
      {
        "href": "https://shop.example/api/orders/o-42"
      },
      {
        "href": "https://shop.example/api/orders/o-43"
      }
    ]
  }
}
```

HAL allows a relation to have multiple links; when multiple targets share the same relation, the relation value is serialized as an array of links. However, a collection is not required to advertise every item via `_links.item` if the items are already embedded in `_embedded` with their own links. Choose the representation style that fits the collection size and the client's navigation needs.

## Distinguishing IANA item links from embedded relations

This is a common point of confusion when using Spring HATEOAS:

- `IanaLinkRelations.ITEM` is a link relation in `_links`, meaning the target is a member of the current collection.
- `@Relation(itemRelation = "order", collectionRelation = "orders")` names the embedded item and collection keys in `_embedded`.
- `_embedded.orders` is an array of embedded representations; the name `orders` does not automatically become the IANA `item` relation.

For example, a HAL collection can contain both structures:

```json
{
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders"
    },
    "item": [
      { "href": "https://shop.example/api/orders/o-42" },
      { "href": "https://shop.example/api/orders/o-43" }
    ]
  },
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "_links": {
          "self": { "href": "https://shop.example/api/orders/o-42" }
        }
      },
      {
        "id": "o-43",
        "_links": {
          "self": { "href": "https://shop.example/api/orders/o-43" }
        }
      }
    ]
  }
}
```

In many APIs, `_embedded.orders` together with each item's `self` link is sufficient for clients to browse the collection. Explicit `item` links can be useful for clients that only want to discover member URIs without reading embedded payloads. Do not add both mechanically if they provide no benefit to clients.

## Using IanaLinkRelations in Spring HATEOAS

Spring HATEOAS provides `IanaLinkRelations` in the `org.springframework.hateoas` package. Using standard constants prevents typos and makes the relation semantics explicit in code:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

Link collectionLink = linkTo(methodOn(OrderController.class)
        .all()).withRel(IanaLinkRelations.COLLECTION);

Link itemLink = linkTo(methodOn(OrderController.class)
        .one(order.getId())).withRel(IanaLinkRelations.ITEM);
```

`methodOn(...)` describes the controller mapping so Spring HATEOAS can build the URI from the declared route. It does not invoke the actual endpoint. `withRel(...)` attaches the IANA relation to the link; the HAL serializer places the link under `_links`.

Do not write `withRel("orders")` and assume it is the IANA `collection` relation. `orders` may be an extension relation defined by the API contract or the collection relation for an embedded model, whereas the standard IANA relation is the token `collection`.

## Advertising collection and item links in CollectionModel

`CollectionModel<T>` represents a collection resource in Spring HATEOAS. Items can be individual `RepresentationModel` instances, each with a `self` link; the collection has a `self` link and can optionally include explicit `item` links.

Declaring the model for an order:

```java
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public class OrderResource extends RepresentationModel<OrderResource> {

    private final UUID id;
    private final String status;

    public OrderResource(UUID id, String status) {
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

The item assembler adds a `self` link and a link to the collection:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.stereotype.Component;

@Component
class OrderResourceAssembler {

    OrderResource toModel(Order order) {
        OrderResource resource = new OrderResource(
                order.getId(), order.getStatus().name());

        resource.add(linkTo(methodOn(OrderController.class)
                .one(order.getId())).withSelfRel());
        resource.add(linkTo(methodOn(OrderController.class)
                .all()).withRel(IanaLinkRelations.COLLECTION));

        return resource;
    }
}
```

Controller creating the collection model:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OrderController {

    private final OrderService service;
    private final OrderResourceAssembler assembler;

    OrderController(OrderService service, OrderResourceAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/api/orders", produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<OrderResource> all() {
        List<OrderResource> resources = service.findAll().stream()
                .map(assembler::toModel)
                .toList();

        CollectionModel<OrderResource> collection = CollectionModel.of(
                resources,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());

        for (OrderResource resource : resources) {
            collection.add(resource.getRequiredLink(IanaLinkRelations.SELF)
                    .withRel(IanaLinkRelations.ITEM));
        }

        return collection;
    }
}
```

The example above explicitly adds an `item` link for each item based on the resource's `self` link. For large or paginated collections, looping and advertising every `item` link can bloat the response; usually `_embedded.orders` with a `self` link on each embedded resource, or pagination links, is enough. `Order`, `OrderService`, and the `findAll()` query are domain components of the application.

If you only need a `CollectionModel` with embedded items, you do not need to add `_links.item` for every item. `@Relation` determines the `_embedded.orders` key; `IanaLinkRelations.ITEM` is only needed when you want to explicitly advertise that standard link relationship.

## Collection in paginated APIs

Large collections are typically divided into pages. In that case, a page resource can include:

- `self`: URI of the current page.
- `first` and `last`: first and last pages if provided by the API.
- `prev` and `next`: previous and next pages when they exist.
- `collection`: link to the overall collection resource if the API defines a separate collection URI.
- `_embedded.orders`: items belonging to the current page.

Do not use `item` in place of `next`. `item` leads to a member of the collection; `next` leads to another page. If the client needs to open a specific order, it follows the `item` link or the embedded order's `self` link. If it needs to continue paging, it follows `next`.

With `PagedResourcesAssembler`, pagination links are generated based on the `Page` and the current request. You can add the `collection` relation if the API contract defines a stable collection URI distinct from the page URI. Do not assign the `collection` relation to every page's `self` link if doing so blurs the meaning of the target resource.

## Collection relation and API evolution

Standard relations have the advantage that clients can recognize their semantics without learning custom extension names. If a resource advertises `collection`, the client knows the target represents the collection. If a collection advertises `item`, the client knows the target is a member.

When changing routes or backend layout, the server can keep the relation intact while changing `href`:

```json
{
  "_links": {
    "collection": {
      "href": "https://shop.example/api/v2/orders"
    }
  }
}
```

Clients continue following the `collection` relation without constructing paths themselves. If the target's meaning changes, choose another appropriate relation or a clearly defined extension relation; do not reuse `collection` for a resource that does not represent a collection.

For domain-specific associations such as `ordersForCustomer`, an extension relation can be used if the semantics differ from a general collection. Extension relations should be documented, and for public APIs, URI-based relations can be used to avoid naming conflicts. Do not pick an arbitrary short token and expect every client to understand IANA semantics.

## Testing collection and item relations

MockMvc can verify that an item resource advertises a link to its collection and that a collection response has a `self` link and a stable embedded relation:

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
class CollectionRelationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void itemPointsToItsCollection() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._links.collection.href")
                        .value(org.hamcrest.Matchers.endsWith("/api/orders")));
    }

    @Test
    void collectionEmbedsOrdersAndExposesItsSelfLink() throws Exception {
        mockMvc.perform(get("/api/orders")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.orders").isArray())
                .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
    }
}
```

If the collection advertises explicit `item` links, add an assertion for `$._links.item`. When multiple items share the same relation, HAL usually serializes that value as an array of links; the test needs a fixture with at least two items. If the API only uses `_embedded.orders`, do not force the test to expect `_links.item`.

Tests should cover an empty collection, an item with a `collection` link, and verifying that the target route actually returns the collection resource. Do not lock tests to an absolute hostname if the environment may run behind a reverse proxy; check the path or follow the link to verify navigation.

## Common mistakes

| Issue | Consequence | Resolution |
| --- | --- | --- |
| Using `collection` for a link to a single item | Clients misinterpret the target resource type. | Only use when the target represents a collection. |
| Using `item` for a link to the next page | Clients confuse a page with a collection member. | Use `next` for the next page. |
| Confusing `collection` with `up` | Relationship semantics break when URL structure changes. | Use `collection` for the collection resource; `up` for the parent in a hierarchy. |
| Treating `@Relation(collectionRelation = "orders")` as IANA `collection` | Confuses the `_embedded` key with a link relation in `_links`. | Distinguish the `orders` embedded relation from the IANA `collection` token. |
| Assuming `CollectionModel` automatically adds `_links.item` | Expecting item links when the model only contains embedded resources. | Add `IanaLinkRelations.ITEM` explicitly if required by the contract. |
| Advertising item links for very large collections | Responses contain too many links and inflate payload size. | Use pagination and embedded item/self links, or advertise only necessary links. |

## Design principles

- Use `collection` when the target is a resource representing a collection.
- Use `item` when the target is a member of the current collection.
- Distinguish these two relations from `self`, `up`, `next`, and `prev`.
- In Spring HATEOAS, prefer `IanaLinkRelations.COLLECTION` and `IanaLinkRelations.ITEM`.
- Use `CollectionModel` for collection representations and `@Relation` for stable `_embedded` names.
- Do not confuse IANA `item` links in `_links` with embedded relations in `_embedded`.
- Only advertise explicit `item` links when clients need them; consider payload size for large collections.
- Test relations, hrefs, and link traversal to the collection and its members.

The `collection` relation lets an item advertise the collection resource it belongs to; the `item` relation lets a collection point to its members. When using proper IANA semantics and `IanaLinkRelations` constants in Spring HATEOAS, clients can discover the relationship between collections and items through hypermedia instead of depending on route names or internal URL structures.
