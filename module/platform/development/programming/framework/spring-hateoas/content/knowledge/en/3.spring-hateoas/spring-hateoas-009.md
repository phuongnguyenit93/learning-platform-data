# Response Building Flow

In a REST API using Spring HATEOAS, building a response is the process of transforming business data into a resource representation containing content and hypermedia links. A client receiving that representation can read the data, identify the current resource via the `self` link, find related resources, and discover operations advertised by the server.

A hypermedia response is typically built through this flow: the controller receives the request, the service fetches data and applies business rules, the assembler converts the domain object into a representation, the link builder adds links, and the controller returns the representation for Spring to serialize into a format such as HAL JSON. Separating these steps keeps representations consistent across endpoints and makes testing the API contract easier.

## Overall Processing Flow

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller receives parameters]
    B --> C[Service fetches data and checks business rules]
    C --> D[Assembler converts Domain to Representation]
    D --> E[Link builder adds self, related, and action links]
    E --> F[Controller returns RepresentationModel]
    F --> G[HTTP message converter serializes]
    G --> H[HAL JSON response]
    H --> I[Client reads data and navigates by rel]
```

| Step | Component | Responsibility |
|---|---|---|
| 1 | Controller | Receives request, reads path variables and query parameters, and invokes service |
| 2 | Service | Retrieves data, applies business rules and access permissions |
| 3 | Assembler | Converts domain objects into API representations |
| 4 | Link builder | Builds `self`, links to related resources, and action links |
| 5 | Controller | Returns `EntityModel`, `CollectionModel`, or `PagedModel` |
| 6 | Message converter | Serializes the representation according to the negotiated media type |

The controller is responsible for HTTP orchestration. The service decides which data and actions are valid according to business rules. The assembler defines how that data appears in the API. The link builder generates URLs from Spring MVC mappings so links track actual endpoints.

## 1. Defining the Representation to Return

Before building links, determine the data structure clients need. A domain object such as `Order` often contains details intended for persistence and internal processing. The API may only need to expose the order ID, status, and total amount, so it should be converted into a DTO rather than serializing the entity directly.

Spring HATEOAS provides several commonly used model types:

| Model Type | When to Use | How It Is Represented |
|---|---|---|
| `RepresentationModel<T>` | Want to define a custom representation class capable of carrying links | DTO class extending `RepresentationModel` |
| `EntityModel<T>` | Return a single content object together with links | Wraps a DTO or data object |
| `CollectionModel<T>` | Return a collection of resources | Wraps a collection of representations together with collection-level links |
| `PagedModel<T>` | Return paginated results | Wraps page content, page metadata, and navigation links |

For example, an order response exposes only the fields clients need:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total
) {}
```

`OrderResponse` is the resource's content. Hypermedia links are attached to an outer model, such as `EntityModel<OrderResponse>`. This separation keeps the DTO focused on data while the HATEOAS model handles navigation.

If a representation has a complex structure or needs helper methods for link creation, you can create a dedicated class extending `RepresentationModel`. For simple responses, `EntityModel` is usually sufficient.

## 2. Building Links from Controller Mappings

Spring HATEOAS provides `WebMvcLinkBuilder` to build links from controller methods. Two commonly used methods are:

- `linkTo(...)`: creates a builder from a controller or controller method.
- `methodOn(...)`: creates a reference to a controller method so the builder can read the mapping and path parameters.

Example creating a link to the endpoint for viewing a single order:

```java
linkTo(methodOn(OrderController.class).one(orderId)).withSelfRel();
```

`withSelfRel()` sets the `self` relation for the link pointing to the current resource itself. To create custom relations, use `withRel("orders")`, `withRel("customer")`, or a relation name matching the business semantics.

Links should be created from mappings rather than manual URL string concatenation. When routes change, creating links from controller methods keeps links updated with the mapping. Clients should also look up links by relation (`rel`) and treat `href` as a server-supplied target.

## 3. Using an Assembler to Convert Data into a Response

`RepresentationModelAssembler<T, D>` standardizes converting a domain object of type `T` into a representation of type `D`. For an order, the assembler can build the `OrderResponse` content and attach the `self` link, the collection link, and a cancel link if the state permits.

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public EntityModel<OrderResponse> toModel(Order order) {
        var id = order.getId();

        EntityModel<OrderResponse> model = EntityModel.of(
                new OrderResponse(
                        id,
                        order.getStatus().name(),
                        order.getTotal()
                ),
                linkTo(methodOn(OrderController.class).one(id)).withSelfRel(),
                linkTo(methodOn(OrderController.class).all()).withRel("orders")
        );

        if (order.canBeCancelled()) {
            model.add(linkTo(methodOn(OrderController.class).cancel(id))
                    .withRel("cancel"));
        }

        return model;
    }
}
```

In this example, `Order`, `OrderStatus`, and the service methods are the application's domain types. `canBeCancelled()` represents the business rule determining whether the order can be cancelled. The assembler adds the `cancel` link when this condition is true, allowing clients to recognize the action advertised for the resource.

The assembler can be reused in the detail endpoint, list endpoint, or other workflows needing an order representation. If multiple response types have different link rules, split assemblers by representation or context rather than packing all conditions into an oversized class.

## 4. Returning Representations from the Controller

The controller receives the service and assembler via dependency injection. The detail endpoint returns an `EntityModel`; the list endpoint returns a `CollectionModel`.

```java
import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public EntityModel<OrderResponse> one(@PathVariable UUID id) {
        Order order = service.findRequired(id);
        return assembler.toModel(order);
    }

    @GetMapping
    public CollectionModel<EntityModel<OrderResponse>> all() {
        List<EntityModel<OrderResponse>> orders = service.findAll().stream()
                .map(assembler::toModel)
                .collect(Collectors.toList());

        return CollectionModel.of(
                orders,
                linkTo(methodOn(OrderController.class).all()).withSelfRel()
        );
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(@PathVariable UUID id) {
        service.cancel(id);
        return ResponseEntity.noContent().build();
    }
}
```

In the detail endpoint, the controller retrieves the order from the service and delegates representation building to the assembler. In the list endpoint, each order is converted through the same assembler, and the collection is wrapped in a `CollectionModel` with a collection-level `self` link.

The `cancel` endpoint performs the business operation. The presence of a `cancel` link in a prior response does not replace authentication and state checks in this endpoint. Data may change after the client reads a response; the service must still reject the operation if conditions are no longer valid.

## 5. Building Responses for Paginated Data

For large lists, responses should include page metadata and links to other pages. Spring HATEOAS integrates with Spring Data via `PagedResourcesAssembler` to convert `Page<T>` into `PagedModel<D>` using a representation assembler.

```java
@GetMapping
public PagedModel<EntityModel<OrderResponse>> all(
        Pageable pageable,
        PagedResourcesAssembler<Order> pages
) {
    Page<Order> result = service.findAll(pageable);
    return pages.toModel(result, assembler);
}
```

This snippet replaces the unpaginated list endpoint from the previous example. The `Page`, `Pageable`, and `PagedResourcesAssembler` types come from Spring Data. The assembler creates navigation links matching the current page, enabling clients to follow `next` or `prev` rather than computing page parameters themselves.

When filters or sorting are applied, ensure next-page links preserve the query context. Clients should follow server-provided URLs so those parameters are not lost.

## 6. Choosing a Media Type and Producing HAL Responses

A representation model is an object structure inside the application. The media type determines how that structure is serialized over HTTP. HAL is commonly used with Spring HATEOAS; clients can request it with a header:

```http
GET /api/orders/7a8f HTTP/1.1
Accept: application/hal+json
```

Illustrative HAL response:

```json
{
  "id": "7a8f",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/api/orders/7a8f"
    },
    "orders": {
      "href": "/api/orders"
    },
    "cancel": {
      "href": "/api/orders/7a8f/cancel"
    }
  }
}
```

In HAL, `_links` contains links keyed by relation. Collection responses typically place items inside `_embedded`; the exact structure depends on the collection relation and hypermedia configuration. Spring Boot together with `spring-boot-starter-hateoas` usually auto-configures hypermedia support for the application. With manual Spring MVC configuration, HAL support can be enabled via `@EnableHypermediaSupport(type = HypermediaType.HAL)`.

Basic HAL communicates relations and link targets. A `cancel` link alone does not fully describe the HTTP method, content type, or request fields. If clients need to discover forms or input fields for an operation, attach affordances to links and use an affordance-capable media type such as HAL-FORMS. Both server and client must agree on that format.

## 7. Testing Responses and Hypermedia Contracts

Testing HATEOAS responses requires verifying both data and links. Checking only the HTTP status or the `id` field is insufficient, because clients may rely on the `self` relation, collection links, or available actions.

Example with MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/api/orders/{id}", pendingOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").exists())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.orders.href").exists())
    .andExpect(jsonPath("$._links.cancel.href").exists());
```

For an order that is no longer eligible for cancellation, tests should verify that the `cancel` link does not appear:

```java
mockMvc.perform(get("/api/orders/{id}", deliveredOrderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._links.cancel").doesNotExist());
```

These tests protect state-dependent representation rules. Additional tests can be added for collections and pagination to confirm `self`, `next`, `prev`, and filter or sort parameters are preserved accurately.

### Testing Contract Evolvability

When an API changes internal paths, clients using HATEOAS can continue functioning if link relations and their semantics remain stable. For example, the detail endpoint could move from `/api/orders/{id}` to `/api/v2/orders/{id}`; the new response still advertises `self` and `cancel` with their corresponding `href`s.

Therefore, contract tests should focus on what clients need to understand:

- The `self` relation always points to the current resource.
- The `orders` relation leads to the order collection.
- The `cancel` relation appears only when the operation is advertised as available.
- Link relations retain their meaning across route changes.
- Media types and content structure are maintained according to the published contract.

Avoid writing tests that force every URL to remain unchanged if the contract's goal is to allow the server to reorganize routes. You can check that `href` is a valid URI and targets the right endpoint in the test configuration; what matters to the client is finding the right `rel` and following the `href` received.

## Common Mistakes When Building Responses

| Issue | Consequence | How to Handle |
|---|---|---|
| Manual URL string concatenation | Links easily break when mappings change | Use `linkTo(methodOn(...))` |
| Returning JPA entities directly | May leak internal fields, trigger circular references, or hit lazy loading issues | Convert to a DTO and `EntityModel` |
| Adding only `self` | Clients struggle to discover related resources and actions | Add relations with clear business meaning |
| Always adding every action link | Clients see operations invalid for the current state or permissions | Decide links based on business rules and current permissions |
| Checking only the response body | May miss defects in the navigation contract | Test `_links`, collections, and state variations as well |
| Assuming a HAL link describes the request | Clients do not know the HTTP method or input payload | Use affordances and a suitable media type when needed |

## Checklist for a HATEOAS Response

1. Define the DTO or representation clients need to read.
2. Fetch data and check permissions and state in the service.
3. Convert domain objects through an assembler.
4. Add `self`, collection links, and relevant business links.
5. Advertise action links only when operations match the current state and permissions.
6. Return `EntityModel`, `CollectionModel`, or `PagedModel` from the controller.
7. Negotiate the media type and verify the response serializes in the expected format.
8. Test data, link relations, and behavior as the API contract evolves.

## Conclusion

The response-building flow with Spring HATEOAS starts with business data, converts data into a representation, attaches links based on controller mappings, and returns the hypermedia model from the controller. `RepresentationModelAssembler` standardizes response construction; `EntityModel`, `CollectionModel`, and `PagedModel` cover single resources, collections, and pagination; HAL provides a format for clients to read content together with link relations. By testing both data and `rel` values, an application can change routes and expand API capabilities with a clearer navigation contract.
