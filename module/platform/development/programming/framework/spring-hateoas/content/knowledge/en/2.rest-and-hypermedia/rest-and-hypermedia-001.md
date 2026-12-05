# REST Constraints

REST (Representational State Transfer) is an architectural style for distributed systems. REST describes how components communicate through resources, resource representations, and a uniform interface. An API that uses HTTP, returns JSON, and exposes CRUD endpoints is not necessarily REST in the true sense. What determines this is whether the API conforms to the REST architectural constraints.

In Spring HATEOAS, these constraints are especially important because the library helps applications include hypermedia in resource representations. Instead of requiring clients to assemble URLs based on internal server conventions, responses can provide links describing the next steps the client is permitted to perform.

After this lesson, you will be able to:

- Explain the six REST constraints and the purpose of each constraint.
- Distinguish between a resource, a resource representation, and client interaction state.
- Explain why the uniform interface and HATEOAS play a central role in REST.
- Identify which parts of the architecture Spring HATEOAS supports and which remain the application's design responsibility.
- Test hypermedia responses at the API contract level.

## What problem does REST solve?

In a distributed system, clients and servers can be developed, deployed, and upgraded independently. If clients must know internal URL structures, how the server stores data, or a fixed sequence of every business step, the two sides become tightly coupled. A small change on the server could force multiple clients to release new versions.

REST reduces that coupling by establishing communication rules that can be applied broadly:

- Resources are identified by identifiers, typically URIs.
- Clients and servers exchange representations of resources.
- Messages carry sufficient information for the recipient to understand how to process them.
- Clients discover available transitions through hypermedia.
- Components are separated and can communicate through intermediary layers.

For example, an order system might expose the resource `/orders/42`. The URI identifies order number 42; the returned JSON is a representation of the order at the time the response was generated. When the order is awaiting payment, the response may contain a `payment` link. Once the order is paid, that link may disappear and another link such as `shipment` may appear. Clients rely on the provided links to discover the next step.

REST is an architectural style, not another name for JSON, HTTP, or CRUD. JSON is a representation format; HTTP is a protocol that can be used to implement a REST interface; CRUD only describes certain data operations and does not by itself guarantee hypermedia.

## The six constraints of REST

REST consists of six constraints. The first five form the architectural foundation; the last constraint is optional.

| Constraint | Meaning | Key benefit |
| --- | --- | --- |
| Client–server | Separates user interface responsibilities from data storage and processing | Both sides can evolve independently |
| Stateless | Each request contains enough context for the server to process it; the server does not retain client session interaction state between requests | Easier scaling and request recovery |
| Cacheable | Responses must explicitly indicate whether they can be cached | Reduces latency and server load |
| Uniform interface | Components communicate through a consistent interface with clear semantics | Reduces coupling to specific implementations |
| Layered system | Clients do not need to know how many intermediary layers a request passes through | Easy to add gateways, proxies, caches, and security layers |
| Code-on-demand (optional) | The server can send executable code to the client | Can extend client behavior when needed |

### 1. Client–server

The client is responsible for presenting information and interacting with the user. The server is responsible for managing resources, applying business rules, and storing data. Both sides only need to agree on the communication contract.

Thanks to this separation, a web UI can be replaced with a mobile app without rewriting the entire server business logic. Conversely, the server can change its internal storage or implementation without forcing clients to change, provided the communication contract is preserved.

Spring HATEOAS helps build resource representations with links, but it does not create architectural separation on its own. The application still needs to keep controllers, services, domain logic, and the UI layer in their appropriate roles.

### 2. Stateless

Each request must carry enough information for the server to understand and process that request. The server does not rely on a conversation session stored specifically for a client to guess which step the current request belongs to.

For example, a request to fetch an order can send authentication credentials in the `Authorization` header. The server authenticates the request, reads the order data, and returns a response. The next request must also carry the necessary information on its own.

Stateless does not mean the server cannot store data. The server still persists orders, accounts, payment statuses, and long-lived business data. What is restricted is client interaction session state being relied upon implicitly between requests.

Benefits of statelessness:

- Any suitable server instance can handle the next request.
- The number of instances can be scaled with minimal reliance on session affinity.
- Requests are easier to retry and test independently.

In return, requests may need to resend part of the context and the server needs to authenticate each request. Therefore, request size, authentication mechanisms, and retry safety should be considered.

### 3. Cacheable

Responses must indicate whether the data can be cached. Clients, proxies, or intermediary caches can reuse a stored response instead of sending a new request to the server, if HTTP directives allow it.

HTTP provides commonly used headers:

- `Cache-Control: max-age=60` allows caching the response for the specified duration.
- `Cache-Control: no-store` instructs not to store the response in any cache.
- `ETag` provides an identifier for a specific version of a representation; clients can send `If-None-Match` to validate the version.
- `Last-Modified` and `If-Modified-Since` support timestamp-based change validation.
- `Vary` indicates which request headers affect the response and must be considered when selecting a cached copy.

Caching must be designed according to the nature of the data. Public catalogs that rarely change may be suitable for longer caching. Personal data or responses with links that depend on user permissions require cautious caching policies; a shared cache must never serve one user's representation to another user.

Spring HATEOAS focuses on resource models and links. Cache policies are still determined via HTTP and application configuration, such as through response headers, ETags, or caching mechanisms at the appropriate layer.

### 4. Uniform interface

This is the constraint with the most direct impact on how REST APIs are designed. Components interact through a consistent interface rather than relying on implementation details specific to each server. The uniform interface has four aspects.

**Resource identification.** Each resource has an identifier, typically a URI. For example, `/orders/42` identifies an order. A URI identifies a resource; it is not necessarily the name of a database table or a path to an internal object.

**Manipulation of resources through representations.** Clients receive resource representations and send appropriate representations to request changes. With HTTP, methods such as `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` express operation semantics. The server can change its storage structure without the client needing to know.

**Self-descriptive messages.** Requests and responses must carry information so the recipient knows how to process them. Methods, URIs, status codes, `Content-Type`, `Accept` headers, and related metadata all contribute to the message's meaning. For instance, `Content-Type: application/hal+json` indicates that the body uses the HAL JSON format.

**HATEOAS — hypermedia as the engine of application state.** Responses provide links so clients can discover the transitions that can be performed next. Clients understand the meaning of a link relation, then follow the URL provided by the server instead of constructing URLs from an implicit path convention.

HATEOAS helps reduce coupling to URI structures. If the server changes a resource's path while continuing to provide links with the right relations, clients designed to follow links can keep working without knowing the new path in advance.

### 5. Layered system

Clients communicate with the system's interface and do not need to know whether a request is handled directly by the application or passes through several intermediary layers. Those layers may include a reverse proxy, API gateway, load balancer, cache, authentication layer, or intermediary services.

Each layer can add a distinct responsibility. For example, a gateway validates tokens and enforces rate limits; a cache serves still-valid responses; the business application processes orders. The client still uses the same HTTP contract.

This constraint makes systems easier to organize and scale. However, each intermediary layer can increase latency and introduce additional points for observability, configuration, or error handling. Layers must also preserve HTTP semantics and not alter the response contract improperly.

### 6. Code-on-demand (optional)

The server can send executable code for the client to download and run, thereby extending client behavior. JavaScript downloaded from a server to a browser is a familiar example.

This is an optional constraint. Many REST APIs do not use code-on-demand and can still conform to REST. For enterprise APIs, sending executable code is often unnecessary and must be weighed against security, execution permissions, and version control considerations.

## HATEOAS and Spring HATEOAS

HATEOAS is the part of the uniform interface that allows clients to discover interaction state through hypermedia. A response does not only carry data; it can also describe links that are meaningful in the current context.

For example, an order might have the following relations:

| Link relation | Meaning |
| --- | --- |
| `self` | Link to the order resource itself |
| `orders` | Link to the collection of orders |
| `payment` | Currently available payment step |
| `cancel` | Currently available cancel action |
| `shipment` | Shipping information or next shipping step |

Business links such as `payment` or `cancel` should only appear when the corresponding action is available in the current state. The server must still check permissions and business conditions when receiving a request; the client seeing a link does not replace server-side security checks.

Spring HATEOAS provides data types and utilities to build hypermedia representations:

- `RepresentationModel` is the base class for models that can contain links.
- `EntityModel<T>` wraps a resource or DTO together with its links.
- `CollectionModel<T>` represents a collection of resources.
- `PagedModel<T>` supports representing paginated collections.
- `Link` represents a link along with its relation.
- `WebMvcLinkBuilder`, `linkTo`, and `methodOn` help create links based on controller mappings.
- `RepresentationModelAssembler` helps centralize converting domain objects into representation models.

Add the `spring-boot-starter-hateoas` dependency to a Spring Boot application to integrate Spring HATEOAS. When HAL configuration is used, resources with links are typically returned as `application/hal+json`.

### Example: creating links for an order resource

Suppose the application has an order DTO and a service providing data:

```java
import java.util.List;
import java.util.Optional;

public record Order(Long id, String description, String status) {}

public interface OrderService {
    Optional<Order> findById(Long id);
    List<Order> findAll();
}
```

The controller can use `EntityModel` and `CollectionModel` to return data along with links:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<Order> one(@PathVariable Long id) {
        Order order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }

    @GetMapping
    CollectionModel<EntityModel<Order>> all() {
        List<EntityModel<Order>> items = orderService.findAll().stream()
            .map(order -> EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()))
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

`linkTo(methodOn(...))` reads the mapping from the controller method signature to build the URI. This approach avoids repeating path strings in multiple places across the application. `withSelfRel()` creates the standard `self` relation; `withRel("orders")` creates a relation named `orders`.

With HAL JSON, the response for `GET /orders/42` has the following general shape (host and port depend on the runtime environment):

```json
{
  "id": 42,
  "description": "Mechanical keyboard",
  "status": "PENDING_PAYMENT",
  "_links": {
    "self": {
      "href": "http://localhost:8080/orders/42"
    },
    "orders": {
      "href": "http://localhost:8080/orders"
    }
  }
}
```

Clients can read `_links.self.href` to access the order again and `_links.orders.href` to navigate to the collection. Clients do not need to manually concatenate `/orders/` with the order ID.

### Links and action descriptions

A typical HAL link consists of a URI and a link relation. It tells the client there is a destination with a specific meaning, but a basic HAL link alone does not fully describe the HTTP method or input fields of a form.

When the contract needs to clearly describe actions, methods, and input data, Spring HATEOAS supports affordances. An affordance attaches interaction capability metadata to a link. Formats such as HAL-FORMS can represent templates, methods, and input properties so clients understand how to execute an action.

For example, the response for an order awaiting payment can advertise a `pay` affordance with the `POST` method and the information required for the payment operation. Once the order is paid, the server may no longer advertise that affordance. The exact representation depends on the media type and hypermedia configuration chosen by the API.

You should not attach a fixed `cancel` link to every order if some orders cannot be canceled. Links or affordances should reflect the current state. Even so, the server must re-verify state, access permissions, and input data at the time the command is processed because the state may have changed after the response was sent.

## Testing hypermedia contracts

Testing hypermedia APIs requires verifying both data and links. If tests only check status codes or JSON fields, they may miss cases where the server accidentally removes or renames a link relation that clients depend on.

Example with Spring MVC Test:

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
    void orderResponseContainsNavigationLinks() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.orders.href").exists());
    }
}
```

The test above assumes that order ID 42 has been prepared in the test environment. In a real project, you should add tests for different business states, such as ensuring the `cancel` link only appears when the order can be canceled, or the payment affordance only appears when the order is awaiting payment.

A hypermedia contract test suite should verify:

1. Whether the response has the exact media type advertised by the API.
2. Whether each resource has an appropriate `self` link.
3. Whether key link relations are present and point to the correct resources.
4. Whether links or affordances reflect the current business state and permissions.
5. Whether clients can follow links to execute business flows without manually constructing URIs.
6. Whether URI changes preserve the link relations and contract semantics that clients depend on.

## Common misconceptions

**Using HTTP and JSON means it is REST.** HTTP and JSON are common technologies when implementing REST APIs, but an API that simply returns JSON at fixed endpoints may lack a uniform interface and HATEOAS.

**Stateless means the server stores no data.** The server still stores business state. Statelessness refers to each request carrying the required context itself, without relying on implicitly stored client session state.

**Having URLs in the response means you have HATEOAS.** Links need relations and semantics so the client understands their purpose. If clients still have to know all paths in advance and decide how to construct URLs themselves, hypermedia is not truly driving discovery.

**A link alone fully describes a command.** A basic HAL link primarily provides a destination and a relation. When you need to describe the method and input data, consider affordances and an appropriate media type such as HAL-FORMS.

**Having an affordance means the server has guaranteed permission to execute.** An affordance describes capabilities advertised in the response. The server must still validate authentication, authorization, state, and business rules when receiving a request.

**Spring HATEOAS automatically makes an API RESTful.** The library provides tools to create representation models, links, and affordances. The architecture achieves its goals only when the application properly designs the REST constraints and clients actually use hypermedia.

## Conclusion

The six REST constraints establish a communication architecture with decoupling, scalability, and clear contracts. Among them, the uniform interface and HATEOAS enable clients to discover resources and business transitions from server responses. Spring HATEOAS supports implementing this part through representation models, link builders, assemblers, and affordances.

When designing an API, start from resources and business semantics, define the representations and link relations to expose, and then test the links as part of the API contract. This approach keeps clients coupled to the meaning of the API rather than to URL structures and server implementation details.
