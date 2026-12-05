# Following Links to Items

An order management API can return a collection containing many orders. Each element in the collection is a separate representation and can have a canonical URI for the client to read its details. The client needs to know the URI of the selected item without manually constructing `/api/orders/{id}` from an ID in JSON. With hypermedia, the collection returns a `self` link for each item; the client selects the appropriate item and follows that link.

In HAL, collections typically represent items under `_embedded`. Each item can carry `_links.self` pointing to its own representation. It is important to distinguish the collection-level `self` link from each item's `self` link: one points to the entire collection, while the other points to a specific item. Spring HATEOAS supports building these links on the server and provides `Traverson` for the client to follow relations in responses.

## From Collection to Item

Suppose the client starts at the API root, follows the `orders` relation to the collection, then selects an order and follows the item's `self` link:

```text
API root
  |
  | rel="orders"
  v
Orders collection
  |
  | _embedded.orders[0]._links.self
  v
Order item
```

Each step uses a link published by the server. The client does not need to know the item route or the rule for constructing URIs from IDs.

This flow typically involves three HTTP GET operations:

1. GET the API root to discover the `orders` link.
2. GET the collection to receive the embedded items and each item's link.
3. GET the `href` of the selected item to retrieve its detailed representation.

If the client already has the collection response, the first step can be skipped. If the collection embeds all required data and the client does not need the canonical representation, the client can use the embedded item directly without making an additional GET request.

## Distinguishing Collection and Item Self Links

A HAL collection can look like this:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ord-1042",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/ord-1042"
          }
        }
      },
      {
        "id": "ord-1043",
        "status": "PAID",
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/ord-1043"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
```

The two link levels have different meanings:

| Location | Target | Purpose |
| --- | --- | --- |
| `$._links.self` | Collection `/api/orders` | Identifies the current collection and the executed query. |
| `$._embedded.orders[0]._links.self` | Item `ord-1042` | Navigates to the individual representation of the first order. |
| `$._embedded.orders[1]._links.self` | Item `ord-1043` | Navigates to the individual representation of the second order. |

The `self` relation is always interpreted relative to the context containing the link. `self` at the collection level points to the collection; `self` inside an embedded item points to that item. Do not take `$._links.self` of the collection and treat it as the URI of an element.

## Why Do Items Need a Self Link?

An embedded item may contain a subset of fields sufficient for rendering a list, without necessarily containing every piece of data needed for a detail screen or subsequent operations. The self link provides the canonical URI for the client to fetch the full representation.

An item's self link also decouples the client from server routing. The server can move an item from `/api/orders/ord-1042` to `/commerce/purchases/ord-1042`; the client simply follows the new `href` from the collection response.

If the server only returns an ID without an item link, the client has to infer the route itself. In that case, the API forces the client to depend on URI structure and fails to provide enough hypermedia information to navigate to the item.

## Creating Item Representations with Spring HATEOAS

On the server, use `EntityModel<T>` to wrap an item's data together with links. `RepresentationModelAssembler` helps apply the same rule to every item in a collection.

Example DTO for an order:

```java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(UUID id, String status) {

    static OrderView from(Order order) {
        return new OrderView(order.getId(), order.getStatus().name());
    }
}
```

`collectionRelation = "orders"` defines the relation name inside `_embedded` when serializing a collection. Explicitly declaring the relation keeps the API independent of default pluralization rules for Java types.

The assembler adds a self link to each item:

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
        return EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.getId()))
                .withSelfRel()
        );
    }
}
```

`methodOn(...)` records the method mapping and path variable arguments to construct the URI. It does not invoke the controller or service. Each item is converted into an `EntityModel<OrderView>` with a `self` link pointing to the single-item read endpoint.

The controller exposes the collection and item endpoints:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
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

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        return assembler.toCollectionModel(orderService.findAll())
            .add(linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable("id") UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

`toCollectionModel(...)` applies the assembler to each element. The `self` link is added to the collection model after the items already have their own self links. The `one(...)` endpoint returns the same item representation type that each element's link points to.

## HAL Response After Serialization

With `Accept: application/hal+json`, Spring HATEOAS serializes the collection model into HAL. The result can look like this:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ord-1042",
        "status": "PENDING",
        "_links": {
          "self": {
            "href": "http://localhost:8080/api/orders/ord-1042"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders"
    }
  }
}
```

The key point is that each embedded item has its own link. `CollectionModel` only wraps the collection and collection-level links; the elements are `EntityModel` instances and therefore carry their own links.

If the collection only contains POJOs such as `CollectionModel<OrderView>` instead of `CollectionModel<EntityModel<OrderView>>`, items may not have self links. If the client needs to navigate from the collection to an item, ensure every item is enriched with a link or the representation provides an equivalent documented item relation.

## Reading Item Links with Traverson

Spring HATEOAS provides `Traverson` for clients to discover and follow links by relation. `Traverson` takes a starting URI and the media types the client wants to use. For HAL, choose `MediaTypes.HAL_JSON`.

Example of navigating from the API root to the first item in an embedded collection:

```java
import java.net.URI;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

URI apiRoot = URI.create("https://api.example.com/api/");

Traverson traverson = new Traverson(apiRoot, MediaTypes.HAL_JSON);

ParameterizedTypeReference<EntityModel<OrderView>> itemType =
    new ParameterizedTypeReference<>() {};

EntityModel<OrderView> firstOrder = traverson
    .follow("orders")
    .follow("$._embedded.orders[0]._links.self.href")
    .toObject(itemType);
```

Steps executed:

1. `Traverson` sends a GET request to the root URI requesting HAL JSON.
2. `.follow("orders")` finds the link with the `orders` relation in the root response and GETs the collection.
3. `.follow("$._embedded.orders[0]._links.self.href")` uses JSONPath to extract the `self` `href` of the first embedded item and GETs that item.
4. `.toObject(itemType)` converts the final representation into `EntityModel<OrderView>`.

`follow(...)` can accept a relation name or a JSONPath expression starting with `$`. Each hop needs to read the previous representation to find the link for the next hop; therefore, the chain above executes one request per navigation step.

The example uses index `[0]` only to illustrate retrieving the first item. Real applications should select items based on data or business criteria, rather than assuming the first element is always the one the user wants.

## Fetching the Link First, Loading the Item Later

Sometimes the client only needs to know the item's URI to render a link, or wants to decide when to load the details. `Traverson.TraversalBuilder.asLink()` returns the link found at the last relation without fetching the representation of the final target.

```java
import org.springframework.hateoas.Link;

Link firstOrderLink = traverson
    .follow("orders")
    .follow("$._embedded.orders[0]._links.self.href")
    .asLink();

String itemUri = firstOrderLink.getHref();
```

If you need the item's representation, use `.toObject(...)` as in the previous example. If you only need the link, `.asLink()` avoids the final GET. `asTemplatedLink()` can be used when you need to retrieve an unexpanded URI template.

## Selecting Items by Data, Not Position

An index in JSONPath is suitable for simple examples, but it is not a durable way to select items. Collection ordering can change due to sorting, filtering, or new data.

In a real application:

1. Follow the collection link to fetch `CollectionModel`.
2. Select the embedded item based on a business attribute the client is displaying or from search results.
3. Read the `self` link from the selected `EntityModel`.
4. Send a GET request to that `href` using an HTTP client configured to read HAL.

Example of reading a collection with `Traverson`:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

ParameterizedTypeReference<CollectionModel<EntityModel<OrderView>>> collectionType =
    new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<OrderView>> orders = traverson
    .follow("orders")
    .toObject(collectionType);

EntityModel<OrderView> selected = orders.getContent().stream()
    .filter(item -> item.getContent().id().equals(selectedOrderId))
    .findFirst()
    .orElseThrow(() -> new IllegalArgumentException("Order not found"));

Link itemLink = selected.getRequiredLink(IanaLinkRelations.SELF);
```

This snippet illustrates selecting an item embedded in the collection and retrieving its self link. `selectedOrderId` is the ID the client wants to select. When you need to load the detailed representation, send a GET request to `itemLink.getHref()` using `RestTemplate` or an appropriately hypermedia-configured HTTP client.

Do not reconstruct the URI using `selected.getContent().id()`; the ID is only for identifying the item, whereas `href` is the navigation address provided by the server.

## Using LinkDiscoverer When You Already Have the Response Body

If the client has already received raw HAL JSON from another HTTP client, you can use `LinkDiscoverer` to locate links by relation instead of parsing the JSON structure manually:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.client.HalLinkDiscoverer;
import org.springframework.hateoas.client.LinkDiscoverer;

LinkDiscoverer discoverer = new HalLinkDiscoverer();

Link collectionLink = discoverer.findLinkWithRel("orders", rootJson);
```

`LinkDiscoverer` searches for links by relation in a representation. To locate the self link of an item, the client needs to extract the representation of the selected item or deserialize the collection into `CollectionModel<EntityModel<OrderView>>`, then read the link from the corresponding model.

`Traverson` registers `HalLinkDiscoverer` by default. If the API uses another hypermedia media type, the client needs a link discoverer and message converter compatible with that format.

## Item URIs Can Be Relative URIs

An `href` does not always have to be an absolute URI. The server can return a relative link, for example:

```json
{
  "_links": {
    "self": {
      "href": "/api/orders/ord-1042"
    }
  }
}
```

The client should resolve relative references against the URI of the representation containing the link according to URI resolution rules, rather than concatenating strings with a base URL manually. `Traverson` and link-aware clients handle navigation from discovered URIs. If writing a client manually, use URI resolution such as `baseUri.resolve(relativeHref)` and ensure `baseUri` is the actual URI of the response containing the link.

Do not assume an item always resides under the collection's path. A link may point to another host, another route, or a resource served by a different service. The client must apply appropriate trust and authentication policies before sending sensitive information to that target.

## Following Links to Items in Paginated Collections

A paginated collection only embeds items for the current page. If the item the user needs is not on the current page, the client must use `next`, `prev`, `first`, `last`, or search links published by the server.

Do not manually increment `page` or append `?page=2` when the response already provides navigation links. The client follows `next.href`, receives the new page, and continues searching for the item. If you need to locate an item by code or attribute, use a search template or filter link to reduce the number of pages to traverse.

Pagination and item traversal are two distinct navigation levels:

- Page links navigate between slices of the collection.
- Item self links navigate from the collection to an individual item's representation.

Do not treat `next` as a link to the next item in the collection. `next` points to the next page, whereas the self link inside an embedded item points to a specific item.

## Passing Headers and Authentication When Following Links

If the API requires a bearer token, `Traverson.TraversalBuilder.withHeaders(...)` can supply headers for the requests in the traversal:

```java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = new HttpHeaders();
headers.setBearerAuth(accessToken);

EntityModel<OrderView> firstOrder = traverson
    .follow("orders")
    .follow("$._embedded.orders[0]._links.self.href")
    .withHeaders(headers)
    .toObject(itemType);
```

Headers are applied to the requests in the traversal. If a link transitions to a different host or origin, do not blindly forward bearer tokens or cookies. The client should check the target origin and apply an appropriate credential policy.

A link does not grant access permission. The server must still authenticate and authorize requests at the item endpoint, even when the self link was published in the collection. An item may disappear or become inaccessible after the collection is returned.

## Error Handling When Following Item Links

Between the moment the client reads the collection and the moment it follows the self link, the data state can change. Common scenarios:

| HTTP status | Possible scenario | Client-side handling |
| --- | --- | --- |
| `401 Unauthorized` | Token missing, expired, or invalid. | Refresh or re-authenticate using the application's security mechanism. |
| `403 Forbidden` | User no longer has permission to read the item. | Display an appropriate state; do not try to construct alternative URIs to bypass permissions. |
| `404 Not Found` | Item was deleted or the link is stale. | Refresh the collection or inform the user that the item no longer exists. |
| `410 Gone` | Resource was intentionally removed. | Stop following the old link and update client-side state. |
| `406 Not Acceptable` | Client requested a media type unsupported by the endpoint. | Send an `Accept` header compatible with the API. |
| `429 Too Many Requests` | Client is following links too quickly or exceeded rate limits. | Honor `Retry-After` if provided by the server and apply backoff. |

GET is safe and idempotent according to HTTP semantics, but the client still needs to cap retries and avoid traversal loops. Do not retry indefinitely when a link fails or a response is invalid.

## Testing Item Links on the Server

Test the collection response to verify that each embedded item has a self link pointing to the proper item endpoint:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
        .value(endsWith("/api/orders/ord-1042")));
```

This test clearly distinguishes the collection self link from the item self link. A separate test is needed for the item endpoint to confirm that URI returns the right representation:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href").exists());
```

## Testing Traversal from the Client

An integration test can start the application on a random port, create `Traverson` with the root URI, and follow links to the item:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;

import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

ParameterizedTypeReference<EntityModel<OrderView>> itemType =
    new ParameterizedTypeReference<>() {};

Traverson traverson = new Traverson(
    URI.create("http://localhost:" + port + "/api/"),
    MediaTypes.HAL_JSON);

EntityModel<OrderView> item = traverson
    .follow("orders")
    .follow("$._embedded.orders[0]._links.self.href")
    .toObject(itemType);

assertThat(item.getContent().id()).isEqualTo(expectedOrderId);
assertThat(item.hasLink(IanaLinkRelations.SELF)).isTrue();
```

This test verifies that the client truly discovers the collection relation and item self link, rather than testing a manually assembled URI. Test data must ensure the first item has a known ID; if collection ordering is unstable, enforce a deterministic sort or use a filter to select the item.

## Common Mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Returning only IDs in embedded items | Client has to build item URIs manually. | Add a self link to each item representation. |
| Using the collection-level self link to load an item | Client receives the collection instead of a single item. | Read `self` inside the selected embedded item. |
| Using `CollectionModel<OrderView>` when item links are needed | Embedded items may not carry their own links. | Use `CollectionModel<EntityModel<OrderView>>` or an item representation with links. |
| Selecting items by fixed index in a real app | Changing order can cause the client to open the wrong item. | Select by data, filter, or search, then follow its self link. |
| Manually concatenating `/orders/{id}` | Client becomes coupled to routes and ID structure. | Use the `href` published by the server. |
| Confusing `next` with the next item | Client switches to another page instead of the desired item. | Use page relations for the collection and item self links for items. |
| Assuming embedded items are always full representations | Client may miss fields or affordances. | Follow the self link when the canonical/detailed representation is needed. |
| Sending credentials to any host found in a link | Can leak tokens or cookies. | Validate target origin and credential policy before following. |
| Thinking a link guarantees the item still exists or is readable | Requests can return 403/404/410. | Handle errors and authorization like any HTTP request. |

## Summary

- The collection self link points to the collection; the self link inside an embedded item points to that item.
- HAL places embedded items under `_embedded`; each item needs its own link if clients are expected to navigate to it.
- Use `EntityModel<T>` for items and `CollectionModel<EntityModel<T>>` for collections with item links.
- `RepresentationModelAssembler` helps generate consistent self links for every item.
- `Traverson.follow(...)` follows relations or JSONPath; `.toObject(...)` fetches the final representation.
- `.asLink()` retrieves the final link when the client only needs the URI without loading the item yet.
- Select items by data or search/filter; indices are only suitable for illustrative examples.
- Follow page links to navigate paginated collections and item self links to read items.
- Use `href` instead of constructing routes from IDs; handle relative URIs and credentials carefully.
- Test both server-side HAL responses and actual client-side traversal.

## References

- [Spring HATEOAS Reference Documentation – Client-side Support / Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Spring HATEOAS Reference Documentation – Representation Models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS API – Traverson](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS API – Traverson.TraversalBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.TraversalBuilder.html)
- [Spring HATEOAS API – LinkDiscoverer](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/LinkDiscoverer.html)
- [HAL Specification](https://stateless.group/hal_specification.html)
- [RFC 3986 – URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986)
