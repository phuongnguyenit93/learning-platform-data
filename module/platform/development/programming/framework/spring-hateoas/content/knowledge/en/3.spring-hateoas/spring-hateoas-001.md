# Goals of the Library

Spring HATEOAS is a library in the Spring ecosystem that helps build REST APIs following the **hypermedia** approach. The library provides a representation model capable of carrying links, tools to generate URIs based on application mappings, ways to assemble resources into representations, and support for hypermedia formats such as HAL. The goal is to enable clients to discover resources and next actions through the content returned by the server.

The name HATEOAS stands for *Hypermedia As The Engine Of Application State*. The core idea is that a client's navigation state is driven by hypermedia controls inside the representation. When a client receives a resource, the server provides meaningful links that allow the client to navigate to related resources or perform the next step. The client relies on link relations and the media type contract to understand the meaning of those paths.

## 1. Problems Spring HATEOAS Solves

A REST API might return JSON containing business data without any links:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000
}
```

This representation tells the client that the order has ID `42`, is pending, and has a total amount of `1250000`. However, if the client wants to view details, cancel the order, or check payment, it needs to know the URIs of the next endpoints. If these URIs are hardcoded in the client code, the client becomes coupled to the server's URL structure. When the server changes paths, many clients may have to be updated accordingly.

The server can instead return a representation with hypermedia:

```json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.test/orders/42"
    },
    "orders": {
      "href": "https://api.example.test/orders"
    },
    "cancel": {
      "href": "https://api.example.test/orders/42/cancellation"
    }
  }
}
```

The client can look up the `self` relation to open the order itself, `orders` to go back to the list, and `cancel` to start the cancellation operation. The client does not need to construct paths from the order ID using a custom URL convention as long as it follows the relations provided by the API.

Spring HATEOAS helps Spring applications create and manage such representations consistently. If every link were built manually with strings, the application would easily duplicate code, construct incorrect URIs when mappings change, or produce inconsistent representations across controllers. The library's abstractions help separate domain business data from the hypermedia structure.

## 2. Core Goals

### 2.1. Making Links Part of the Representation

Instead of returning a plain data object, the application can return a model containing both data and links. Each link is attached to a *link relation*, such as `self`, `next`, `prev`, `orders`, or a business relation defined by the API.

A link relation describes the **meaning** of the link. The client should rely on a relation like `next` to know it points to the next page, rather than inferring it from the URI string. For custom relations, the development team needs to define stable semantics and document them so clients can understand them.

### 2.2. Generating URIs from Application Mappings

Spring HATEOAS provides `WebMvcLinkBuilder` for Spring MVC. The `linkTo(...)` and `methodOn(...)` methods allow creating links based on controllers and handler methods. As a result, link creation code follows the application's mappings rather than manually concatenating path strings.

### 2.3. Providing Abstractions for Single Resources and Collections

The library offers model types to represent various resource shapes: `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`. They allow the application to attach links at the resource, list, or paginated data level.

### 2.4. Supporting Hypermedia Formats

Spring HATEOAS provides support for hypermedia media types. HAL (*Hypertext Application Language*) is a popular choice, using `_links` for links and `_embedded` for embedded resources. Using a consistent format helps the client and server agree on how links are exchanged.

### 2.5. Supporting Action Discovery and API Evolution

The server can include an action link in a representation when that action is available for the current resource state. For example, an order in `PENDING` state may have a `cancel` link; a `SHIPPED` order may no longer include this link. The client discovers currently available capabilities from the response.

When the server changes its URI structure while preserving the link relations and their meanings, hypermedia-driven clients can continue working without knowing the new paths in advance. This reduces tight coupling between the client and the server's URL structure, helping the API contract evolve more stably.

## 3. Key Abstractions

| Type | Role | When to Use |
| --- | --- | --- |
| `RepresentationModel<T>` | Base class for building custom representations that can carry links | When you need a dedicated, clearly structured response type |
| `EntityModel<T>` | Wraps a content object together with links | When you want to add hypermedia to an existing DTO or response object |
| `CollectionModel<T>` | Represents a collection of representations | When returning a list of resources |
| `PagedModel<T>` | Represents a collection with pagination metadata | When the API returns paginated data |
| `Link` | Describes a link and its relation | When adding `self`, `next`, or business relations |
| `RepresentationModelAssembler` | Converts a domain object or DTO into a representation with links | When you want to centralize representation-building logic and reuse it across endpoints |

When you need to define a custom response type, you can extend `RepresentationModel`:

```java
import org.springframework.hateoas.RepresentationModel;

class OrderModel extends RepresentationModel<OrderModel> {

    private final Long id;
    private final String status;

    OrderModel(Long id, String status) {
        this.id = id;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }
}
```

`OrderModel` both carries order data and inherits the ability to add links from `RepresentationModel`. A controller or assembler can instantiate this object and call `add(...)` to attach the `self` link and appropriate actions.

For example, `EntityModel<OrderView>` represents a single order as a response with links. `CollectionModel<EntityModel<OrderView>>` can represent a list of orders, where each element has its own links and the collection itself can include additional navigation links.

## 4. Integration Example in a Spring MVC Controller

Suppose the application has an `OrderService` to query orders and an `OrderView` DTO to expose data. A controller can build representations using `EntityModel`:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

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
    EntityModel<OrderView> one(@PathVariable Long id) {
        OrderView order = orderService.findViewById(id);

        return EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }

    @PostMapping("/{id}/cancellation")
    EntityModel<OrderView> cancel(@PathVariable Long id) {
        OrderView order = orderService.cancelAndFindView(id);
        return EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel());
    }

    @GetMapping
    CollectionModel<EntityModel<OrderView>> all() {
        List<EntityModel<OrderView>> orders = orderService.findAllViews().stream()
                .map(order -> EntityModel.of(order,
                        linkTo(methodOn(OrderController.class)
                                .one(order.id())).withSelfRel()))
                .toList();

        return CollectionModel.of(orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

In this example:

- `EntityModel.of(...)` wraps the DTO along with its links.
- `linkTo(methodOn(OrderController.class).one(id))` references the `one` handler to generate the detail URI.
- `withSelfRel()` attaches the standard `self` relation.
- `withRel("orders")` attaches the business relation `orders`.
- `CollectionModel.of(...)` represents the list and the collection's links.

`methodOn(...)` creates a proxy used to describe the controller call; it does not execute the handler method's business logic while constructing the link. The `OrderView` return type, `OrderService`, and query methods in the example are components of a hypothetical application and must be defined in an actual project. For projects using a Java version that does not yet support `Stream.toList()`, you can replace it with the corresponding list collection approach for that Java version.

When the application is configured to output HAL, the client can request a representation using the `Accept: application/hal+json` header. The returned JSON will contain a `_links` section with the added relations. Specific configuration details depend on the Spring Boot version, Spring HATEOAS version, and the application's content negotiation mechanism.

## 5. From Domain Data to Hypermedia Representation

An application should distinguish three conceptual layers:

1. **Domain model** describes the business logic, such as `Order`, payment status, and rules on whether it can be cancelled.
2. **DTO or view model** defines which business data is exposed through the API.
3. **Hypermedia representation** adds navigation links and metadata to that DTO.

This separation helps avoid leaking HTTP link details into entities persisted in the database. For example, `Order` can provide `canBeCancelled()` to reflect a business rule; an assembler class or representation-building method uses that result to decide whether to add the `cancel` link.

An assembler can centralize this conversion:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

class OrderModelAssembler
        implements RepresentationModelAssembler<OrderView, EntityModel<OrderView>> {

    @Override
    public EntityModel<OrderView> toModel(OrderView order) {
        EntityModel<OrderView> model = EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel());

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class)
                    .cancel(order.id())).withRel("cancel"));
        }

        return model;
    }
}
```

The controller can use the assembler across multiple endpoints so representations of the same resource type remain consistent. In a real application, ensure that `canBeCancelled()` reflects the actual business policy and that the cancellation endpoint still re-checks the condition when receiving a request. Having a link in the response is not an authorization mechanism.

## 6. Affordances: Describing Actions Beyond a Link

A basic `Link` tells the client that it can follow a URI with a given relation. In some APIs, clients also need metadata describing how to perform the action, such as the HTTP method or input fields. Spring HATEOAS provides the **affordance** concept to attach action-capability descriptions to links.

Affordances can support creating richer representations, such as an update action with described input fields. However, a client can only leverage this metadata if both the media type and the client implementation support it. Not all hypermedia formats represent affordances in the same way; a basic HAL link does not automatically describe the full schema of a request body.

## 7. What Spring HATEOAS Does Not Solve on Its Own

The library provides tools for building hypermedia representations. It does not replace business design, security, persistence, or API testing.

- **Does not grant authorization automatically:** a `cancel` link only advertises a capability. The server must still authenticate the user, verify permissions, and validate resource state when handling the request.
- **Does not create a complete business contract by itself:** the development team still needs to define relation semantics, data structures, error codes, and state transition rules.
- **Does not make every client automatically compatible:** clients must understand the media type, relations, and business rules published by the API.
- **Does not guarantee backward compatibility solely by having links:** changing the meaning of a relation or data structure can still break clients.
- **Does not require every response to have many links:** only provide links that are useful for discovery and navigation within the resource's context.

Therefore, Spring HATEOAS is a tool for implementing an intentional hypermedia design. API quality still depends on how the team names relations, chooses media types, models actions, and keeps the contract semantics stable.

## 8. Verifying That Library Goals Are Applied

When evaluating a Spring HATEOAS endpoint, you can check the following points:

- The response has a clear resource model and contains the data needed by the client.
- The `self` link points to the right resource.
- Relations have consistent names and meanings; the client does not have to infer actions from URL strings.
- Navigation or action links reflect the resource state at the time the response is created.
- URIs are generated from application mappings and do not rely on manual string concatenation in multiple places.
- The media type is clearly advertised and the response structure conforms to that format, such as HAL.
- The client can follow received links to continue interacting; the server still checks permissions and business conditions on subsequent requests.

For Spring MVC integration tests, you can use `MockMvc` to call endpoints, verify `Content-Type`, and check paths inside `_links`, such as `$._links.self.href` or `$._links.cancel.href` according to the actual JSON structure. You should test both cases where an action is available and where it is unavailable to verify that the link set changes properly with the resource state.

When applied in line with its goals, Spring HATEOAS helps REST APIs publish resource discovery and interaction steps directly inside representations. As a result, clients can navigate according to the hypermedia contract while the server retains room to evolve URI structures and endpoint organization without breaking the published link semantics.
