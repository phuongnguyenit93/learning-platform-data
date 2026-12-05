# WebFluxLinkBuilder in Spring HATEOAS

When building REST APIs with Spring WebFlux, hypermedia link creation must also fit WebFlux's asynchronous processing model. **WebFluxLinkBuilder** is Spring HATEOAS's tool for creating URIs from reactive controller mappings. Unlike the builder for Spring MVC, link creation operations in WebFlux return **`Mono<Link>`**, so they need to be composed into the reactive chain handling the request.

This approach allows controllers to return `Mono<EntityModel<T>>` or `Mono<CollectionModel<T>>` once all links have been created. Application code does not need to block threads waiting for links to complete; instead, it composes publishers using `map`, `flatMap`, `zip`, or appropriate Reactor operators.

## 1. What is WebFluxLinkBuilder?

Spring HATEOAS provides two builders corresponding to the two common web models:

| Builder | Platform | Link Creation Result |
|---|---|---|
| `WebMvcLinkBuilder` | Spring MVC, Servlet | Synchronous `Link` |
| `WebFluxLinkBuilder` | Spring WebFlux, reactive | `Mono<Link>` |

With WebFlux, URIs are built based on the controller mapping and the current request context. Because resolving request information takes place in a reactive environment, Spring HATEOAS returns a publisher containing the Link rather than returning the Link directly.

Commonly used components:

- `linkTo(...)`: starts building a link from a controller mapping.
- `methodOn(...)`: references the controller method and its parameters.
- `withSelfRel()`: completes the link with the `self` relation.
- `withRel(...)`: completes the link with the specified relation.

When using WebFlux, import the static methods from the reactive package:

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;
~~~

Example:

~~~java
Mono<Link> selfLink = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel();
~~~

The variable `selfLink` has type `Mono<Link>`. It emits a Link once the framework finishes resolving the mapping and request context.

## 2. Configuring dependencies for a WebFlux application

With Spring Boot, reactive applications typically use the WebFlux starter and the Spring HATEOAS starter:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
~~~

Let Spring Boot dependency management manage compatible library versions. Do not arbitrarily mix MVC and WebFlux configurations in the same application; identify which web stack the application uses and choose the corresponding builder.

WebFlux controllers still use familiar annotations such as `@RestController`, `@GetMapping`, `@PathVariable`, and `@RequestParam`. The difference lies in the return type and how results are handled: typically `Mono<T>` for zero or one result, and `Flux<T>` for a stream of multiple elements.

## 3. Creating a self link in a reactive controller

Suppose a service that looks up an order returns `Mono<Order>`. The controller can convert the order into a DTO, create a self link, and wrap both in an `EntityModel`.

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderMapper mapper;

    public OrderController(
            OrderService orderService,
            OrderMapper mapper) {
        this.orderService = orderService;
        this.mapper = mapper;
    }

    @GetMapping("/{orderId}")
    public Mono<EntityModel<OrderDto>> one(
            @PathVariable Long orderId) {

        return orderService.findById(orderId)
            .flatMap(order -> {
                OrderDto dto = mapper.toDto(order);

                return linkTo(
                    methodOn(OrderController.class).one(orderId)
                )
                    .withSelfRel()
                    .map(self -> EntityModel.of(dto, self));
            });
    }
}
~~~

The processing flow proceeds as follows:

1. `orderService.findById(orderId)` returns `Mono<Order>`.
2. `flatMap` receives the Order when the publisher emits data.
3. The mapper converts the Order into a DTO.
4. `linkTo(methodOn(...))` creates a `Mono<Link>` publisher.
5. `map` transforms the Link into an `EntityModel<OrderDto>`.
6. The controller returns the publisher to WebFlux so the framework sends the response when the data is ready.

Use `flatMap` at the step that combines with the link builder because the link creation operation also returns a publisher. Use `map` to synchronously transform an already available value into another value, such as a Link into an EntityModel.

## 4. Creating links with path variables and query parameters

Referencing controller methods works similarly to Spring MVC: pass values corresponding to the method's parameters.

Example item detail endpoint:

~~~java
@GetMapping("/{orderId}/items/{itemId}")
public Mono<OrderItemDto> item(
        @PathVariable Long orderId,
        @PathVariable Long itemId) {
    return itemService.findById(orderId, itemId)
        .map(itemMapper::toDto);
}
~~~

Creating a link to the item:

~~~java
Mono<Link> itemLink = linkTo(
    methodOn(OrderItemController.class).item(orderId, itemId)
).withSelfRel();
~~~

For a search endpoint with a query parameter:

~~~java
@GetMapping("/search")
public Flux<OrderDto> search(
        @RequestParam(required = false) String status) {
    return orderService.search(status)
        .map(mapper::toDto);
}
~~~

Creating a link to a specific query:

~~~java
Mono<Link> paidOrders = linkTo(
    methodOn(OrderController.class).search("PAID")
).withRel("search");
~~~

The link is generated from the mapping and the parameter values passed in. If you need to advertise a general search template so clients can supply multiple parameters themselves, use a URI template; a link to a specific query does not replace a template link.

## 5. Combining multiple links with Mono.zip

A representation may need multiple links, such as `self`, a link to the collection, and links to related resources. Because each builder call returns `Mono<Link>`, you can combine publishers using `Mono.zip`.

~~~java
Mono<Link> selfLink = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();

Mono<Link> itemsLink = linkTo(
    methodOn(OrderItemController.class).all(order.getId())
).withRel("https://api.example.com/rels/order-items");

return Mono.zip(selfLink, itemsLink)
    .map(links -> EntityModel.of(
        orderDto,
        links.getT1(),
        links.getT2()
    ));
~~~

`Mono.zip` waits for the component publishers to emit values and then combines them into a tuple. `getT1()` and `getT2()` retrieve the two created Links. If one publisher errors, the error propagates down the reactive chain.

This approach fits well when links can be generated independently. It avoids nesting multiple `flatMap` calls just to wait for each link to complete.

If there is an optional link—for example, an order only has a payment once paid—you need to handle empty publishers explicitly. `Mono.zip` does not emit a tuple if one source completes without emitting a value.

~~~java
Mono<Link> selfLink = linkTo(
    methodOn(OrderController.class).one(order.getId())
).withSelfRel();

Mono<Link> paymentLink = order.getPaymentId() == null
    ? Mono.empty()
    : linkTo(methodOn(PaymentController.class)
        .one(order.getPaymentId()))
        .withRel("https://api.example.com/rels/payment");

return selfLink.flatMap(self ->
    paymentLink
        .map(payment -> EntityModel.of(orderDto, self, payment))
        .defaultIfEmpty(EntityModel.of(orderDto, self))
);
~~~

In this example, `selfLink` must always be present. `paymentLink` only emits a Link when a payment ID exists. `defaultIfEmpty` creates a representation without the payment link when the optional publisher completes empty.

## 6. Creating collection links from Flux

WebFlux services commonly return `Flux<Order>` when querying multiple orders. Each element can be converted into an `EntityModel`, then collected into a `CollectionModel`.

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@GetMapping
public Mono<CollectionModel<EntityModel<OrderDto>>> all() {

    Flux<Order> orders = orderService.findAll();

    return orders
        .concatMap(order -> assembler.toModel(order))
        .collectList()
        .flatMap(models ->
            linkTo(methodOn(OrderController.class).all())
                .withSelfRel()
                .map(self -> CollectionModel.of(models, self))
        );
}
~~~

This example assumes `assembler.toModel(order)` returns `Mono<EntityModel<OrderDto>>`.

- `concatMap` converts each Order into a representation asynchronously while preserving source element order.
- `collectList` gathers the representations into a `List`.
- The collection's self link is created asynchronously.
- `CollectionModel.of(...)` wraps the list together with the collection link.

You can use `flatMap` if emission order does not matter. When list order must be preserved, `concatMap` or `flatMapSequential` is more appropriate.

For large datasets, avoid collecting an infinite stream or unbounded set into `collectList`. Use pagination or limit results so response sizes remain controllable.

## 7. Organizing a reactive assembler

To keep controllers cleaner, you can create an assembler with a method returning `Mono<EntityModel<OrderDto>>`. This method is responsible for mapping data and building the required links.

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class OrderReactiveAssembler {

    private final OrderMapper mapper;

    public OrderReactiveAssembler(OrderMapper mapper) {
        this.mapper = mapper;
    }

    public Mono<EntityModel<OrderDto>> toModel(Order order) {
        OrderDto dto = mapper.toDto(order);

        Mono<Link> self = linkTo(
            methodOn(OrderController.class).one(order.getId())
        ).withSelfRel();

        Mono<Link> collection = linkTo(
            methodOn(OrderController.class).all()
        ).withRel(IanaLinkRelations.COLLECTION);

        return Mono.zip(self, collection)
            .map(links -> EntityModel.of(
                dto,
                links.getT1(),
                links.getT2()
            ));
    }
}
~~~

The controller simply calls the assembler in the reactive chain:

~~~java
@GetMapping("/{orderId}")
public Mono<EntityModel<OrderDto>> one(@PathVariable Long orderId) {
    return orderService.findById(orderId)
        .flatMap(assembler::toModel);
}
~~~

An assembler does not execute business logic on behalf of the service. It receives already-retrieved data, converts it into a DTO, and creates the hypermedia representation. The service remains responsible for querying, checking state, and applying business rules.

If you need to standardize multiple assemblers, you can define an internal interface with a method returning a `Mono` of a specific representation type, such as `Mono<EntityModel<OrderDto>>`. Regardless of how it is organized, the return type should stay reactive and avoid blocking threads.

## 8. Request context in the reactive chain

Creating links in WebFlux may require information from the current request, such as scheme, host, port, context path, and the mapping being handled. WebFlux carries the request context via Reactor Context.

Therefore, create links inside the reactive chain tied to the request:

~~~java
return orderService.findById(orderId)
    .flatMap(order ->
        linkTo(methodOn(OrderController.class).one(orderId))
            .withSelfRel()
            .map(link -> EntityModel.of(mapper.toDto(order), link))
    );
~~~

Avoid creating links by calling the builder in code detached from the request context and storing the publisher for reuse elsewhere. A Link that depends on the current request should not be cached as a shared value across all requests, because the host or context path may differ.

In background tasks without a WebFlux request, there is no request context for the builder to infer the current host. If a URI is needed in a background task, use an explicitly configured base URI or a request-independent URI generation mechanism.

## 9. Do not block or manually subscribe in controllers

A major mistake is calling `block()` to obtain a Link synchronously:

~~~java
// Avoid: blocks the thread handling the reactive request.
Link link = linkTo(
    methodOn(OrderController.class).one(orderId)
).withSelfRel().block();
~~~

`block()` defeats asynchronous benefits, can block event-loop threads, and causes bottlenecks under load. You should also avoid calling `subscribe()` inside a controller to launch work manually and return a response before the work finishes.

Instead, return the publisher and compose steps with Reactor:

| Purpose | Common Operator |
|---|---|
| Transform a synchronous value | `map` |
| Transform into another Mono/Flux | `flatMap` |
| Combine multiple independent Monos | `Mono.zip` |
| Process each element asynchronously in order | `concatMap` |
| Collect a finite Flux into a list | `collectList` |
| Provide a fallback value when a Mono is empty | `defaultIfEmpty` |

When the builder encounters an error, the error publisher propagates the error through the reactive chain. Handle errors at the appropriate layer using WebFlux exception handling mechanisms or Reactor operators like `onErrorResume` when there is a clear fallback policy.

## 10. Distinguishing WebFluxLinkBuilder from WebMvcLinkBuilder

The two builders should not be used interchangeably just because both create Links.

| Criterion | WebMvcLinkBuilder | WebFluxLinkBuilder |
|---|---|---|
| Stack | Spring MVC | Spring WebFlux |
| Processing model | Servlet, synchronous | Reactive, asynchronous |
| Link creation result | `Link` | `Mono<Link>` |
| Composition in controller | Attached directly to model | Uses `map`, `flatMap`, `zip` |
| Request context | Servlet request context | Reactor Context and WebFlux request context |

If a controller returns `Mono` or `Flux` in a WebFlux application, prefer `WebFluxLinkBuilder`. Using the MVC builder in a reactive controller may fail to use the proper request context and loses the benefits of asynchronous link creation.

## 11. HAL serialization in WebFlux

Once the reactive chain finishes building `EntityModel` or `CollectionModel`, Spring HATEOAS serializes the model into the selected hypermedia format. With HAL JSON, links reside under `_links`.

Example response:

~~~json
{
  "id": 42,
  "status": "PAID",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/orders/42"
    },
    "collection": {
      "href": "https://api.example.com/orders"
    }
  }
}
~~~

Clients request HAL with the header:

~~~http
Accept: application/hal+json
~~~

WebFluxLinkBuilder only creates Links; serializing representations into HAL is handled by Spring's hypermedia configuration and message writers. If the application uses custom codecs or message writer configurations, ensure hypermedia media types are supported.

## 12. Testing links with WebTestClient

In WebFlux applications, `WebTestClient` is the right choice for testing reactive endpoints. You can assert status, media type, DTO data, and HAL links in a single request.

~~~java
webTestClient.get()
    .uri("/orders/42")
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectHeader()
        .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
    .expectBody()
    .jsonPath("$.id").isEqualTo(42)
    .jsonPath("$._links.self.href").exists()
    .jsonPath("$._links.collection.href").exists();
~~~

Additional cases worth covering:

- The self link points to the right mapping and ID.
- Links to other controllers are generated with the right URIs.
- Query parameters are included in the URI with the right values.
- Action links only appear when business state permits.
- Empty publishers are handled properly when a resource is not found.
- Errors during link creation or data retrieval are converted into error responses according to the contract.
- Collections preserve element order if ordering is part of the requirement.
- Links reflect the right host and context path when the application runs behind a reverse proxy.

When testing links that depend on request context, test through actual WebFlux requests with WebTestClient rather than merely instantiating the builder in a unit test without request context.

## 13. Common mistakes when creating links with WebFlux

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using WebMvcLinkBuilder in a reactive controller | Fails to use the reactive request model properly | Use WebFluxLinkBuilder |
| Treating the builder result as a direct Link | Type mismatch and unable to compose publishers | Handle `Mono<Link>` |
| Calling `block()` during a request | Blocks the event loop and hurts scalability | Use `map`, `flatMap`, `zip` |
| Calling `subscribe()` inside a controller | Response may complete before link creation finishes | Return the publisher from the controller |
| Using `Mono.zip` with an optional empty publisher | Tuple is never emitted | Handle optional publishers with `defaultIfEmpty` or a separate branch |
| Using `flatMap` when order must be preserved | Results may be emitted out of source order | Use `concatMap` or `flatMapSequential` |
| Creating links outside request context | Cannot determine the right host or context path | Create links inside the request's reactive chain |
| Caching request-dependent links | Links may contain another request's host or path | Cache only request-independent data |

## 14. Workflow for implementing WebFlux links

When creating links for a Spring WebFlux application, follow this sequence:

1. Identify the target controller and method with a clear mapping.
2. Use `WebFluxLinkBuilder.methodOn(...)` to reference the method and its parameters.
3. Use `linkTo(...)` with `withSelfRel()` or `withRel(...)` to create `Mono<Link>`.
4. Combine the link publisher with data using `map`, `flatMap`, or `Mono.zip`.
5. Wrap the DTO and links in `EntityModel` or `CollectionModel`.
6. For `Flux`, transform each element and collect bounded results or use pagination.
7. Keep link creation inside the request's reactive context; avoid `block()` and `subscribe()` in controllers.
8. Test hypermedia responses with `WebTestClient`, covering links, media types, and business branches.

WebFluxLinkBuilder brings link creation into the asynchronous model of Spring WebFlux. By treating each link as a `Mono<Link>` and composing it with Reactor operators, controllers can return complete hypermedia representations without blocking the event loop. This ensures self, collection, and related resource links are generated consistently from controller mappings and the current request context.
