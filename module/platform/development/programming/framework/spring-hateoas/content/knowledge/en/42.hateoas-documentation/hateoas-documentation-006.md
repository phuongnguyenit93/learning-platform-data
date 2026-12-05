# Navigation Example

An order management client needs to start from the API, find the order collection, select a specific order, read its details, and then perform a cancellation if the order is still pending. If the client hard-codes paths such as `/api/orders`, `/api/orders/{id}`, and `/api/orders/{id}/cancellation`, it becomes coupled to the server's route structure. When the API changes its paths, the client must be updated accordingly.

Spring HATEOAS allows the server to return representations accompanied by links describing discoverable resources and operations. The client starts at a known URI, then follows the relations and `href` values provided by the response. This lesson builds a complete navigation flow for the Orders API: **API root → collection → item → action**.

## Overall navigation flow

Suppose the client is only configured with the root URI `https://api.example.com/api`. From that URI, the client discovers the resources:

```text
Client
  |
  | GET /api
  v
API root
  |
  | rel="acme:orders"
  v
Orders collection
  |
  | _embedded.orders[n]._links.self
  v
Order item
  |
  | rel="acme:cancel" (if order is still PENDING)
  v
Cancellation action
  |
  | POST per relation contract
  v
Updated order representation
```

Each step obtains the target URI from the current response. The client does not need to derive paths from IDs or manually build query strings. `relation` states the link's meaning; `href` states where to navigate.

## Defining the Orders API relations

The API uses two extension relations:

| Relation URI | CURIE in HAL | Meaning |
| --- | --- | --- |
| `https://api.example.com/rels/orders` | `acme:orders` | Collection of orders accessible to the current client. |
| `https://api.example.com/rels/cancel` | `acme:cancel` | Target to execute an order cancellation request if state and permissions allow. |

`self` is the standard relation used to point to the current resource itself. API-specific relations use URIs controlled by the organization. Do not use arbitrary short strings as extension relations if the API needs to advertise relations in HAL; CURIEs help shorten URIs in JSON.

Centralized relation declaration:

```java
import org.springframework.hateoas.LinkRelation;

final class OrderRelations {

    static final LinkRelation ORDERS = LinkRelation.of(
        "https://api.example.com/rels/orders");

    static final LinkRelation CANCEL = LinkRelation.of(
        "https://api.example.com/rels/cancel");

    private OrderRelations() {
    }
}
```

Defining a CURIE provider for HAL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.UriTemplate;
import org.springframework.hateoas.mediatype.hal.CurieProvider;
import org.springframework.hateoas.mediatype.hal.DefaultCurieProvider;

@Configuration
class HypermediaConfiguration {

    @Bean
    CurieProvider curieProvider() {
        return new DefaultCurieProvider(
            "acme",
            new UriTemplate("https://api.example.com/rels/{rel}"));
    }
}
```

When serialized to HAL, the relation URI `https://api.example.com/rels/orders` can appear under the name `acme:orders`. A CURIE is a shorthand in the representation; the full identifier remains the declared relation URI.

## Step 1: Creating the API root

The API root is the starting point known to the client in advance. The root does not need to contain all order data; it only advertises primary resources and a self-referential link.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
class ApiRootController {

    @GetMapping(path = "/api", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<ApiInfo> root() {
        return EntityModel.of(
            new ApiInfo("Orders API", "Order management"),
            linkTo(methodOn(ApiRootController.class).root()).withSelfRel(),
            linkTo(methodOn(OrderController.class).all())
                .withRel(OrderRelations.ORDERS)
        );
    }
}

record ApiInfo(String name, String description) {
}
```

`linkTo(methodOn(...))` obtains the URI from the controller mapping. When the collection mapping changes, the link is generated from the new mapping without requiring the client to know the new route. `methodOn(...)` creates a proxy to record the method and arguments without invoking the controller or service body.

An illustrative HAL root response:

```json
{
  "name": "Orders API",
  "description": "Order management",
  "_links": {
    "self": {
      "href": "https://api.example.com/api"
    },
    "curies": [
      {
        "name": "acme",
        "href": "https://api.example.com/rels/{rel}",
        "templated": true
      }
    ],
    "acme:orders": {
      "href": "https://api.example.com/api/orders"
    }
  }
}
```

The client only needs to know the `/api` URI and the `application/hal+json` media type. It looks up the `acme:orders` relation to reach the collection.

## Step 2: Creating the collection representation

Each item in a collection needs a self link if clients can navigate to the item's standalone representation. Use `EntityModel<T>` to wrap an item's data and links; use `CollectionModel<T>` to represent the collection.

Order DTO:

```java
import java.math.BigDecimal;
import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderView(String id, String status, BigDecimal total) {

    static OrderView from(Order order) {
        return new OrderView(
            order.getId().toString(),
            order.getStatus().name(),
            order.getTotal());
    }
}
```

`collectionRelation = "orders"` defines the relation name of the embedded array in HAL. The DTO only exposes the fields clients need; do not serialize the entire domain entity directly.

Assembler creating self links and conditional action links based on state:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(Order order) {
        EntityModel<OrderView> model = EntityModel.of(
            OrderView.from(order),
            linkTo(methodOn(OrderController.class).one(order.getId().toString()))
                .withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.getId().toString()))
                .withRel(OrderRelations.CANCEL));
        }

        return model;
    }
}
```

In the example, `canBeCancelled()` returns true when the order is in a cancellable state, such as `PENDING`. Real applications must also combine the current principal's authorization when deciding whether to advertise the action link. The cancel endpoint must still check permissions and state when receiving a request; hiding a link does not replace authorization.

Controller exposing collection and item endpoints:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping(path = "/api/orders", produces = MediaTypes.HAL_JSON_VALUE)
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
    EntityModel<OrderView> one(@PathVariable("id") String id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PostMapping("/{id}/cancellation")
    EntityModel<OrderView> cancel(@PathVariable("id") String id) {
        return assembler.toModel(orderService.cancel(id));
    }
}
```

`OrderService` is the application's business component. `findAll()` returns orders visible within the current user's scope; `getRequired(...)` finds an order or returns an appropriate error; `cancel(...)` executes cancellation rules and returns the updated state.

The HAL collection response can look like:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "ord-1042",
        "status": "PENDING",
        "total": 1250000,
        "_links": {
          "self": {
            "href": "https://api.example.com/api/orders/ord-1042"
          },
          "acme:cancel": {
            "href": "https://api.example.com/api/orders/ord-1042/cancellation"
          }
        }
      },
      {
        "id": "ord-1043",
        "status": "PAID",
        "total": 890000,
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

Order `ord-1042` has the `acme:cancel` link because it is pending. Order `ord-1043` is already paid so it does not advertise this link. The collection-level self link points to the collection; the self link inside each item points to the corresponding item.

## Step 3: Client follows the relation to the collection

Spring HATEOAS provides `Traverson` for clients wanting to discover and follow links in representations. `Traverson` takes a starting URI and the media type of the hypermedia response.

```java
import java.net.URI;

import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

URI apiRoot = URI.create("https://api.example.com/api");

Traverson traverson = new Traverson(apiRoot, MediaTypes.HAL_JSON);
```

To fetch the collection, the client follows the `acme:orders` relation:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;

ParameterizedTypeReference<CollectionModel<EntityModel<OrderView>>> collectionType =
    new ParameterizedTypeReference<>() {};

CollectionModel<EntityModel<OrderView>> orders = traverson
    .follow("acme:orders")
    .toObject(collectionType);
```

`Traverson` reads the root response, finds the `acme:orders` relation, sends a GET to `href`, and converts the collection response into a `CollectionModel`. The client does not need to know that the collection lives at `/api/orders`.

If you want to retrieve the first item in the embedded collection in a single traversal expression, you can use JSONPath:

```java
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;

ParameterizedTypeReference<EntityModel<OrderView>> orderType =
    new ParameterizedTypeReference<>() {};

EntityModel<OrderView> firstOrder = traverson
    .follow("acme:orders")
    .follow("$._embedded.orders[0]._links.self.href")
    .toObject(orderType);
```

The first `follow(...)` locates the collection relation; the second `follow(...)` grabs the self link of the first embedded item and GETs the target. Index `[0]` is only suitable for illustrations or tests with fixed data. Real applications should select items by business criteria or let users pick from a list.

## Step 4: Selecting an item and following the self link

If you need to select an item by ID or attribute, deserialize the collection and retrieve the self link from the selected item:

```java
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;

String selectedOrderId = "ord-1042";

EntityModel<OrderView> selected = orders.getContent().stream()
    .filter(item -> item.getContent().id().equals(selectedOrderId))
    .findFirst()
    .orElseThrow(() -> new IllegalArgumentException("Order not found"));

Link itemSelf = selected.getRequiredLink(IanaLinkRelations.SELF);
String itemHref = itemSelf.getHref();
```

The ID is only used to select the item within the collection. The navigation URI comes from the item's `self` link. Do not construct URLs by string concatenation such as `"/api/orders/" + selectedOrderId`.

If the embedded representation already contains all needed data, the client can display it immediately without GETting the item again. If the canonical representation or detailed data is needed, the client sends a GET to `itemHref` using an HTTP client configured with an appropriate HAL message converter.

## Step 5: Discovering the action link

After fetching the item representation, the client checks for the `acme:cancel` relation:

```java
import org.springframework.hateoas.Link;
import org.springframework.hateoas.LinkRelation;

Link cancelLink = selected.getLink(LinkRelation.of(
    "https://api.example.com/rels/cancel"))
    .orElse(null);

if (cancelLink != null) {
    String cancelHref = cancelLink.getHref();
    // Only execute if the client supports the semantics of this relation.
}
```

If the relation does not appear, the client should not assume the cancellation operation is available. A link may be absent due to order status, user permissions, or API policy.

### HAL links do not themselves describe the HTTP method and request body

A standard HAL link provides a relation and `href`; it does not itself fully describe that the target must be called with `POST`, what schema the body has, or which headers are required. The API must document the contract of `acme:cancel`. In this example, the contract specifies:

| Component | Value |
| --- | --- |
| Relation | `acme:cancel` |
| Method | `POST` |
| Target | `href` of the link in the item representation |
| Request body | No body required in this example |
| Authentication | Bearer token per API policy |
| Result | Order representation after cancellation or business error |

If clients need to discover methods and inputs in a machine-readable way, advertise appropriate affordances and use a media type such as HAL-FORMS. `Traverson` primarily supports GET traversal; it does not automatically infer and execute POST solely from a HAL link.

### Calling the action with an HTTP client

After finding the link, the client uses `href` with the method described by the relation contract or affordance:

```java
import java.net.URI;

import org.springframework.http.HttpHeaders;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.client.RestClient;

URI cancelUri = URI.create(cancelLink.getHref());

RestClient restClient = RestClient.builder().build();

restClient.post()
    .uri(cancelUri)
    .header(HttpHeaders.AUTHORIZATION, "Bearer " + accessToken)
    .accept(MediaTypes.HAL_JSON)
    .retrieve()
    .toBodilessEntity();
```

The example assumes the server returns `cancelLink.href` as an absolute URI and `RestClient` is already configured for the application environment. If the link is a relative URI, resolve it against the actual URI of the representation that contained the link. In a flow selecting an item from `_embedded`, the base URI is the collection response URI; if the client GETs the item separately and reads the action link from the item response, the base URI is that item's URI. For cross-origin targets, the client must verify the origin before sending credentials; do not forward bearer tokens to arbitrary hosts simply because a response contained a link.

In applications that need to read the HAL response after the operation, configure the HTTP client with an appropriate hypermedia converter and deserialize the response into `EntityModel<OrderView>`. If the API returns `204 No Content`, the client needs to GET the item again via its self link to obtain the updated state.

## Step 6: Following pagination links

If the collection is paginated, the response may advertise `first`, `prev`, `next`, and `last`. The client uses relations to change pages:

```java
CollectionModel<EntityModel<OrderView>> nextPage = traverson
    .follow("acme:orders")
    .follow("next")
    .toObject(collectionType);
```

Or once you already have the collection representation, extract the `next` link and follow that target. The client does not increment `page=1` manually or assemble query strings. The server is responsible for preserving filters, sorting, and page size in `href`.

On the last page, the `next` relation may be absent. The client should treat the absence of the link as a signal that there is no next page; do not construct the next URI yourself.

## Step 7: Handling the result and navigating further

After sending POST to the cancellation target, the server may return the updated order representation. Example:

```json
{
  "id": "ord-1042",
  "status": "CANCELLED",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/ord-1042"
    }
  }
}
```

The `acme:cancel` link no longer appears because the order is cancelled. The client should use the newly received representation to update the UI and the set of available actions. Do not retain the old action link as if it were still valid.

If the server returns `202 Accepted`, the client should follow a `monitor` or `status` link to track asynchronous work. Do not resend POST simply because the operation has not finished. If the target returns `403`, `404`, `409`, or another error, the client handles it according to the status and Problem Details; an old link does not guarantee the resource state remained unchanged since the link was generated.

## Handling relative URIs and public hosts

An `href` can be an absolute URI or a relative reference. The client must resolve relative links against the URI of the representation that contained the link, following URI rules. Do not manually concatenate with the API root because the target might live on a different route or service.

With Spring MVC running behind a reverse proxy, link builders need to see the public scheme, host, and prefix. Forwarded headers configuration must trust only trusted proxies. If links are created outside a request context, use a public base URI from configuration rather than an internal hostname.

Clients must also check the scheme and origin before sending credentials or automatically following targets. This prevents token leakage and mitigates SSRF for server-side clients.

## Testing the navigation flow

Testing individual endpoints separately catches wrong mappings; traversal integration tests prove clients can actually follow the links the server returns.

### Checking the API root

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links['acme:orders'].href").exists());
```

### Checking collection and item links

```java
mockMvc.perform(get("/api/orders").accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links['acme:cancel'].href")
        .exists());
```

The test above assumes the first item is in a cancellable state. For a `PAID` item, write a separate test to verify that the `acme:cancel` link does not appear.

### Testing traversal against a running server

`Traverson` makes real HTTP calls, so an integration test must start the application—for example, with `@SpringBootTest(webEnvironment = RANDOM_PORT)`—and follow relations from the root:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;

import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.client.Traverson;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderNavigationIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void followsRootToOrderItem() {
        URI root = URI.create("http://localhost:" + port + "/api");
        Traverson traverson = new Traverson(root, MediaTypes.HAL_JSON);

        ParameterizedTypeReference<EntityModel<OrderView>> orderType =
            new ParameterizedTypeReference<>() {};

        EntityModel<OrderView> order = traverson
            .follow("acme:orders")
            .follow("$._embedded.orders[0]._links.self.href")
            .toObject(orderType);

        assertThat(order.getContent()).isNotNull();
        assertThat(order.hasLink("self")).isTrue();
    }
}
```

The test assumes the fixture has at least one order and the `acme` CURIE is configured. Add the static import `org.junit.jupiter.api.Test` when using this snippet in a test class. If collection ordering is not fixed, seed a deterministic item or use explicit filter/sort instead of relying on the first element.

## Common mistakes

| Mistake | Consequence | Solution |
| --- | --- | --- |
| Client hard-codes `/api/orders` and `/api/orders/{id}` | Client is coupled to server routes. | Start from root and follow relations and `href`. |
| Returning only IDs in embedded items | Clients must manually construct item URIs. | Add a self link to each item representation. |
| Confusing collection self link with item self link | Client GETs the collection instead of the item. | Read the self link inside the selected embedded item. |
| Using fixed index in production | Changing collection order selects the wrong item. | Select by data or a search/filter relation. |
| Assuming HAL links self-describe POST and body | Client does not know the action's method/input. | Document the relation contract or advertise affordances/HAL-FORMS. |
| Using Traverson to execute write actions directly | Traverson focuses on GET traversal. | Use an HTTP client with the method described by the contract/affordance. |
| Calling an action even when the link no longer appears | Operation may be invalid or user lacks permission. | Use the new representation and handle errors; endpoint still authorizes. |
| Manually constructing page numbers | Ignores server filter, sort, or pagination policies. | Follow `next.href` when the relation is present. |
| Resolving relative URIs against the wrong base | Client navigates to the wrong target. | Resolve against the URI of the representation containing the link. |
| Sending tokens to every host in links | Can leak credentials. | Verify origin and trust policy before sending headers. |

## Key takeaways

- Clients only need to know the initial entry-point URI and media type; subsequent steps are discovered via hypermedia.
- API root advertises collection links; collections advertise item self links; items advertise conditional action links based on state.
- `EntityModel` represents an item with links; `CollectionModel` represents a collection; assemblers build links consistently.
- `WebMvcLinkBuilder` and `methodOn()` generate target URIs from controller mappings.
- Use CURIEs to shorten extension relation URIs in HAL.
- `Traverson.follow()` follows relations or JSONPaths; `.toObject()` converts the final representation into a model.
- Select items by data and extract the `self` link; do not build URIs from IDs.
- Standard HAL links do not describe method/body; write actions require a relation contract or affordances such as HAL-FORMS.
- Follow the `next` link for pagination; do not fabricate query parameters.
- Update the UI from the new response after an action; always handle errors and enforce permissions at endpoints.
- Resolve relative URIs against the proper base and only send credentials to trusted origins.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [Spring HATEOAS Reference – Client-side Support / Traverson](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#client.traverson)
- [Spring HATEOAS Reference – Representation Models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS API – Traverson](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/client/Traverson.html)
- [Spring HATEOAS API – RepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/RepresentationModelAssembler.html)
- [HAL Specification](https://stateless.group/hal_specification.html)
- [RFC 8288 – Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html)
