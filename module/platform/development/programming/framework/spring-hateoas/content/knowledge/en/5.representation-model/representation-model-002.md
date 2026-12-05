# Model without content

## Objectives

After this lesson, you can explain the role of `RepresentationModel` when a response does not need to carry business data, create a representation containing only links, distinguish this model type from `EntityModel`, `CollectionModel`, and HTTP 204, and test the returned hypermedia structure.

## 1. When is a model without content needed?

An API typically returns resource data along with navigation links. For example, when reading an order, the client receives the order ID, status, and links to related resources.

However, some endpoints exist primarily to help clients discover where to go next. An endpoint might return a set of links to the primary resource, a list, or related sections without repeating business data. In that case, a hypermedia-only representation is sufficient.

Spring HATEOAS provides the `RepresentationModel` base class to represent a model that can carry links. When no domain payload is needed, you can use this model type directly or create a dedicated subclass. When serialized as HAL, the response may contain only the `_links` section.

For example:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42/navigation"
    },
    "order": {
      "href": "/orders/42"
    },
    "orders": {
      "href": "/orders"
    }
  }
}
```

The representation still has content at the HTTP level: it is a hypermedia document with links. The phrase "model without content" here means the model does not wrap a business object or domain data fields; it does not mean the response is completely empty.

## 2. Distinguishing RepresentationModel from other model types

Spring HATEOAS has several model types serving different needs:

| Model type | Primary data | Purpose |
|---|---|---|
| `RepresentationModel<T>` | Does not require a domain payload; focuses on links | Create a base hypermedia model or custom model |
| `EntityModel<T>` | A single object `T` with links | Represent a single resource |
| `CollectionModel<T>` | A collection of elements with links | Represent a collection |
| `PagedModel<T>` | Elements and page metadata | Represent a paginated collection |

Example of a resource with data:

```java
EntityModel<Order> orderModel = EntityModel.of(
        order,
        linkTo(methodOn(OrderController.class)
                .getOrder(order.getId())).withSelfRel()
);
```

Example of a collection with no elements:

```java
CollectionModel<EntityModel<Order>> emptyOrders =
        CollectionModel.empty();
emptyOrders.add(linkTo(methodOn(OrderController.class)
        .getOrders()).withSelfRel());
```

`CollectionModel.empty(...)` represents a collection that currently has no elements. It still carries collection semantics. A link-only `RepresentationModel` is more appropriate when the response's goal is to advertise navigation relations without representing a collection.

Do not choose a model type just because the current response has few fields. If the client needs to receive a resource with attributes such as an ID, status, or creation timestamp, use `EntityModel<T>` or a custom representation with data fields. Use a link-only model when the hypermedia relations themselves are the information to be returned.

## 3. Creating a link-only model

You can create a subclass of `RepresentationModel` to give a clear name to the response type. This class declares no domain data fields:

```java
import org.springframework.hateoas.RepresentationModel;

public class OrderNavigationModel
        extends RepresentationModel<OrderNavigationModel> {
}
```

The generic parameter is the type of the subclass itself. This declaration allows fluent methods of `RepresentationModel`, such as `add(...)`, to return the exact concrete model type.

An assembler is responsible for creating the links for the model:

```java
import java.util.UUID;

import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderNavigationAssembler {

    public OrderNavigationModel toModel(UUID id) {
        OrderNavigationModel model = new OrderNavigationModel();

        model.add(linkTo(methodOn(OrderController.class)
                .getNavigation(id)).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(id)).withRel("order"));

        model.add(linkTo(methodOn(OrderController.class)
                .getOrders()).withRel("orders"));

        return model;
    }
}
```

In the example, the model has three links:

- `self` points to the endpoint returning the navigation model.
- `order` points to the specific order resource.
- `orders` points to the order collection.

The `getNavigation`, `getOrder`, and `getOrders` methods are controller mappings. `methodOn` provides Spring HATEOAS with metadata about the target method to build URLs from mappings rather than manually concatenating path strings.

Importing `WebMvcLinkBuilder` in the example is only needed when using Spring MVC. For WebFlux applications, use the link builder API appropriate for the WebFlux stack.

## 4. Returning the model from a controller

A controller can return the navigation model as a normal response:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler orderModelAssembler;
    private final OrderNavigationAssembler navigationAssembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler orderModelAssembler,
            OrderNavigationAssembler navigationAssembler) {
        this.orderService = orderService;
        this.orderModelAssembler = orderModelAssembler;
        this.navigationAssembler = navigationAssembler;
    }

    @GetMapping("/{id}")
    public EntityModel<Order> getOrder(@PathVariable UUID id) {
        return orderModelAssembler.toModel(
                orderService.getRequired(id));
    }

    @GetMapping
    public CollectionModel<EntityModel<Order>> getOrders() {
        return orderModelAssembler.toCollectionModel(orderService.findAll());
    }

    @GetMapping(
        value = "/{id}/navigation",
        produces = MediaTypes.HAL_JSON_VALUE
    )
    public OrderNavigationModel getNavigation(@PathVariable UUID id) {
        orderService.getRequired(id);
        return navigationAssembler.toModel(id);
    }
}
```

The controller snippet illustrates separating the navigation endpoint from the endpoint that returns order data. The `getRequired(id)` call confirms the order exists before advertising links. In a real application, access permission checks must also be performed according to the endpoint's policy.

The main imports for the controller include:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
```

The abbreviated example assumes the application already has `OrderService`, `OrderModelAssembler`, and a method to create the collection model. In a real project, keep each endpoint focused on calling the corresponding service and assembler; do not put complex query logic into the model.

## 5. Representing with HAL

When an endpoint returns `OrderNavigationModel` and the client requests HAL, Spring HATEOAS serializes the links into the `_links` property.

A client can send:

```http
GET /orders/42/navigation HTTP/1.1
Accept: application/hal+json
```

Sample response:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
```

```json
{
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42/navigation"
    },
    "order": {
      "href": "https://api.example.com/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/orders"
    }
  }
}
```

The response has no `id`, `status`, or other order properties. The client uses relations to determine which link to follow. Standard relations like `self` describe common relationships; domain relations like `order` need stable semantics understood by clients.

For the response to be serialized in the proper format, a Spring Boot application typically adds the dependency:

```groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

Clients should send an appropriate `Accept` header, and the server needs message converter configuration for that media type. If an endpoint returns a model but the client requests an unsupported format, content negotiation can fail with HTTP 406.

## 6. How does a link-only model differ from HTTP 204?

These are two different HTTP contract choices.

| Case | Response | Meaning |
|---|---|---|
| Returning a link-only model | `200 OK` with a HAL representation | The server returns a hypermedia document for client navigation |
| Returning no representation | `204 No Content` | The request succeeded and the response has no body |

Example of an endpoint that only confirms an operation has completed and does not need to provide navigation info:

```java
@DeleteMapping("/{id}")
public ResponseEntity<Void> deleteOrder(@PathVariable UUID id) {
    orderService.delete(id);
    return ResponseEntity.noContent().build();
}
```

If the client needs to discover the next resources after an operation, you can return a representation containing links. If there is no data or links to return, `204 No Content` expresses the intent more clearly.

Do not return `204` and expect the client to read `_links` in the body. By HTTP semantics, a 204 response carries no response body.

## 7. Testing a model without content

Tests should verify that the response has the right media type, includes the expected relations, and does not accidentally include domain data in the payload.

Example with MockMvc:

```java
mockMvc.perform(get("/orders/{id}/navigation", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.order.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$.id").doesNotExist())
    .andExpect(jsonPath("$.status").doesNotExist());
```

Additional tests should cover these scenarios:

1. If the order does not exist, the endpoint returns an appropriate error code and does not create a navigation model for an invalid resource.
2. If the user lacks access permission, the server denies the request according to the security policy.
3. Links are generated from actual mappings and contain the correct resource identifier.
4. Relations that clients depend on remain stable when controllers or internal structures change.
5. The endpoint returns `204` with no body if the operation contract specifies no representation.

Testing relations and HTTP status codes helps verify the hypermedia contract. Do not only check that the response is valid JSON, because valid JSON can still be missing links that clients need.

## 8. Design principles

When using a model without content, keep several principles in mind:

- **Advertise only meaningful links:** each relation should lead to a resource or navigation step that the client can actually use.
- **Include a self link when appropriate:** if the model represents an endpoint that can be revisited, the `self` relation helps clients identify that representation itself.
- **Avoid unnecessary data duplication:** if clients need domain info, return a model with an appropriate payload instead of forcing clients to call an extra endpoint just for basic fields.
- **Keep relations stable:** renaming a relation can break client navigation logic.
- **Protect endpoints on the server:** omitting a link does not replace authentication, authorization, or business state checks on the target endpoint.

A link-only model is useful for navigation responses, entry points, or hypermedia metadata views. Using it intentionally helps the API return the exact information clients need and preserves a clear boundary between resource data and navigation capabilities.

## Conclusion

`RepresentationModel` is the foundation for creating hypermedia-enabled representations without wrapping a domain object. A subclass that declares no data fields can focus on relations such as `self`, `order`, and `orders`, which Spring HATEOAS then serializes into a HAL response containing only `_links`. Distinguish this navigation response from `EntityModel`, empty collections, and HTTP 204, and test relations, media types, and HTTP statuses as part of the API contract.
