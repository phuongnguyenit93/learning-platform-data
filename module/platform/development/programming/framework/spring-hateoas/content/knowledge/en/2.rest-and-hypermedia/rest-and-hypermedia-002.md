# Clients Do Not Hardcode Fixed URIs

In a REST API with hypermedia, the client only needs to know the API's entry point URI and the semantics of link relations. The server returns the URIs to use in each response. The client reads the link and follows it, instead of constructing paths like `/orders/42/cancellation` itself.

Spring HATEOAS helps build this style of contract using resource models with links, utilities for generating URIs from controller mappings, and hypermedia formats such as HAL. As a result, the server can reorganize paths without forcing clients to know the internal URI structure.

## Objectives

After this lesson, you will be able to:

- Explain why clients should only depend on the entry point and link relations.
- Use `EntityModel`, `CollectionModel`, and `RepresentationModel` to represent resources with hypermedia.
- Generate links from Spring MVC mappings using `linkTo` and `methodOn`.
- Return HAL links and action links based on resource state.
- Understand the role of affordances and how to test link contracts.

## The problem when clients construct URIs themselves

Suppose an order management application exposes an API with the following paths:

```text
GET  /api/orders
GET  /api/orders/{id}
POST /api/orders/{id}/cancellation
```

A client might construct the URI to cancel an order itself:

```java
URI cancelUri = URI.create(apiBaseUrl + "/api/orders/" + orderId + "/cancellation");
```

This approach couples the client to the server's URI structure. If the server moves the resource to `/sales/orders/{id}` or changes the cancellation action path, a client constructing URIs according to the old convention may break. The client may also have to infer which actions are valid from the order status on its own.

With hypermedia, the server sends links to existing resources and available actions. The client only needs to understand link relations—for example, `orders` means the list of orders and `cancel` means the cancel order action. The `href` value specifies the current URI to perform the next step.

## What makes up a hypermedia contract?

| Component | Meaning | Example |
|---|---|---|
| Entry point | Initial URI the client is configured to access | `https://api.example.test/` |
| Relation (`rel`) | Meaning of the link in the resource's context | `self`, `orders`, `next`, `cancel` |
| `href` | Target URI provided by the server | `https://api.example.test/sales/orders/42` |
| Media type | How the client parses data and links | `application/hal+json` |

The client still needs to know the entry point, media type, and the semantics of the relations it uses. What changes is that the client does not need to know every path in advance or build URIs from IDs and routing conventions.

Standard relations like `self`, `next`, and `prev` have well-known meanings. Business relations such as `orders` or `cancel` should be clearly documented in the API contract or profile documentation so clients interpret them accurately. Relation names are part of the contract; their meanings should not be changed silently.

## Adding Spring HATEOAS

For a Spring Boot project using Gradle, add the starter:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-hateoas'
}
```

The starter provides the hypermedia model classes and integration with Spring MVC. Spring Boot also auto-configures HAL support for applications using this starter.

## Representing resources with models

Spring HATEOAS provides several commonly used model types:

- `RepresentationModel<T>` is the base class for a representation that can contain links.
- `EntityModel<T>` wraps a single resource along with its links.
- `CollectionModel<T>` represents a collection of resources along with collection-level links.

The example below uses a simple DTO. `OrderService` represents the application's business layer; data retrieval and update methods are implemented in that layer.

```java
public record OrderView(long id, String status, boolean cancellable) {
}
```

The controller can generate links directly from the method mappings:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> items = orders.findAll().stream()
            .map(order -> EntityModel.of(
                order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()
            ))
            .toList();

        return CollectionModel.of(
            items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @GetMapping("/{id}")
    EntityModel<OrderView> one(@PathVariable long id) {
        OrderView order = orders.findById(id);

        Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();
        EntityModel<OrderView> model = EntityModel.of(
            order,
            self,
            linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );

        if (order.cancellable()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id)).withRel("cancel"));
        }

        return model;
    }

    @PostMapping("/{id}/cancellation")
    ResponseEntity<Void> cancel(@PathVariable long id) {
        orders.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

`methodOn` creates a proxy invocation so Spring HATEOAS can identify the controller method to reference. `linkTo` combines that method's mapping metadata with the current application address to create a `Link`. Therefore, the code does not concatenate URI strings manually or duplicate paths declared in annotations.

In the example, the `self` link points to the order's representation. The `orders` link allows the client to navigate back to the collection. The `cancel` link is added only when the order can be canceled. Business conditions must be evaluated on the server; the client uses the presence of the link to know which action is advertised.

An entry point endpoint can advertise the `orders` relation:

```java
import java.util.Map;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
class ApiEntryPoint {

    @GetMapping("/")
    EntityModel<Map<String, String>> root() {
        return EntityModel.of(
            Map.of("service", "orders"),
            linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );
    }
}
```

The client is configured with the entry point URI. From there, the client locates `_links.orders.href` in the representation to access the order list. If the server changes the mapping of `OrderController`, Spring HATEOAS generates the link with the new mapping and the entry point continues advertising it.

## HAL: embedding links in JSON

HAL is a JSON format for representing resources and their links. An order representation might look like this:

```json
{
  "id": 42,
  "status": "NEW",
  "cancellable": true,
  "_links": {
    "self": {
      "href": "https://api.example.test/sales/orders/42"
    },
    "orders": {
      "href": "https://api.example.test/sales/orders"
    },
    "cancel": {
      "href": "https://api.example.test/sales/orders/42/cancellation"
    }
  }
}
```

This is an illustrative example of the HAL structure; actual URIs are generated from the running mappings. With an HTTP client, this format can be requested using the header:

```http
GET / HTTP/1.1
Host: api.example.test
Accept: application/hal+json
```

The client reads the `href` of the `orders` relation, sends a request to that URI, and then continues reading the links in the returned representation. When it needs to cancel the order, the client looks up the `cancel` relation and uses that link's URI. The client never has to concatenate `/orders/`, the ID, and `/cancellation` into a path.

The resource discovery flow can be visualized as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring API
    C->>S: GET entry point
    S-->>C: HAL with orders link
    C->>S: GET href of orders
    S-->>C: Order list and self links
    C->>S: GET href of self
    S-->>C: Order and cancel link if available
    C->>S: POST href of cancel
    S-->>C: 204 No Content
```

The presence of a link indicates an action advertised by the server in the current representation. It does not replace access control checks or state validation on the server: the state may change between the time the client reads the link and when it sends the request.

## Describing actions with affordances

A basic `Link` tells the client the destination and relation of the link. However, simply looking at a `cancel` link, the client might not know for sure which HTTP method to use or what structure of input data to send.

Spring HATEOAS supports `Affordance` to attach action descriptions to a link. For example, the cancel operation can be attached to the `self` link:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;

Link self = linkTo(methodOn(OrderController.class).one(id)).withSelfRel();

if (order.cancellable()) {
    self = self.andAffordance(
        afford(methodOn(OrderController.class).cancel(id))
    );
}

return EntityModel.of(order, self);
```

Affordances are inferred from the controller method, so they can carry operation metadata such as the HTTP method and the inputs required by the endpoint. To convey this action description to the client, the application needs to use a hypermedia format that supports affordances, such as HAL-FORMS, and configure appropriate content negotiation. Plain HAL JSON represents links inside `_links`; having a HAL link alone does not mean the client has received the full schema for a form or operation.

Choose the level of description appropriate for the client. If the client already knows the contract of the `cancel` relation, a link may be enough for the client to select the right operation. If the client needs to discover both the method and the payload structure to send, provide affordances through a media type that supports that information.

## Testing link contracts

Tests should verify that required relations are present in the representation and unavailable actions are omitted. Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.mockito.BDDMockito.given;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    OrderService orders;

    @BeforeEach
    void setUp() {
        given(orders.findById(42L)).willReturn(new OrderView(42L, "NEW", true));
        given(orders.findById(99L)).willReturn(new OrderView(99L, "SHIPPED", false));
    }

    @Test
    void publishesCancelLinkWhenOrderCanBeCancelled() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.cancel.href").exists());
    }

    @Test
    void omitsCancelLinkWhenOrderCannotBeCancelled() throws Exception {
        mockMvc.perform(get("/orders/{id}", 99).accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$._links.cancel").doesNotExist());
    }
}
```

In `@WebMvcTest`, `OrderService` is mocked so each test case has a clear business state. In client integration tests, you should extract the URI from the relation's `href` and call that URI. This verifies both discoverability and link traversal, rather than only asserting a specific path string.

## When the server changes URIs

Suppose the server changes the controller mapping from `/orders` to `/sales/orders`. Links generated with `linkTo(methodOn(...))` will reflect the new mapping. If the entry point URI remains stable and the `orders` relation keeps the same meaning, the client can continue following the new `href` without knowing that the path changed.

This does not mean URIs can change arbitrarily without contract management. Clients still depend on:

- The provided or configured entry point URI.
- The media type and how representations are decoded.
- Stable semantics of the relations the client uses.
- HTTP rules and input payloads documented for each action.

When changing the meaning of a relation, the structure of a representation, or business rules, the API still needs documentation, compatibility testing, and an appropriate versioning strategy. Hypermedia reduces coupling to routing conventions; it does not eliminate the contract between client and server.

## Common pitfalls

| Practice | Consequence | Solution |
|---|---|---|
| Client concatenates strings to build URIs from IDs | Client becomes coupled to path structure | Read `href` from the link relation |
| Treating the `rel` name as if it were a URI | Confuses link semantics with target address | Read the URI from the `href` attribute |
| Changing a relation's meaning arbitrarily | Client misinterprets the action or resource | Keep semantics stable and document custom relations |
| Assuming a link's presence guarantees the request will succeed | Ignores permissions and state that may have changed | Server always re-validates permissions and business conditions |
| Assuming a HAL link fully describes a form | Client does not know the schema or HTTP method to use | Use affordances and a supporting media type when action descriptions are needed |

## Key takeaways

A hypermedia client starts from the entry point URI, reads link relations, and follows the `href` provided by the server. Spring HATEOAS helps generate those links from controller mappings, wrap them in `EntityModel` or `CollectionModel`, and serialize them in formats such as HAL. When more detailed operation descriptions are needed, affordances combined with an appropriate media type can provide additional metadata to the client. The API contract therefore centers on the meaning of resources and relations, instead of forcing clients to memorize every server path.
