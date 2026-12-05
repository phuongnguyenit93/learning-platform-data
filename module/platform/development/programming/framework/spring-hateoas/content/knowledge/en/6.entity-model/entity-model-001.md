# What is EntityModel?

`EntityModel<T>` is a representation model type in Spring HATEOAS used to wrap a content object along with its hypermedia links. Instead of returning a standalone DTO, a controller can return `EntityModel<OrderResponse>` so that the response contains both order data and links such as `self`, `orders`, or `payment`.

`EntityModel` helps fulfill a key idea of REST: a response should provide links so clients can discover related resources and next steps. Clients read the content to know the current state of the resource, then read the link relations to know where they can navigate next.

In the `SPRING_HATEOAS` module, `EntityModel` is one of the core tools for organizing resources and building hypermedia-driven REST APIs. This lesson explains the structure of `EntityModel`, how to create and add links, how to return the model from a controller, how to use an assembler, how it is represented as HAL JSON, and how to test the contract.

After this lesson, you will be able to:

- Explain the role of `EntityModel<T>` and its two main parts: content and links.
- Distinguish between `EntityModel`, `RepresentationModel`, `CollectionModel`, and `PagedModel`.
- Create an `EntityModel` using factory methods and attach links with Spring HATEOAS.
- Integrate `EntityModel` into controllers and assemblers.
- Understand how a HAL JSON response is generated from `EntityModel`.
- Test both the data and the links of a representation.

## What problem does EntityModel solve?

A typical controller can return a DTO:

```java
public record OrderResponse(Long id, String description, String status) {}
```

This response contains the order data, yet clients may still need to know URLs in advance to view details, return to the list, or perform the next business step. If URLs change, clients that manually construct URLs may have to be updated.

Spring HATEOAS lets you wrap a DTO with `EntityModel` and add links with explicit relations:

```java
EntityModel<OrderResponse> model = EntityModel.of(order,
    linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
    linkTo(methodOn(OrderController.class).all()).withRel("orders"));
```

When serialized as HAL, the response contains the order data alongside a `_links` object. Clients can look up the `self` relation to re-access the resource and `orders` to navigate to the collection. Clients use the URIs provided by the server instead of constructing URIs from a path template.

`EntityModel` does not determine business logic or access permissions on its own. The application decides which links should appear, while the server still must check authentication, authorization, and business conditions upon receiving a request.

## Structure of EntityModel

`EntityModel<T>` represents a single resource. It has two conceptual parts:

1. **Content:** the data object of type `T`, usually a DTO or projection that the API wants to expose.
2. **Links:** the collection of links describing the current resource and related resources or transitions.

For example, with `EntityModel<OrderResponse>`:

```text
EntityModel<OrderResponse>
├── content
│   ├── id: 42
│   ├── description: "Mechanical keyboard"
│   └── status: "PENDING_PAYMENT"
└── links
    ├── self      -> /orders/42
    └── orders    -> /orders
```

The generic type `T` indicates the type of the wrapped object. Therefore, `EntityModel<OrderResponse>` represents content of type `OrderResponse`; `EntityModel<CustomerResponse>` represents content of type `CustomerResponse`. Using generics allows the compiler to check types and makes the controller signature clearly express the shape of the returned data.

`EntityModel` inherits the ability to hold links from `RepresentationModel`. You can create a model with content and then add one or more `Link` instances. Common methods include:

- `EntityModel.of(content)` creates a model with content.
- `EntityModel.of(content, links...)` creates a model with content and initial links.
- `add(link)` adds a link after the model is created.
- `getContent()` accesses the content in Java.
- `getLinks()` accesses the link collection in Java.

An `EntityModel` object is a representation model in the web layer. It is not a JPA entity and does not replace entities in the persistence layer.

## How does EntityModel differ from other models?

Spring HATEOAS provides multiple model types to express different resource shapes:

| Model type | Used for | Example |
| --- | --- | --- |
| `RepresentationModel<TSelf>` | Base class for a custom representation with links; `TSelf` is the concrete model type | `OrderModel extends RepresentationModel<OrderModel>` |
| `EntityModel<T>` | A single content object along with links | One order and its links |
| `CollectionModel<T>` | A collection of models or elements along with collection links | A list of orders |
| `PagedModel<T>` | A collection with pagination information | A page of search results |

### When to use EntityModel?

Use `EntityModel<T>` when the response represents a single resource and you want to attach links to that object without defining a new model class. This is a convenient choice for simple DTOs or projections.

Example:

```java
EntityModel<OrderResponse> orderModel = EntityModel.of(orderResponse)
    .add(linkTo(methodOn(OrderController.class)
        .one(orderResponse.id())).withSelfRel());
```

### When to use RepresentationModel?

Use `RepresentationModel` when you want to define a custom representation class with additional properties beyond a simple content object, or when you want explicit control over the representation structure. Its generic parameter is the concrete model type (self type), not the wrapped content type as in `EntityModel<T>`.

```java
public class OrderSummaryModel extends RepresentationModel<OrderSummaryModel> {

    private final Long id;
    private final String status;
    private final int itemCount;

    public OrderSummaryModel(Long id, String status, int itemCount) {
        this.id = id;
        this.status = status;
        this.itemCount = itemCount;
    }

    public Long getId() { return id; }
    public String getStatus() { return status; }
    public int getItemCount() { return itemCount; }
}
```

This class defines its own properties and can still receive links via `add(...)`. The generic parameter in `RepresentationModel<OrderSummaryModel>` specifies the model type returned by fluent operations.

### When to use CollectionModel or PagedModel?

You should not wrap an entire list inside an `EntityModel<List<OrderResponse>>` just because the response has multiple elements. `EntityModel` represents a single content object. For collections, use `CollectionModel` or `PagedModel`:

```java
CollectionModel<EntityModel<OrderResponse>> orders =
    CollectionModel.of(orderModels,
        linkTo(methodOn(OrderController.class).all()).withSelfRel());
```

`CollectionModel` can contain collection-level links, while each `EntityModel` inside the collection has its own item-level links. `PagedModel` is suitable when you need to represent pagination metadata along with links such as `first`, `prev`, `self`, `next`, and `last`.

## Creating EntityModel with factory methods

Spring HATEOAS provides the static factory `EntityModel.of(...)`. The simplest way is to pass the content:

```java
OrderResponse order = new OrderResponse(42L, "Mechanical keyboard", "PENDING_PAYMENT");

EntityModel<OrderResponse> model = EntityModel.of(order);
```

The model now wraps the content but has no links yet. You can add a link using `add`:

```java
model.add(linkTo(methodOn(OrderController.class)
    .one(order.id())).withSelfRel());
```

Or create the model with links right from the start:

```java
EntityModel<OrderResponse> model = EntityModel.of(order,
    linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
    linkTo(methodOn(OrderController.class).all()).withRel("orders"));
```

In this example:

- `linkTo(...)` starts building a link based on the controller mapping.
- `methodOn(...)` creates a proxy invocation so Spring HATEOAS can determine the method mapping and URI parameters.
- `withSelfRel()` attaches the standard `self` relation.
- `withRel("orders")` attaches a relation named `orders`.

`methodOn` does not send an HTTP request and does not execute the controller method's business logic like a real API call. It provides method information so the link builder can infer the mapping.

## Building links for EntityModel

Links are what make `EntityModel` a navigable representation. A link typically has a target URI and a relation describing the meaning of that link.

### Self link

A self link points to the current resource itself:

```java
Link selfLink = linkTo(methodOn(OrderController.class)
    .one(order.id())).withSelfRel();
```

An item should generally have a `self` link so clients can re-access the resource. The URI is generated from the mapping and method arguments, so when the controller changes its mapping, the link builder reflects the new mapping.

### Links to collections or related resources

An item can link to a collection or related resources:

```java
Link ordersLink = linkTo(methodOn(OrderController.class)
    .all()).withRel("orders");

Link customerLink = linkTo(methodOn(CustomerController.class)
    .one(order.customerId())).withRel("customer");
```

Relation names should have clear semantics and remain stable. For API-specific relations, use a consistent convention and document it. Clients should select links by relation rather than relying on link ordering in JSON.

### Links based on business state

Not every action is available for every resource. For example, an order in the `PENDING_PAYMENT` state might provide a payment link, whereas a `PAID` order should no longer expose that link.

```java
EntityModel<OrderResponse> toModel(OrderResponse order) {
    EntityModel<OrderResponse> model = EntityModel.of(order,
        linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
        linkTo(methodOn(OrderController.class).all()).withRel("orders"));

    if (order.status().equals("PENDING_PAYMENT")) {
        model.add(linkTo(methodOn(PaymentController.class)
            .pay(order.id())).withRel("payment"));
    }

    return model;
}
```

This snippet illustrates how to expose links based on state. In a real application, use enums or domain rules instead of arbitrary status strings, while also considering user permissions and other conditions. An absent link helps clients understand that an action is not advertised in the current context, but it does not replace server-side authorization and state checks when handling requests.

### Links with query parameters

For endpoints with query parameters, Spring HATEOAS supports building URIs from the method mapping and corresponding arguments. For example, if a controller has `search(String status, int page)`, you can pass the values when using `methodOn`:

```java
linkTo(methodOn(OrderController.class)
    .search("PAID", 0)).withRel("paid-orders");
```

The method signature and mapping annotations determine which parameters belong to the path, query, or request. Do not manually concatenate URL strings from user input, as this can break encoding or URI structure.

## Integrating EntityModel into a controller

A controller can return `EntityModel<T>` directly. Spring MVC handles the return value and Spring HATEOAS helps serialize the model into a hypermedia representation according to the negotiated media type.

Example of an order controller:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

interface OrderService {
    Optional<OrderResponse> findById(Long id);
    List<OrderResponse> findAll();
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    EntityModel<OrderResponse> one(@PathVariable Long id) {
        OrderResponse order = orderService.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }

    @GetMapping
    CollectionModel<EntityModel<OrderResponse>> all() {
        List<EntityModel<OrderResponse>> items = orderService.findAll().stream()
            .map(order -> EntityModel.of(order,
                linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel()))
            .toList();

        return CollectionModel.of(items,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
    }
}
```

The example assumes `OrderService.findById` returns `Optional<OrderResponse>`, `findAll` returns a list, and the `OrderResponse` DTO has an `id()` method. The detail endpoint returns `EntityModel<OrderResponse>`; the collection endpoint returns `CollectionModel<EntityModel<OrderResponse>>`. Each item has a self link, while the collection has its own self link.

To use Spring HATEOAS in Spring Boot, add the `spring-boot-starter-hateoas` dependency matching your project's Spring Boot version. The starter integrates HATEOAS components and supports configuring representation conversion. When a client sends `Accept: application/hal+json`, the application can return a HAL JSON representation.

## Using RepresentationModelAssembler to create EntityModel

If multiple endpoints return the same resource type, duplicating link creation in controllers becomes hard to maintain. `RepresentationModelAssembler<T, D>` provides a centralized place to convert a source object into a representation model.

Example:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler
        implements RepresentationModelAssembler<OrderResponse, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(OrderResponse order) {
        return EntityModel.of(order,
            linkTo(methodOn(OrderController.class).one(order.id())).withSelfRel(),
            linkTo(methodOn(OrderController.class).all()).withRel("orders"));
    }
}
```

Controller using the assembler:

```java
private final OrderModelAssembler assembler;

@GetMapping("/{id}")
EntityModel<OrderResponse> one(@PathVariable Long id) {
    OrderResponse order = orderService.findById(id)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    return assembler.toModel(order);
}
```

An assembler helps:

- Keep `self` and relation generation consistent across endpoints.
- Separate representation-building logic from request-handling logic in the controller.
- Easily add links based on state, permissions, or resource relationships.
- Reuse conversion logic for items in collections and other responses.

The assembler should focus on converting a source object into a model. Critical business rules such as whether payment is allowed still need to be determined by the domain/service and re-verified when the action is executed.

## EntityModel serialized as HAL JSON

When Spring HATEOAS serializes an `EntityModel<OrderResponse>` as HAL, the content is placed in the main data body and the links are placed under `_links`.

Conceptual example response for `GET /orders/42`:

```json
{
  "id": 42,
  "description": "Mechanical keyboard",
  "status": "PENDING_PAYMENT",
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

In HAL:

- Content properties are serialized as properties of the resource object.
- `_links` contains links keyed by relation.
- `href` is the target URI that the client can follow.
- `self` typically identifies the URI of the current resource.

Clients can negotiate media types via the `Accept` header. For HAL JSON, the media type is `application/hal+json`. Do not assume every endpoint returns HAL if the application has not configured or does not support that media type.

If multiple links share the same relation, HAL can represent either a single link object or an array of link objects depending on the count. Clients should follow the media type structure instead of assuming a relation always holds a single `href` string.

## Choosing the right content to wrap

`EntityModel<T>` can wrap many kinds of Java objects, but the returned content is part of the API contract. Therefore, choose the data type intentionally.

### Prefer DTOs or projections for public APIs

Do not wrap JPA entities directly and return them to clients by default. Persistence entities can contain:

- Bidirectional relationships that cause serialization loops.
- Internal properties that should not be exposed.
- Lazy associations that cause serialization to trigger unexpected queries.
- Structures coupled to the database schema.
- Sensitive data or information intended only for internal business logic.

Instead, create a DTO or projection containing only the fields the API needs to expose, then wrap the DTO with `EntityModel`:

```java
public record OrderResponse(Long id, String description, String status) {}

EntityModel<OrderResponse> model = EntityModel.of(orderResponse, selfLink);
```

DTOs decouple the HTTP contract from the storage model and allow internal entities to evolve without unexpected changes to the response.

### When additional representation-level properties are needed

If a representation needs aggregated properties that do not fit neatly into a single content DTO, consider creating a custom class that extends `RepresentationModel`. This is useful when the response structure needs explicit control, or when presenting multiple meaningful groups of information.

Avoid creating many wrapper classes just to add one or two links. For a simple content object and standard links, `EntityModel` is usually sufficient.

## Testing EntityModel and the HAL contract

Tests for a controller returning `EntityModel` should verify both content and links. Checking only `200 OK` is not enough because the response could be missing `self` or a relation that clients depend on.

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
    void orderResponseContainsContentAndLinks() throws Exception {
        mockMvc.perform(get("/orders/{id}", 42)
                .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$.id").value(42))
            .andExpect(jsonPath("$._links.self.href").exists())
            .andExpect(jsonPath("$._links.orders.href").exists());
    }
}
```

This test assumes an order with ID 42 is prepared in the test environment and the controller uses HAL. You can extend tests to verify:

1. The content has the exact published properties and exposes no internal fields.
2. `self.href` points to the right item.
3. The `orders` relation points to the appropriate collection.
4. Business links appear or are absent accurately based on state.
5. Requests asking for an unsupported media type receive a response matching the content negotiation configuration.
6. Non-existent IDs return `404 Not Found`.
7. Unauthorized users cannot access a resource simply by changing the ID.

For an assembler, you can write unit tests that call `toModel(...)` and verify the content and generated relations. Controller-level tests are still needed to verify actual HAL serialization.

## Common mistakes

**Confusing EntityModel with JPA Entity.** `EntityModel` is a representation and link wrapper in the web layer. A JPA entity belongs to the persistence layer and has a different lifecycle, relationships, and purpose.

**Adding content while forgetting links.** The model may serialize data properly yet fail to support navigation if required links are missing. Identify the relations clients need and add them to the model.

**Using EntityModel to wrap an entire collection.** `EntityModel<List<T>>` does not clearly express collection semantics. Use `CollectionModel` or `PagedModel` for collections.

**Letting controllers build links via URL strings.** Manual string concatenation is error-prone and couples code to path structures. Use `linkTo`, `methodOn`, or an assembler to build links from mappings.

**Treating links as access permissions.** A link only advertises a control in the response. The server must still validate permissions and business rules on every request.

**Returning persistence entities directly.** This can expose internal data or cause serialization errors. Prefer DTOs/projections aligned with the API contract.

**Testing only status codes.** A hypermedia contract includes content, media type, and relations. Tests should verify the parts clients rely on.

## Conclusion

`EntityModel<T>` is Spring HATEOAS's wrapper for a single content object paired with hypermedia links. It allows controllers to return a resource that carries both data and navigability. `RepresentationModel` is suited for building custom models, while `CollectionModel` and `PagedModel` serve collections and paginated results.

In a Spring application, choose an appropriate DTO as the content, use `linkTo` and `methodOn` or `RepresentationModelAssembler` to create links, and return `EntityModel` from the controller. When testing, verify data, media type, and key relations. Organizing APIs this way helps clients discover resources through a hypermedia contract and reduces coupling to internal URL structures.
