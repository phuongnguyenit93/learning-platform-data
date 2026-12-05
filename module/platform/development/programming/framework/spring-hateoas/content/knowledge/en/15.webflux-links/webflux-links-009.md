# Differences between MVC and WebFlux

Spring HATEOAS supports creating hypermedia links for both Spring MVC and Spring WebFlux. Both stacks can share representation types such as `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel`, but how links are built and how results are composed into controllers differ. With Spring MVC, applications typically use `WebMvcLinkBuilder` to create synchronous `Link` instances. With Spring WebFlux, applications use `WebFluxLinkBuilder`, which returns `Mono<Link>` so mapping resolution and link creation fit into the reactive flow.

The key rule to remember is to choose the builder matching the stack your controller runs on. Do not use `WebMvcLinkBuilder` in WebFlux just because both sides share the `@GetMapping` annotation; likewise, do not use `WebFluxLinkBuilder` in MVC. The rest of this lesson explains these differences and how to organize assemblers so hypermedia responses behave properly in each processing model.

## 1. Spring MVC and Spring WebFlux are two different processing models

Spring MVC is a web framework built on the Servlet API. A request is typically processed imperatively: the handler calls a service, receives a result, and returns a response. Applications can use synchronous types such as DTOs, `ResponseEntity<T>`, and `List<T>`.

Spring WebFlux is a reactive web framework built on Reactive Streams and Reactor. Handlers typically return `Mono<T>` for zero or one element, or `Flux<T>` for a sequence of multiple elements. The pipeline can perform non-blocking I/O when underlying components also support non-blocking execution.

| Aspect | Spring MVC | Spring WebFlux |
| --- | --- | --- |
| Processing model | Imperative, typically synchronous | Reactive, asynchronous and non-blocking when the full pipeline supports it |
| Underlying web API | Servlet API | Reactive Streams, Reactor, and WebFlux runtime |
| Common result types | DTO, `ResponseEntity<T>`, `List<T>` | `Mono<T>`, `Flux<T>`, optionally wrapping `ResponseEntity<T>` |
| Web testing tool | `MockMvc` | `WebTestClient` |
| Spring HATEOAS link builder | `WebMvcLinkBuilder` | `WebFluxLinkBuilder` |
| Link creation result | Direct `Link` | `Mono<Link>` |

WebFlux is commonly deployed on Netty, though it can also run on a compatible Servlet container. MVC typically runs on a Servlet container. The critical distinction is the processing model and APIs used, not just the server name.

Spring MVC also supports certain asynchronous return types, including reactive types in specific scenarios. That does not turn an MVC application into WebFlux. Determine which stack the application actually configures and uses.

## 2. Two link builders in Spring HATEOAS

Spring HATEOAS provides a dedicated builder for each stack:

| Stack | Builder | Package |
| --- | --- | --- |
| Spring MVC | `WebMvcLinkBuilder` | `org.springframework.hateoas.server.mvc` |
| Spring WebFlux | `WebFluxLinkBuilder` | `org.springframework.hateoas.server.reactive` |

For MVC, common static imports are:

```java
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;
```

For WebFlux:

```java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;
```

Both builders allow referencing controller and handler mappings via `linkTo(...)` and `methodOn(...)`. The difference appears in how mappings are resolved and in the return type. MVC creates a synchronous `Link`; WebFlux creates a `Mono<Link>` so it can be composed into a reactive pipeline.

## 3. Creating links in Spring MVC

Example MVC controller returning a synchronous object:

```java
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    Order get(@PathVariable UUID id) {
        return orderService.getRequired(id);
    }
}
```

An MVC assembler can build `EntityModel` and its links directly within the call:

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    return EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId())).withSelfRel());
}
```

`linkTo(methodOn(...))` references the `one(...)` handler to build a URI from its mapping. `withSelfRel()` attaches the `self` relation. The result is an `EntityModel<OrderRepresentation>` that the controller can return directly.

In MVC, calling `toModel(...)` returns the model immediately. The controller can call synchronous services, transform data, and return the response without wrapping each step in `Mono` or `Flux`.

## 4. Creating links in Spring WebFlux

WebFlux controllers typically return reactive types. For example, a service returns `Mono<Order>`:

```java
import java.util.UUID;

import reactor.core.publisher.Mono;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    Mono<Order> one(@PathVariable UUID id) {
        return orderService.findById(id);
    }
}
```

With WebFlux, the link builder returns `Mono<Link>`. We call `toMono()` and continue processing with Reactor operators:

```java
import org.springframework.hateoas.EntityModel;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

Mono<EntityModel<OrderRepresentation>> toModel(Order order) {
    return linkTo(methodOn(OrderController.class)
            .one(order.getId()))
            .withSelfRel()
            .toMono()
            .map(selfLink -> EntityModel.of(
                    OrderRepresentation.from(order), selfLink));
}
```

`toMono()` provides a `Mono<Link>`. `map(...)` turns the created link into an `EntityModel`. The entire process stays a reactive pipeline; there is no need to block a thread waiting for the link.

The controller can combine the service and assembler using `flatMap(...)`:

```java
@GetMapping("/{id}")
Mono<EntityModel<OrderRepresentation>> one(@PathVariable UUID id) {
    return orderService.findById(id)
            .flatMap(orderAssembler::toModel);
}
```

`flatMap(...)` fits because `orderAssembler.toModel(...)` returns `Mono<EntityModel<...>>`. Using `map(...)` in this case would produce `Mono<Mono<EntityModel<...>>>`, an unwanted nested reactive type.

## 5. Combining multiple links in WebFlux

A representation may require multiple links, such as `self`, `customer`, and `items`. Each link built with `WebFluxLinkBuilder` returns a `Mono<Link>`. You can combine them using `Mono.zip(...)`:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

Mono<EntityModel<OrderRepresentation>> toModel(Order order) {
    Mono<Link> self = linkTo(methodOn(OrderController.class)
            .one(order.getId()))
            .withSelfRel()
            .toMono();

    Mono<Link> customer = linkTo(methodOn(CustomerController.class)
            .one(order.getCustomerId()))
            .withRel("customer")
            .toMono();

    Mono<Link> items = linkTo(methodOn(OrderItemController.class)
            .allForOrder(order.getId()))
            .withRel("items")
            .toMono();

    return Mono.zip(self, customer, items)
            .map(links -> EntityModel.of(
                    OrderRepresentation.from(order),
                    links.getT1(), links.getT2(), links.getT3()));
}
```

`Mono.zip(...)` waits for the link results to emit and creates the model with three links. The example assumes `CustomerController.one(...)` and `OrderItemController.allForOrder(...)` are WebFlux handlers with corresponding mappings. If a publisher completes empty without emitting a value, `zip` can also complete without building a model; choose an appropriate handling approach if omitting a link is a valid scenario.

Never call `.block()` to retrieve each link and then proceed to build the model. Blocking defeats the reactive pipeline and can cause deadlocks or thread exhaustion in an event-loop environment.

## 6. Handling collections with Flux and CollectionModel

A WebFlux service may return `Flux<Order>`. To build a hypermedia collection, convert each item through the assembler, collect the models, and add collection-level links:

```java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@GetMapping
Mono<CollectionModel<EntityModel<OrderRepresentation>>> all() {
    Mono<java.util.List<EntityModel<OrderRepresentation>>> content =
            orderService.findAll()
                    .flatMap(orderAssembler::toModel)
                    .collectList();

    Mono<Link> self = linkTo(methodOn(OrderController.class)
            .all())
            .withSelfRel()
            .toMono();

    return Mono.zip(content, self)
            .map(result -> CollectionModel.of(
                    result.getT1(), result.getT2()));
}
```

In this example, `Flux<Order>` is transformed into `Flux<EntityModel<OrderRepresentation>>` via `flatMap(...)`, then `collectList()` gathers the elements into a `Mono<List<...>>`. The collection-level self link is also a `Mono<Link>`. `Mono.zip(...)` combines both results into a `CollectionModel`.

For very large collections, `collectList()` can hold every element in memory. Use pagination or limit results according to business rules. With WebFlux and reactive Spring Data, you can design APIs around `Flux`, `Slice`, or suitable cursor mechanisms; do not turn an unbounded stream into a giant list just to create a representation.

## 7. MVC and WebFlux: same representations, different assembly

Spring HATEOAS representation types can be used in both stacks. For example, `EntityModel<OrderRepresentation>` does not change simply because the controller is MVC or WebFlux. The primary differences lie in how links are built and the return types exposed by assemblers and controllers.

| Component | MVC | WebFlux |
| --- | --- | --- |
| Single-resource assembler | `EntityModel<T>` | `Mono<EntityModel<T>>` |
| Link creation | `Link` | `Mono<Link>` |
| Result composition | Direct call, build model | `map`, `flatMap`, `zip` |
| Collection | `CollectionModel<T>` | Typically `Mono<CollectionModel<T>>` after collecting stream |
| Controller | Returns model or `ResponseEntity` | Returns `Mono<Model>`, `Flux<T>`, or reactive response |
| Testing | `MockMvc` | `WebTestClient` |

This is a common organizational convention, not a strict rule forcing every handler into one exact return type. For instance, MVC can return `ResponseEntity<RepresentationModel<?>>`, and WebFlux can return `Mono<ResponseEntity<...>>` depending on HTTP needs.

## 8. Do not mix the two link builders

The builders have similar names and purposes, yet they bind to different mapping infrastructures:

- `WebMvcLinkBuilder` works with Spring MVC mappings.
- `WebFluxLinkBuilder` works with Spring WebFlux mappings and provides a reactive API.

Using a builder from the wrong stack can prevent resolving handler mappings or fail to build links with the proper request context. Check imports in assemblers, especially when an IDE auto-imports a similarly named class from the other package.

In applications that have both MVC and WebFlux dependencies, determine the actual web application type Spring Boot initializes. Do not infer the stack solely from having both starters on the classpath. Choose the builder based on the controller runtime serving the requests.

## 9. Blocking I/O in WebFlux

WebFlux only delivers non-blocking benefits when the entire processing path avoids blocking event-loop threads. If a controller returns `Mono` yet internally calls a synchronous JPA repository or performs blocking I/O directly, requests can still block the event loop.

With WebFlux, prefer reactive clients and data access APIs, such as WebClient and reactive database drivers when appropriate. If a blocking library must be integrated, isolate those operations onto a dedicated scheduler instead of running directly on the event loop. Never use `.block()` inside a handler or assembler just to convert a `Mono<Link>` into a synchronous `Link`.

## 10. Testing MVC and WebFlux

With MVC, `MockMvc` can verify links serialized in HAL:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .accept("application/hal+json"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.self.href").exists());
```

With WebFlux, use `WebTestClient`:

```java
webTestClient.get()
        .uri("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$._links.self.href").exists();
```

WebFlux tests can run with an application context or bind directly to controllers/routers depending on test setup. Ensure HAL encoders/decoders and required beans are configured like the application. The example uses `MediaTypes.HAL_JSON` to avoid mistyping media types; import:

```java
import org.springframework.hateoas.MediaTypes;
```

Beyond checking that links exist, verify:

- `href` accurately reflects controller mappings and path variables.
- Relations `self`, `customer`, and `items` have consistent names and semantics.
- Collection-level links are distinct from per-item links.
- WebFlux assemblers return reactive results without blocking.
- Filters, sorting, and page numbers are preserved in pagination links when supported by the endpoint.
- Responses use the exact media type requested by the client.
- Missing resources and unauthorized access cases are handled properly.

## 11. Common mistakes

**Using `WebMvcLinkBuilder` in WebFlux:** both stacks have separate builders. Use `WebFluxLinkBuilder` for WebFlux controllers.

**Forgetting to call `toMono()`:** the WebFlux builder returns an intermediate builder with a step to convert to `Mono<Link>`. Bring the publisher into the pipeline before constructing representations.

**Using `map` instead of `flatMap`:** when a conversion function returns `Mono<Model>`, use `flatMap` to avoid producing `Mono<Mono<Model>>`.

**Calling `.block()` to obtain links:** this operation blocks the pipeline and can cause issues on the event loop. Compose publishers with `map`, `flatMap`, or `zip`.

**Assuming returning `Mono` guarantees non-blocking execution:** blocking services or drivers can still block threads. Choose reactive I/O or isolate blocking portions.

**Confusing representation types between stacks:** `EntityModel`, `CollectionModel`, and `PagedModel` can be shared; the main difference is how links are built and how results are wrapped in reactive types.

## 12. Selection and implementation checklist

- Identify whether the controller runs on Spring MVC or Spring WebFlux.
- Use `WebMvcLinkBuilder` for MVC; use `WebFluxLinkBuilder` for WebFlux.
- MVC builds `Link` synchronously; WebFlux calls `toMono()` and composes `Mono<Link>` into the pipeline.
- Use `flatMap` when an assembler returns a reactive type; use `map` for synchronous conversions.
- Combine multiple reactive links with `Mono.zip(...)` when needed.
- Never call `.block()` inside a reactive request pipeline.
- Share appropriate HATEOAS representations such as `EntityModel` and `CollectionModel`.
- Verify relations, URIs, context paths, and media types in responses.
- Use `MockMvc` for MVC and `WebTestClient` for WebFlux.
- Avoid direct blocking I/O on the WebFlux event loop.

Spring HATEOAS keeps the same goal of exposing resources and hypermedia relations in both MVC and WebFlux. By choosing the right link builder and composing results according to the stack's processing model, an application can produce consistent representations while preserving MVC's synchronous simplicity or WebFlux's reactive execution.
