# Controllers Returning Representations

## Objectives

After this lesson, you will be able to build Spring MVC controllers that return Spring HATEOAS representation models, choose the right return type for single resources, collections, and paginated data, combine `ResponseEntity` when status/header control is needed, and test HAL responses via MockMvc.

## 1. Controllers as the point that exposes representations over HTTP

In Spring HATEOAS, a controller receives an HTTP request, calls a service to execute business logic, and returns a representation containing data along with hypermedia links. Spring MVC is responsible for writing the returned object to the HTTP response via the configured message converters.

A typical processing flow:

```mermaid
flowchart LR
    A[HTTP request] --> B[Spring MVC controller]
    B --> C[Application service]
    C --> D[Domain object]
    D --> E[Representation assembler]
    E --> F[RepresentationModel]
    F --> G[HTTP message converter]
    G --> H[HAL response]
```

The controller does not need to construct JSON strings manually. It returns a Java type describing the representation; Spring HATEOAS and the message converter convert that type into the negotiated hypermedia format.

Example HAL response for an order:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "collection": {
      "href": "/orders"
    }
  }
}
```

The data fields describe the order; `_links` provides the URIs that the client can follow. This is the representation the controller exposes to the client, not the required persistence entity structure of the application.

## 2. Using @RestController to return response bodies

In Spring MVC, `@RestController` is an annotation combining `@Controller` and `@ResponseBody`. Thus, the return value from a controller method is written to the response body through Spring MVC's conversion mechanism.

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public OrderModel getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

This is an abridged snippet of the controller; constructor injection and dependencies are presented in full in the detailed endpoint examples below.

If using a standard `@Controller`, you can place `@ResponseBody` on individual methods or at the class level so Spring treats the return value as a response body. Without `@ResponseBody`, a String return value might be interpreted as a view name rather than response content.

For REST APIs using Spring HATEOAS, `@RestController` is usually the simplest and clearest choice. Controllers return types such as `RepresentationModel`, `EntityModel`, `CollectionModel`, or `PagedModel`; the message converter serializes them according to the selected media type.

## 3. Choosing representation types for each endpoint

Spring HATEOAS provides several common model types:

| Return type | When to use | Example |
|---|---|---|
| `RepresentationModel<T>` | Base model with links | DTO extending RepresentationModel |
| `EntityModel<T>` | Wrap a single object with links | A single order |
| `CollectionModel<T>` | Wrap a collection with collection-level links | List of orders |
| `PagedModel<T>` | Wrap a page of data, metadata, and pagination links | Search results page |
| `ResponseEntity<T>` | Need control over status and headers beyond the body | Creating a resource returning 201 and Location |

You can directly return a class extending `RepresentationModel`, or wrap data using `EntityModel`. For example:

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.hateoas.RepresentationModel;
import org.springframework.hateoas.server.core.Relation;

@Relation(value = "order", collectionRelation = "orders")
public class OrderModel extends RepresentationModel<OrderModel> {

    private final UUID id;
    private final String status;
    private final BigDecimal total;

    public OrderModel(UUID id, String status, BigDecimal total) {
        this.id = id;
        this.status = status;
        this.total = total;
    }

    public UUID getId() {
        return id;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotal() {
        return total;
    }
}
```

With this class, the controller can return `OrderModel` directly. Both data and links reside in the same representation model.

If using a DTO that does not extend `RepresentationModel`, you can wrap it with `EntityModel<OrderView>`:

```java
EntityModel<OrderView> model = EntityModel.of(
        orderView,
        orderSelfLink
);
```

Choose a consistent approach aligned with how your project organizes assemblers. What matters is that the controller returns a representation model that Spring HATEOAS can process, rather than concatenating JSON manually or letting persistence entities dictate the public contract.

## 4. Separating representation conversion into an assembler

An assembler enables multiple endpoints to reuse the same rules for mapping domain objects to representations. The controller only coordinates the service and the assembler.

Example assembler for an order:

```java
@Component
public class OrderModelAssembler
        implements RepresentationModelAssembler<Order, OrderModel> {

    @Override
    public OrderModel toModel(Order order) {
        OrderModel model = new OrderModel(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        model.add(linkTo(methodOn(OrderController.class)
                .getOrder(order.getId())).withSelfRel());

        model.add(linkTo(methodOn(OrderController.class)
                .getOrders()).withRel("collection"));

        return model;
    }

    @Override
    public CollectionModel<OrderModel> toCollectionModel(
            Iterable<? extends Order> orders) {

        CollectionModel<OrderModel> collection =
                RepresentationModelAssembler.super
                        .toCollectionModel(orders);

        collection.add(linkTo(methodOn(OrderController.class)
                .getOrders()).withSelfRel());

        return collection;
    }
}
```

Key imports:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

The `toModel(...)` method converts an order into an `OrderModel` and adds links. `toCollectionModel(...)` uses the default implementation to convert each item, then adds a self link at the collection level.

An assembler should not become a place for executing business logic. Authorization checks, state mutations, or data queries belong in the service/domain layer. The assembler focuses on the public data fields and hypermedia relations to expose.

## 5. Controller returning a representation for a single resource

Once the assembler is ready, the detail endpoint can return `OrderModel`:

```java
@RestController
@RequestMapping(
        value = "/orders",
        produces = MediaTypes.HAL_JSON_VALUE
)
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping("/{id}")
    public OrderModel getOrder(@PathVariable UUID id) {
        Order order = orderService.getRequired(id);
        return assembler.toModel(order);
    }
}
```

The controller performs three steps:

1. Receives the ID from the path variable.
2. Calls the service to fetch the domain object according to business rules.
3. Uses the assembler to build the representation and returns it.

`produces = MediaTypes.HAL_JSON_VALUE` restricts the response format of the mapping. The client must send `Accept: application/hal+json` to request HAL. If the application supports multiple formats, you can declare multiple media types or leave content negotiation to global configuration.

There is no need to invoke Jackson directly in the controller. Spring MVC selects the appropriate message converter and serializes `OrderModel` into HAL, including both data and links.

## 6. Controller returning a collection

A collection endpoint should return `CollectionModel<T>` instead of a plain `List<T>` when the API needs collection-level hypermedia.

```java
@GetMapping
public CollectionModel<OrderModel> getOrders() {
    List<Order> orders = orderService.findAll();

    return assembler.toCollectionModel(orders);
}
```

With the assembler from the previous section, the HAL response may look like:

```json
{
  "_embedded": {
    "orders": [
      {
        "id": "order-42",
        "status": "PENDING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "/orders/order-42"
          },
          "collection": {
            "href": "/orders"
          }
        }
      }
    ]
  },
  "_links": {
    "self": {
      "href": "/orders"
    }
  }
}
```

The relation name inside `_embedded` depends on the relation metadata of the model type, such as `@Relation(value = "order", collectionRelation = "orders")`. Declare the relation explicitly if clients depend on that name.

If the endpoint returns an empty collection, provide a fallback type when needed so the serializer can determine the collection relation:

```java
return CollectionModel.empty(OrderModel.class)
        .add(linkTo(methodOn(OrderController.class)
                .getOrders()).withSelfRel());
```

Do not return `List<Order>` directly if the contract requires collection-level links or stable embedded relations. Collection models allow the API to express both items and collection-level navigation capabilities.

## 7. Controller returning paginated data

For large collections, the controller should accept `Pageable`, the service returns `Page<T>`, and then `PagedResourcesAssembler` converts it to `PagedModel<T>`.

```java
@GetMapping("/search")
public PagedModel<OrderModel> searchOrders(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {

    Page<Order> page = orderService.findOrders(pageable);

    return pagedAssembler.toModel(page, assembler);
}
```

The HAL response may include:

- `_embedded` containing the items of the current page.
- `_links.first`, `_links.prev`, `_links.self`, `_links.next`, `_links.last` when applicable.
- `page.size`, `page.totalElements`, `page.totalPages`, and `page.number`.

`PagedResourcesAssembler` handles applying the assembler to each element and generating pagination links based on the current request. Clients should follow the href returned by the server rather than incrementing page numbers manually, because links may contain filters, sorting, or other parameters.

If the controller needs to expose filters, pass them into the service query and verify that navigation links preserve those filters. Do not manually construct pagination links in the controller when an appropriate assembler mechanism already exists.

## 8. Using ResponseEntity when HTTP response control is needed

Returning a representation model directly is sufficient when the default status is 200 and no custom headers are required. When you need to return a specific status or header, wrap the representation in `ResponseEntity<T>`.

Example creating a new order:

```java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<OrderModel> createOrder(
        @Valid @RequestBody CreateOrderRequest request) {

    Order created = orderService.create(request);
    OrderModel model = assembler.toModel(created);

    URI location = URI.create(
            model.getRequiredLink(IanaLinkRelations.SELF).getHref()
    );

    return ResponseEntity.created(location).body(model);
}
```

The response has status `201 Created`, a `Location` header pointing to the new resource, and a body containing the representation of the newly created order.

Example updating and returning 200:

```java
@PutMapping("/{id}")
public ResponseEntity<OrderModel> updateOrder(
        @PathVariable UUID id,
        @Valid @RequestBody UpdateOrderRequest request) {

    Order updated = orderService.update(id, request);
    return ResponseEntity.ok(assembler.toModel(updated));
}
```

If a delete endpoint does not need to return a representation, it can return `ResponseEntity.noContent().build()` to represent `204 No Content`. If the API wants clients to continue exploring after the operation, consider returning an appropriate representation according to the contract.

Commonly used imports:

```java
import java.net.URI;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
```

`ResponseEntity` only controls status, headers, and body. The body content should still be a representation model built with an assembler.

## 9. Content negotiation determines response format

A controller can return the same Java type while producing different response media types depending on the request and configuration.

Example client requesting HAL:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

Server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
```

If the endpoint only supports HAL but the client requests XML, Spring MVC typically returns `406 Not Acceptable`. If the request body is sent with the wrong media type compared to `consumes`, the server may return `415 Unsupported Media Type`.

When an endpoint supports HAL-FORMS, you can additionally declare `MediaTypes.HAL_FORMS_JSON_VALUE` in `produces`. When a client sends `Accept: application/prs.hal-forms+json`, the corresponding converter can serialize affordances into `_templates`.

Distinguish between:

- `Accept`: the response format the client wants to receive.
- `Content-Type`: the format of the request body sent by the client.
- `produces`: media types the endpoint can return.
- `consumes`: media types the endpoint can accept.

## 10. Handling non-existent resources and request errors

The controller should let the service or business layer determine whether a resource exists. If not found, the service can throw a domain exception or appropriate exception; `@ControllerAdvice` maps that error to an HTTP status and body per the API contract.

For example:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                exception.getMessage()
        );

        problem.setTitle("Order not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

The example uses Spring Framework's `ProblemDetail` to represent errors. If the API has its own hypermedia error format, configure and test it following the same content negotiation principles. Do not return a successful representation with empty data just to avoid an error status.

Validation errors from `@Valid` should also be mapped consistently, usually as 400. Clients need clear enough information to fix the request without exposing stack traces or internal details.

## 11. Testing representation-returning controllers with MockMvc

MockMvc tests requests passing through Spring MVC, the controller, the assembler, and the message converter without starting a real HTTP server.

Testing an item endpoint:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$.id").value(orderId.toString()))
    .andExpect(jsonPath("$._links.self.href")
            .value(endsWith("/orders/" + orderId)));
```

Testing a collection:

```java
mockMvc.perform(get("/orders")
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._embedded.orders").isArray())
    .andExpect(jsonPath("$._links.self.href").exists())
    .andExpect(jsonPath("$._embedded.orders[0]._links.self.href")
            .exists());
```

Testing resource creation:

```java
mockMvc.perform(post("/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaTypes.HAL_JSON)
        .content("""
            {
              "customerId": "customer-7",
              "note": "Deliver after 5 PM"
            }
            """))
    .andExpect(status().isCreated())
    .andExpect(header().exists(HttpHeaders.LOCATION))
    .andExpect(jsonPath("$._links.self.href").exists());
```

These tests assume the controller, service, and fixtures are configured in the test context. For `@WebMvcTest` slice tests, you need to import the assembler and mock controller dependencies if they are not part of the slice.

You should also verify:

1. The endpoint returns 200 and the correct media type when the client requests HAL.
2. An empty collection still serializes the expected relation per the contract.
3. Paginated endpoints return accurate metadata and navigation links.
4. Creation endpoints return 201, with Location and the self link pointing to the same resource.
5. Clients requesting an unsupported media type receive 406.
6. Request bodies with an unsupported media type receive 415.
7. Non-existent resources return 404.
8. Invalid request validation returns the error status and body matching the contract.

## 12. Common pitfalls

**Returning JPA entities directly from controllers.** Entities may contain persistence relationships, lazy proxies, or internal fields. Use DTOs and representation models to control exposed data.

**Returning a plain List in an endpoint that requires hypermedia.** Clients will not receive collection-level links or embedded relations. Use `CollectionModel` and an assembler.

**Serializing JSON manually in the controller.** This bypasses content negotiation and message converters. Return Java representation types for Spring MVC to handle.

**Adding links repetitively in every controller.** Responses easily end up with inconsistent relations. Use an assembler or appropriate processor to centralize the logic.

**Using ResponseEntity whose body is not a representation.** The status and headers may be correct, but the client lacks hypermedia links. Put a representation model in the body.

**Forgetting Location when creating a resource.** Clients must guess the URI of the new resource. Return 201 along with Location and a self link.

**Declaring produces without a matching converter.** Content negotiation may fail or the response may lack the expected structure. Check Spring HATEOAS configuration and test over HTTP.

**Assuming links replace validation or authorization.** Clients can send requests directly. The server must enforce permissions and business rules on every endpoint.

## 13. Design principles

- Use `@RestController` so controllers return response bodies via Spring MVC's mechanism.
- Return `RepresentationModel`, `EntityModel`, `CollectionModel`, or `PagedModel` depending on the resource type.
- Use assemblers to map domain objects into representations and links.
- Use `ResponseEntity<T>` when control over status or headers is needed.
- Return 201 and Location when creating a new resource.
- Use `PagedResourcesAssembler` for `Page<T>` and navigation links.
- Let message converters handle serialization and content negotiation.
- Use DTOs to restrict exposed data.
- Test status, media type, body, links, and headers using MockMvc.

## Conclusion

Spring MVC controllers can directly return Spring HATEOAS representation models; message converters serialize the models into HAL or the negotiated hypermedia format. Use a single-item model for individual resources, `CollectionModel` for collections, and `PagedModel` for paginated data. When specific status codes or headers are required, wrap the representation in `ResponseEntity`. Separate mapping into assemblers, keep business logic in services, and test HTTP responses via MockMvc to protect the hypermedia contract.

## References

- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [Spring HATEOAS Reference – Spring MVC integration](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.mvc)
- [Spring Framework Reference – @RestController](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann.html)
- [Spring Framework Reference – ResponseEntity](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-methods/responseentity.html)
