# Following Links to Collections

A hypermedia-driven REST client does not need to build URLs manually to access a collection. The client starts from a known URI, reads link relations in the representation, and follows the link with the appropriate meaning. When the API root publishes a relation to the orders collection, the client can locate the collection via that relation, read the embedded items, and continue navigating via self links or pagination links.

Spring HATEOAS supports both the server and client sides for this workflow. The server uses **RepresentationModel**, **CollectionModel**, and **EntityModel** to publish links alongside data; the client can use **Traverson** to follow relations in HAL responses. This approach reduces coupling to URL structures and lets the server change routes without forcing every client to change its code.

## Discovering Collections Through the API Root

An API usually provides an entry point, such as /api. The root representation does not need to contain all the data; it only needs to publish links leading to primary capabilities or resources:

~~~json
{
  "_links": {
    "orders": {
      "href": "https://shop.example/api/orders"
    },
    "customers": {
      "href": "https://shop.example/api/customers"
    }
  }
}
~~~

In this example, **orders** is the relation defined by the API for the link to the orders collection. The client only needs to know this relation and the entry point URI. If the server moves the collection path to /commerce/order-list, the client can keep working as long as the root continues publishing the **orders** relation with the new target.

The **orders** relation in the API root is not a URL and is not necessarily a standard IANA relation. It is an API extension relation meaning “go to the orders collection”. If an item needs to link back to the collection containing it, the IANA **collection** relation has its own semantics and can be used in the item's representation.

## Publishing Collection Links in Spring HATEOAS

You can create a root representation using a type extending **RepresentationModel**:

~~~java
import org.springframework.hateoas.RepresentationModel;

class ApiRoot extends RepresentationModel<ApiRoot> {
}
~~~

The root controller adds the link to the collection:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api")
class ApiRootController {

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    ApiRoot root() {
        ApiRoot model = new ApiRoot();
        model.add(linkTo(methodOn(OrderController.class).all())
                .withRel("orders"));
        return model;
    }
}
~~~

**linkTo(methodOn(...))** builds the URI based on the controller's mapping. **withRel("orders")** attaches the relation so clients can identify the collection. **methodOn(...)** only records the call to construct the link; it does not invoke the collection endpoint when creating the representation.

For public APIs, extension relations should have documented semantics and remain stable. You can use absolute relation URIs when global identification is required, then configure CURIEs for compact representation in HAL.

## CollectionModel and Embedded Items

**CollectionModel<T>** represents a collection resource. Each element can be an **EntityModel<T>** to carry data along with its own links. Example DTO and relation annotation:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderDto(
        UUID id,
        String status,
        BigDecimal total) {
}
~~~

**@Relation** sets the item and collection relation names when serializing embedded resources. With this configuration, HAL can use the **_embedded.orders** key. This name is an embedded relation, distinct from the **orders** link relation in **_links** of the API root even though the two names can be the same.

The controller returns a collection with a self link and a self link for each item:

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    CollectionModel<EntityModel<OrderDto>> all() {
        List<EntityModel<OrderDto>> items = service.findAll().stream()
                .map(order -> {
                    OrderDto dto = toDto(order);
                    return EntityModel.of(dto,
                            linkTo(methodOn(OrderController.class)
                                    .one(order.getId())).withSelfRel());
                })
                .toList();

        return CollectionModel.of(items,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderDto> one(@PathVariable UUID id) {
        Order order = service.findById(id);
        OrderDto dto = toDto(order);

        return EntityModel.of(dto,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).all())
                        .withRel(IanaLinkRelations.COLLECTION));
    }

    private OrderDto toDto(Order order) {
        return new OrderDto(order.getId(), order.getStatus().name(),
                order.getTotal());
    }
}
~~~

The **Order**, **OrderService** types and query methods belong to the application. The example focuses on how representations are constructed: the collection has a self link; each embedded item has a self link; the individual item additionally has the IANA **collection** relation pointing back to the related collection.

When collections are large, pagination should be used instead of loading all items at once. In that case, you can return a **PagedModel** with metadata and **first**, **prev**, **next**, and **last** links. The client still starts from the collection relation and follows the published pagination links.

## How Does HAL Represent a Collection?

A collection response can have the following shape:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "status": "PAID",
        "total": 125000,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/o-42"
          }
        }
      },
      {
        "id": "o-43",
        "status": "PENDING",
        "total": 85000,
        "_links": {
          "self": {
            "href": "https://shop.example/api/orders/o-43"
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
~~~

The two sections have distinct roles:

- **_embedded.orders** contains representations of the items belonging to the collection.
- **_links.self** points to the current collection.
- The **orders** embedded relation names the group of items.
- Each item has **_links.self** so the client can access its individual representation.

Do not confuse **_embedded.orders** with **_links.orders**. A link in **_links** is a URI for navigation; an element in **_embedded** is a representation already embedded directly inside the response.

## Following Links to Collections with Traverson

**Traverson** is Spring HATEOAS's synchronous client, allowing traversal across a chain of link relations starting from a root URI. The client declares the entry point URI and the hypermedia media type it understands:

~~~java
import java.net.URI;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

Traverson traverson = new Traverson(
        URI.create("https://shop.example/api"),
        MediaTypes.HAL_JSON);

ParameterizedTypeReference<CollectionModel<EntityModel<OrderDto>>> orderType =
        new ParameterizedTypeReference<>() { };

CollectionModel<EntityModel<OrderDto>> orders = traverson
        .follow("orders")
        .toObject(orderType);
~~~

The flow works as follows:

1. **Traverson** sends a GET request to the known root URI.
2. The client requests a HAL representation using the corresponding media type.
3. **follow("orders")** finds the link with the **orders** relation in the root representation.
4. **Traverson** sends a request to the **href** of that link.
5. **toObject(...)** converts the collection response into **CollectionModel<EntityModel<OrderDto>>**.

The client does not need to know which controller produced /api/orders or what the exact route looks like. If the server changes the target of the relation, the client still follows the new link from the root response.

**ParameterizedTypeReference** preserves generic type information when deserializing a collection containing **EntityModel<OrderDto>**. If you only use **CollectionModel.class**, the client may lose the specific item type and end up handling untyped maps awkwardly.

## Reading Items and Following Self Links

After fetching the collection, the client can iterate through the embedded items:

~~~java
import java.net.URI;

import org.springframework.hateoas.IanaLinkRelations;

for (EntityModel<OrderDto> item : orders) {
    OrderDto order = item.getContent();

    var selfLink = item.getRequiredLink(IanaLinkRelations.SELF);
    URI orderUri = selfLink.toUri();

    System.out.println(order.id() + " -> " + orderUri);
}
~~~

**getContent()** retrieves the item's data; **getRequiredLink(IanaLinkRelations.SELF)** retrieves its self link. If the relation is required by contract, **getRequiredLink** detects non-conforming responses as soon as the client processes them. If a link might be absent, use **getLink(...)** or check **hasLink(...)** before using it.

The client can send a GET request to the URI obtained from the self link using the application's HTTP client when it needs to load the detailed representation. Do not build URIs from IDs by convention such as /api/orders/{id} when the server already provides the link.

If the client needs to navigate back from an item to the collection, the item response can publish the IANA **collection** relation. If it needs to navigate from the collection to items as standalone links, the API can publish **item** link relations; however, for a HAL collection that already has **_embedded** and a self link on each item, it is not necessary to duplicate all URIs inside **_links.item**.

## Following Pagination Links

For large collections, the server can return **PagedModel<EntityModel<OrderDto>>**. The HAL response includes additional page metadata and navigation links:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "o-42",
        "_links": {
          "self": { "href": "https://shop.example/api/orders/o-42" }
        }
      }
    ]
  },
  "_links": {
    "self": { "href": "https://shop.example/api/orders?page=0&size=20" },
    "next": { "href": "https://shop.example/api/orders?page=1&size=20" },
    "last": { "href": "https://shop.example/api/orders?page=4&size=20" }
  },
  "page": {
    "size": 20,
    "totalElements": 95,
    "totalPages": 5,
    "number": 0
  }
}
~~~

The client can request a page model from the same relation:

~~~java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.PagedModel;

ParameterizedTypeReference<PagedModel<EntityModel<OrderDto>>> pageType =
        new ParameterizedTypeReference<>() { };

PagedModel<EntityModel<OrderDto>> firstPage = traverson
        .follow("orders")
        .toObject(pageType);

if (firstPage.hasLink(IanaLinkRelations.NEXT)) {
    PagedModel<EntityModel<OrderDto>> secondPage = traverson
            .follow("orders", "next")
            .toObject(pageType);
}
~~~

**follow("orders", "next")** means starting at the root, following the **orders** relation, and then following the **next** relation on the newly received collection representation. The client does not increment **page** manually or append query strings. If there is no **next**, the client is already on the last page or the collection has only one page.

**PagedModel** provides metadata for the UI, while links serve as navigation instructions. Prefer following **next**/**prev** rather than computing URLs from **page.number + 1**, because the server may change how pagination works or add tokens to the URI.

## Link Relations vs. Embedded Resource Relations

When following links to collections, distinguish three concepts:

| Component | Location | Purpose |
| --- | --- | --- |
| Relation **orders** | **_links** of the API root | Indicates the orders collection the client can open. |
| Relation **self** | **_links** of the collection or item | Points to the resource currently being represented. |
| Embedded relation **orders** | **_embedded** of the collection | Names the group of embedded items. |

A relation name at the root can be an extension relation like **orders**. The IANA **collection** relation is typically used from a resource to a related collection; the **item** relation goes from a collection to a member. Do not use **next** in place of **item**: **next** points to the next page, whereas **item** points to a member.

In Spring HATEOAS, **@Relation(itemRelation = "order", collectionRelation = "orders")** or an appropriate **LinkRelationProvider** helps keep embedded relation names stable. **IanaLinkRelations.SELF**, **COLLECTION**, **ITEM**, and **NEXT** represent standard IANA relations in **_links**.

## When a Collection Has No Items

An empty collection is still a valid resource. The response may contain only a self link:

~~~json
{
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders"
    }
  }
}
~~~

Depending on the serializer and configuration, **_embedded.orders** may be absent or an empty array. The client should not access the first element without checking whether the collection has items. Treat **CollectionModel** as a potentially empty set and handle **getContent()** safely.

If the client needs to know why the collection is empty or whether new items can be created, the server can publish appropriate metadata or affordances. Do not infer that an empty collection means the client has permission to create a resource.

## Content Negotiation and HTTP Requests

The client must request the right hypermedia media type:

~~~http
GET /api HTTP/1.1
Host: shop.example
Accept: application/hal+json
~~~

A successful response must advertise a compatible media type:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "_links": {
    "orders": {
      "href": "https://shop.example/api/orders"
    }
  }
}
~~~

If the client requests **application/json** while the server only supports HAL, content negotiation may fail with **406 Not Acceptable**. The client also needs to handle **401**, **403**, **404**, or network errors when following links. A link is a navigation guide at the time the response is created; it does not guarantee the resource still exists or the caller still has permission on the next request.

## Testing Collection Traversal with MockMvc

Server tests should verify that the API root publishes the collection relation and the collection returns embedded items with self links:

~~~java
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
class OrderCollectionTraversalTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void rootPublishesOrdersRelation() throws Exception {
        mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.orders.href").exists());
    }

    @Test
    void collectionEmbedsOrdersWithSelfLinks() throws Exception {
        mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists())
                .andExpect(jsonPath("$._embedded.orders").isArray())
                .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists());
    }
}
~~~

Fixtures need at least one order for the embedded item test. If the collection relation in your application is not **orders**, update the JSONPath to match the actual relation. Add empty-collection tests and pagination tests to confirm **next** appears only when another page exists.

Client traversal tests should confirm that the client starts from the root URI, follows the **orders** relation, and deserializes **CollectionModel**. With **Traverson**, you can replace the root URI in tests with a running test server or configure a mock **RestOperations** to verify the request chain without locking the client to a fixed collection URL.

## Common Mistakes

| Issue | Consequence | Solution |
| --- | --- | --- |
| Client builds /api/orders manually | Client depends on internal routes and breaks easily when URLs change. | Start from the root and follow the **orders** relation. |
| Confusing **_embedded.orders** with **_links.orders** | Client looks for links inside embedded data or vice versa. | Distinguish navigation links from embedded resources. |
| Not sending **Accept: application/hal+json** | Server may return another representation or reject the request. | Use the agreed hypermedia media type. |
| Using **CollectionModel.class** for generic deserialization | Loses item types and requires type-unsafe map handling. | Use **ParameterizedTypeReference**. |
| Assuming the collection always has items | Client fails on an empty response. | Check content before iterating or accessing elements. |
| Computing the next page URL manually | Loses filters, sorting, or navigation tokens. | Follow the **next** relation published by the server. |
| Treating a link as a guarantee of access permission | The next request can still be rejected. | Handle status codes and authorization on every request. |

## Design Principles

- Provide a stable API root URI for clients to begin traversal.
- Publish relations to collections in **_links**.
- Use **CollectionModel** for collections and **EntityModel** for items with links.
- Keep embedded relation names stable via **@Relation** or **LinkRelationProvider**.
- Use **Traverson** to follow relations instead of hardcoding collection URLs.
- Use item self links to access detailed representations.
- Follow **next**/**prev** for pagination; do not manually assemble query strings.
- Request and return the proper hypermedia media type.
- Handle empty collections, HTTP errors, access permissions, and links that can change.
- Test the API root, collection representations, and client traversal behavior.

Following links to collections is a foundational step in client traversal: the client knows the entry point, reads relations, follows **href**, and processes the collection representation. Spring HATEOAS provides **CollectionModel** and links on the server side, while **Traverson** helps clients execute relation-based navigation chains. When clients rely on published links and semantics rather than assembling URLs manually, the API can evolve routes and pagination with minimal impact on consumers.
