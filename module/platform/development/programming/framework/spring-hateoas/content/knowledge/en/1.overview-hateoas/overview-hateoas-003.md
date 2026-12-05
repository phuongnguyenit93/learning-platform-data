# Hypermedia in REST

REST describes resources through representations and allows clients to interact with them via a uniform interface. An API may provide URIs for clients to call individual endpoints, but if the client must construct paths itself or memorize the entire business flow, it remains tightly coupled to the server's URL structure. Hypermedia solves that discovery and navigation problem: each resource representation can carry links indicating where the client can go next.

In the Spring ecosystem, Spring HATEOAS provides the data types and tools to construct such representations. This article focuses on the role of hypermedia in REST, how links are interpreted, and how Spring HATEOAS embeds links into HTTP responses.

## 1. The problem when APIs only return data and fixed URIs

Suppose an e-commerce system has an API to view orders. The client knows in advance that to view order 42 it must call:

~~~http
GET /api/orders/42
Accept: application/json
~~~

The server returns:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000
}
~~~

The response has enough data to display the order, but does not indicate the next steps. The client may have to know on its own that a pending order is paid at `/api/orders/42/payment`, while order cancellation happens at `/api/orders/42/cancellation`. These rules are frequently duplicated across client source code, documentation, and integrating applications.

When the server changes its URL structure, clients that construct or store old URLs may fail even though the business semantics of the resource have not changed. A client might also display an action button that is no longer valid because the order status has transitioned from `PENDING` to `PAID`.

Hypermedia allows the server to place appropriate links directly inside the resource's representation. The client starts from a known entry point, reads the links, and navigates based on their relations. As a result, the client relies far less on guessing URL structures and next steps.

## 2. Hypermedia and HATEOAS in REST

Hypermedia is a way of combining content with controls for navigating to related content or actions. On a web page, those controls might be links, forms, and buttons. In a REST API, they are typically represented as links and affordances in HTTP messages.

HATEOAS stands for *Hypermedia As The Engine Of Application State*. It is a REST architectural constraint: the client discovers available states and transitions through hypermedia provided by the server. The server sends the current representation along with links meaningful in that context; the client chooses the appropriate link and sends the next request.

For example, when a client accesses a pending order, the server can return links to the order itself, the order list, and the cancellation action. Once the order is paid, the server can omit the cancellation link and provide a link to view the receipt. The links reflect the transitions the API advertises for the resource in its current state.

HATEOAS does not simply mean adding a URL field to JSON. To navigate effectively, the client needs to understand the meaning of the link relation, the representation type, and the corresponding protocol. The server must publish relations with stable semantics; the client must rely on those relations rather than parsing URL strings to guess business logic.

A typical HATEOAS flow involves these steps:

1. The client knows an API entry-point URI, or obtains it from configuration or another application.
2. The client sends a request and receives a resource representation.
3. The client reads the links and their relations to locate the appropriate resource or transition.
4. The client follows the chosen link and continues reading the new representation.

The server still processes each request over HTTP and preserves REST statelessness. A link is not a server-side session storing client state; it is navigation information sent inside the representation.

## 3. Components of a hypermedia representation

### Resources and representations

A resource is a concept exposed by the API for clients to interact with, such as an order, a customer, or a payment. A representation is the data exchanged to describe a resource at a point in time. A resource can have multiple representation forms depending on the media type and the client's request.

In Spring HATEOAS, common representation model classes include:

| Type | Purpose |
| --- | --- |
| `RepresentationModel` | Base class for a representation model that can attach links |
| `EntityModel<T>` | Wraps a content object along with its links |
| `CollectionModel<T>` | Represents a collection of models, typically used for resource lists |
| `PagedModel<T>` | Represents a paginated collection along with page navigation metadata |

These types separate business data from API navigation. The wrapped object can still be a curated DTO or view model; links are attached to the representation layer at the API boundary.

### Link and link relation

A link typically has a target (URI) and a relation (abbreviated as rel). The URI tells the client where it can send a request; the rel tells the client what that link means in the context of the representation.

Some common relations:

| Relation | Common meaning |
| --- | --- |
| `self` | URI of the resource currently being represented |
| `next` and `prev` | Next page and previous page in a collection |
| `first` and `last` | First page and last page |
| `collection` | The collection containing the current resource |
| Domain relations such as `cancel`, `payment` | Related resource or action according to the API's conventions |

Standard relations can use names registered in the IANA Link Relation Registry. For application-specific extension relations, the development team should define clear semantics and keep them stable. Avoid naming rels solely after controller names or internal paths.

Clients should look up a link by its rel and then use the provided URI. Clients should not split URIs into segments, append IDs to paths themselves, or assume all resources live under the same URL prefix.

### Affordance: describing how to interact

A link identifies a target and its relation. An affordance adds information about the interaction capabilities supported by that target, such as the HTTP method, input payload, or form structure. This distinction matters for write operations: a regular HAL link primarily carries a URI, so by itself it does not fully describe an update form or the complete request schema.

When clients need to know which fields to send to update a resource, the API can use a hypermedia format that supports affordances, such as HAL-FORMS, or publish the operation contract through a suitable mechanism. Advertising affordances helps clients build UIs and requests based on capabilities provided by the server.

## 4. HAL representation

HAL (*Hypertext Application Language*) is a popular JSON format for representing resources and hypermedia links. HAL uses `_links` for links and `_embedded` for embedded resources. An illustrative response for a pending order might look like this:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/api/orders"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/42/cancellation"
    },
    "payment": {
      "href": "https://api.example.com/api/orders/42/payment"
    }
  }
}
~~~

In this example, `self` points to the current order. `collection` leads to the list of orders. The two relations `cancel` and `payment` advertise business capabilities associated with an order in the `PENDING` state. When the order is no longer eligible for cancellation or payment, the server can omit the corresponding links from the representation.

HAL also supports embedding related resources inside `_embedded`. For instance, an order list can contain embedded order representations; each item can still carry a `self` link so the client can open the detailed resource. Embedding reduces round trips when related data is needed immediately, while links allow the client to continue navigating when necessary.

The media type commonly used for HAL is `application/hal+json`. A client can indicate its preference for this format via the header:

~~~http
Accept: application/hal+json
~~~

Clients need to check the actual media type in the response and handle the format declared by the API. Do not assume every JSON payload follows the HAL structure.

## 5. Creating links with Spring HATEOAS

In a Spring Boot application, you can add the Spring HATEOAS starter to Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-hateoas</artifactId>
</dependency>
~~~

The starter brings Spring HATEOAS components into the application and integrates with the Spring MVC ecosystem. The example below illustrates wrapping a DTO in `EntityModel` and creating links based on controller mappings.

~~~java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.CollectionModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderDto> getOrder(@PathVariable Long id) {
        OrderDto order = orderService.getById(id);

        EntityModel<OrderDto> model = EntityModel.of(order);
        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(id)).withSelfRel());
        model.add(linkTo(methodOn(OrderController.class)
                .listOrders()).withRel("collection"));

        if (order.status() == OrderStatus.PENDING) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancelOrder(id)).withRel("cancel"));
        }

        return model;
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderDto>> listOrders() {
        List<EntityModel<OrderDto>> items = orderService.findAll().stream()
                .map(order -> EntityModel.of(
                        order,
                        linkTo(methodOn(OrderController.class)
                                .getOrder(order.id())).withSelfRel()))
                .toList();

        return CollectionModel.of(
                items,
                linkTo(methodOn(OrderController.class)
                        .listOrders()).withSelfRel());
    }

    @DeleteMapping("/{id}/cancellation")
    public ResponseEntity<Void> cancelOrder(@PathVariable Long id) {
        orderService.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
~~~

The example assumes the application already defines `OrderService`, `OrderDto`, and `OrderStatus`; data access and business rules are omitted to focus on how representations are constructed.

`EntityModel.of(order)` creates a model for a single order. `withSelfRel()` attaches the `self` relation; `withRel("collection")` attaches an API-defined relation. `linkTo(methodOn(...))` reads mapping information from the controller method to construct the URI. This approach avoids duplicating path strings and keeps links aligned with mappings when endpoint structures change.

The status check illustrates publishing links contextually: the order only includes the `cancel` link while in the `PENDING` state. This rule must remain consistent with server-side business logic. The fact that a client does not see a link does not replace authorization and state checks at the endpoint; the server must still authenticate and reject invalid requests.

`CollectionModel` represents a list and allows attaching links at the collection level. Each element in the list can also be an `EntityModel` carrying its own links. For paginated lists, `PagedModel` provides a better-suited model to represent page metadata and navigation links.

### Action links and HTTP methods

In the example, the `cancel` rel points to the order cancellation endpoint. A basic HAL link provides a URI and a rel; it does not self-describe every request detail such as the HTTP method and input data schema. Clients must understand the semantics of the relation and the corresponding contract. If the goal is for clients to discover both the method and the payload to submit, design affordances and choose a media type capable of expressing them, such as HAL-FORMS.

Do not publish an action link merely because an endpoint exists. Links should reflect what can be executed in the context of the current resource and user. At the same time, the server must re-verify permissions, state, and input data on every request because a client may send a stale URI or intentionally call an endpoint directly.

## 6. How do clients navigate the API?

A hypermedia client should start from a published entry-point URI. After receiving a representation, the client looks up a rel it understands, extracts the corresponding `href`, and follows that link. For instance, the client might look for the `self` rel to open order details or the `next` rel to move to the next page. When canceling an order, the client looks for the `cancel` relation instead of constructing a path from the ID.

Clients should handle the following scenarios:

- An optional link may be absent because the resource is not in a state that permits the operation.
- An unknown rel can be ignored; this allows the server to introduce new links without breaking older clients.
- A link may point to a different host or path. The client should use the received URI according to the application's security policies rather than modifying the URI itself.
- A request following a link can still fail due to state changes, revoked permissions, or network errors. The client needs to handle HTTP responses just like with any other API.

Clients also need to understand the rels that matter to their business functionality. Hypermedia reduces coupling to URI structure, but it cannot enable a client to automatically understand a brand-new business action if the client has no logic to handle that action yet.

## 7. Hypermedia supports API contract evolution

When clients depend on hardcoded URIs, path changes can force simultaneous updates across multiple clients. With hypermedia, clients obtain URIs from the current representation, giving the server more freedom to change path structures while preserving link relations and semantics.

The server can also add new rels or vary the set of links by state. Older clients can ignore unknown rels; newer clients can take advantage of new capabilities when encountering the corresponding links. This supports API evolution by reducing coupling between client and server.

However, hypermedia does not automatically make every change backward-compatible. Changing the meaning of a rel, removing a link clients rely on, altering data structures, or changing media types can still break integrations. Link relations, media types, and data fields must be treated as part of the API contract and managed deliberately.

Several helpful design principles:

1. Start from a stable entry point and advertise the links needed for API discovery.
2. Choose rels based on business meaning or existing standards; document the semantics of extension rels.
3. Let the server build URIs from mappings and runtime context instead of requiring clients to construct URLs.
4. Only advertise operations appropriate for the resource state and access context.
5. Keep authentication, authorization, and business rule enforcement on the server, even when a link has been provided.
6. Manage changes to rels, media types, and representation structures as API contract changes.

## 8. Testing hypermedia links

Testing a hypermedia API requires verifying both resource data and advertised navigation capabilities. With HAL responses, you can use MockMvc and JSONPath to assert the presence of relations:

~~~java
mockMvc.perform(get("/api/orders/42")
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.collection.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
~~~

You should add tests for states where cancellation is disallowed to confirm that the `cancel` rel is not advertised in those cases. If the API supports user-based authorization, verify the link set across different permission contexts. When testing, prefer asserting rels and contract behavior; avoid unnecessary dependence on hostnames, ports, or implementation details that may change.

Beyond checking JSON structure, integration tests should follow returned links to verify that targets work properly, HTTP methods are supported, and the server re-enforces business rules. If the API exposes affordances, verify both the HTTP method and input metadata described by the affordances.

## 9. Key takeaways

Hypermedia embeds navigation information into resource representations. In REST, HATEOAS requires clients to discover possible transitions through links advertised by the server. A link pairs a URI with a rel; an affordance can further describe how to interact with it. HAL is a widely used JSON format for representing `_links` and `_embedded`, while Spring HATEOAS provides `EntityModel`, `CollectionModel`, `PagedModel`, and `WebMvcLinkBuilder` to build those representations in Spring applications.

When designing an API, have the server advertise meaningful links according to resource state, keep rel semantics stable, and test navigation capabilities as part of the contract. Clients can then discover the API from received representations rather than having to know the entire endpoint structure upfront.
