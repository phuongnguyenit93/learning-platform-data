# Reactive controller links

In Spring WebFlux, controllers typically return `Mono<T>` or `Flux<T>` instead of a synchronous object. When combined with Spring HATEOAS, links must also be created in the reactive flow so as not to block the event loop and to preserve the current request context. Spring HATEOAS provides `WebFluxLinkBuilder` for this purpose. Unlike `WebMvcLinkBuilder`, the WebFlux API returns link results as `Mono<Link>` and provides `toMono()` to bring link creation into the pipeline.

For example, an endpoint reading an order returns `Mono<EntityModel<OrderDto>>`. The service reads the order from a reactive repository; the assembler creates the self link and the link to the line items collection; the controller combines these results and returns the model for WebFlux to serialize into HAL. The client receives both the data and the URIs to continue navigating.

## Why is the link builder in WebFlux reactive?

In Spring MVC, requests are processed using the Servlet model and `WebMvcLinkBuilder` can build URIs synchronously from controller mappings. WebFlux uses a reactive pipeline, typically running on an event loop and passing request context through Reactor Context. Resolving links may require information from the current request, so `WebFluxLinkBuilder` provides results asynchronously.

| Component | Spring MVC | Spring WebFlux |
| --- | --- | --- |
| Link builder | `WebMvcLinkBuilder` | `WebFluxLinkBuilder` |
| Link creation result type | Synchronous `Link` | `Mono<Link>` |
| How to integrate into processing | Call directly in synchronous flow | Use `toMono()` then compose with `map`, `flatMap`, `zip`, or an appropriate operator |
| Typical controller | Returns `EntityModel<T>` | Returns `Mono<EntityModel<T>>` or `Flux<...>` depending on the endpoint |

Do not use `WebMvcLinkBuilder` in a WebFlux controller just because the syntax looks similar. Use `WebFluxLinkBuilder` to create links within the reactive request context. Also do not call `block()` or `subscribe()` inside a controller to wait for links; doing so breaks how the framework coordinates subscriptions and can block the event loop.

## Declaring dependencies and enabling hypermedia

A reactive application using Spring Boot needs WebFlux and Spring HATEOAS. With Gradle Kotlin DSL, dependencies are typically declared as follows:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-webflux")
    implementation("org.springframework.boot:spring-boot-starter-hateoas")
}
```

Use versions managed by Spring Boot dependency management so Spring components remain compatible with each other. The application needs to run on the WebFlux stack; avoid accidentally pulling the Spring MVC starter onto the classpath unless you intend to switch the application to the Servlet model.

For Spring configurations where hypermedia needs to be enabled manually, you can declare HAL:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
```

This annotation registers hypermedia support matching the application type and selected format. In Spring Boot, check the auto-configuration of the version you are using before adding explicit configuration to avoid duplicate registration. Clients request HAL via `Accept: application/hal+json`; the response must have a `Content-Type` compatible with that media type.

## Using WebFluxLinkBuilder to create a self link

`WebFluxLinkBuilder` resides in the `org.springframework.hateoas.server.reactive` package. The common pattern is to describe a controller method with `methodOn(...)`, convert that invocation into a link with `linkTo(...)`, set the relation, and finish with `toMono()`:

```java
import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.reactive.WebFluxLinkBuilder;
import reactor.core.publisher.Mono;

Mono<Link> selfLink(UUID id) {
    return WebFluxLinkBuilder.linkTo(
            WebFluxLinkBuilder.methodOn(OrderController.class).one(id))
            .withSelfRel()
            .toMono();
}
```

`methodOn(OrderController.class).one(id)` describes the method that reads order details along with its routing parameter. `linkTo(...)` uses the controller's mapping to generate the URI. `withSelfRel()` sets the `self` relation; `toMono()` returns the link as a publisher so the pipeline can continue processing.

Link creation should occur within the active request pipeline. When `toMono()` is subscribed to by WebFlux, the builder can use the request's reactive context to construct a URI matching the current host, context path, and configuration. Do not obtain a `Mono<Link>` and call `block()` yourself on the request-handling thread.

## Building a reactive assembler for a resource

HATEOAS models like `EntityModel<T>` remain ordinary data objects. The reactive part lies in fetching the entity and creating links. The assembler can return `Mono<EntityModel<OrderDto>>` so the controller can compose it directly into the pipeline:

The response DTO can be a small record, separate from the domain entity:

```java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderDto(UUID id, String status, BigDecimal totalAmount) {
}
```

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.reactive.WebFluxLinkBuilder;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
class ReactiveOrderAssembler {

    Mono<EntityModel<OrderDto>> toModel(Order order) {
        OrderDto dto = new OrderDto(
                order.getId(),
                order.getStatus().name(),
                order.getTotalAmount());

        Mono<Link> self = WebFluxLinkBuilder.linkTo(
                WebFluxLinkBuilder.methodOn(OrderController.class)
                        .one(order.getId()))
                .withSelfRel()
                .toMono();

        Mono<Link> items = WebFluxLinkBuilder.linkTo(
                WebFluxLinkBuilder.methodOn(OrderItemController.class)
                        .allForOrder(order.getId()))
                .withRel("items")
                .toMono();

        return Mono.zip(self, items)
                .map(links -> EntityModel.of(dto, links.getT1(), links.getT2()));
    }
}
```

`OrderDto` is the response DTO; `Order` is the domain object. The example assumes `OrderController.one(UUID)` returns `Mono<EntityModel<OrderDto>>` and `OrderItemController.allForOrder(UUID)` is the line items collection endpoint. Two independent links are created concurrently using `Mono.zip`. Once both links are ready, the assembler builds an `EntityModel` containing the data and the two relations.

If there is only one link, `Mono.zip` is unnecessary; you can call `toMono().map(link -> EntityModel.of(dto, link))`. If one link depends on the result of another link, use `flatMap` to express the dependency order. Choose operators based on data relationships rather than nesting manual `subscribe()` calls.

## Combining the assembler with a reactive controller

Services in WebFlux usually return `Mono<Order>` for a single entity and `Flux<Order>` for a stream of multiple entities. The controller can compose those publishers with the assembler:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final ReactiveOrderAssembler assembler;

    OrderController(OrderService service, ReactiveOrderAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    Mono<EntityModel<OrderDto>> one(@PathVariable UUID id) {
        return service.findById(id)
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(HttpStatus.NOT_FOUND)))
                .flatMap(assembler::toModel);
    }
}
```

`switchIfEmpty` turns the order-not-found case into HTTP 404. `flatMap` invokes the assembler because `toModel` returns `Mono<EntityModel<OrderDto>>`. If `map(assembler::toModel)` were used instead, the result would become `Mono<Mono<EntityModel<...>>>`, which is a nested publisher and not the desired response type.

The controller returns the publisher so the framework subscribes and writes the response. It does not call `subscribe()` itself, nor does it wait for the result with `block()`. When the publisher completes, WebFlux serializes the model through the appropriate codec.

## Returning a collection from Flux

For a collection endpoint, each entity must be converted into a resource model. `concatMap` performs the reactive conversion in source order; then `collectList()` builds a list to wrap in `CollectionModel`:

```java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/order-catalog")
class OrderCollectionController {

    private final OrderService service;
    private final ReactiveOrderAssembler assembler;

    OrderCollectionController(OrderService service, ReactiveOrderAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    Mono<CollectionModel<EntityModel<OrderDto>>> all() {
        Mono<Link> self = linkTo(methodOn(OrderCollectionController.class).all())
                .withSelfRel()
                .toMono();

        Mono<java.util.List<EntityModel<OrderDto>>> orders = service.findAll()
                .concatMap(assembler::toModel)
                .collectList();

        return Mono.zip(orders, self)
                .map(result -> CollectionModel.of(result.getT1(), result.getT2()));
    }
}
```

`Flux<Order>` is transformed into `Flux<EntityModel<OrderDto>>` via `concatMap`, then collected into a `List` to create `CollectionModel`. The collection's self link is created as `Mono<Link>` and combined with the list using `Mono.zip`. If preserving source order is unnecessary and you want to allow multiple model-creation operations to run concurrently, consider `flatMap` or `flatMapSequential` with an appropriate concurrency limit.

`collectList()` stores the entire result in memory. For large collections, do not emit all data as a single HAL document; use pagination, size limits, or sub-endpoints to keep payload sizes under control. Being reactive does not automatically make an unbounded collection memory-safe.

## Using URIs and query parameters in reactive links

`WebFluxLinkBuilder` also creates links from mappings with path variables and query parameters. For example, a search endpoint can accept a keyword and page:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.server.reactive.WebFluxLinkBuilder;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import reactor.core.publisher.Mono;

@GetMapping(value = "/search", produces = MediaTypes.HAL_JSON_VALUE)
Mono<CollectionModel<EntityModel<OrderDto>>> search(
        @RequestParam("q") String query,
        @RequestParam(name = "page", defaultValue = "0") int page) {
    Mono<List<EntityModel<OrderDto>>> orders = service.search(query, page)
            .concatMap(assembler::toModel)
            .collectList();

    Mono<Link> self = WebFluxLinkBuilder.linkTo(
            WebFluxLinkBuilder.methodOn(OrderCollectionController.class)
                    .search(query, page))
            .withSelfRel()
            .toMono();

    return Mono.zip(orders, self)
            .map(result -> CollectionModel.of(result.getT1(), result.getT2()));
}
```

When creating a link:

```java
Mono<Link> searchLink = WebFluxLinkBuilder.linkTo(
        WebFluxLinkBuilder.methodOn(OrderCollectionController.class)
                .search(query, page))
        .withRel("search")
        .toMono();
```

The builder uses the mapping and parameter values to construct the URI, preserving query parameter names as declared in the controller. For pagination links, preserve current filters and sorting, changing only the page value to navigate. If the client needs to supply queries later, you can expose a URI template with query variables instead of a pre-populated URI.

## Error handling in the pipeline

Reactive controllers must handle empty publishers and errors consistently with the HTTP API. For example:

```java
return service.findById(id)
        .switchIfEmpty(Mono.error(
                new ResponseStatusException(HttpStatus.NOT_FOUND)))
        .flatMap(assembler::toModel)
        .onErrorMap(OrderAccessDeniedException.class,
                ex -> new ResponseStatusException(HttpStatus.FORBIDDEN));
```

Do not generate action links when business rules disallow the operation or the current user lacks permission. However, the absence of a link does not replace authorization checks at the endpoint. When a client follows a link, the server must still authenticate, authorize, and verify current state.

If creating a link fails, the publisher containing the model also fails. Let the error flow through the pipeline to the configured WebFlux error handling mechanism, or map it to an appropriate error response. Do not catch the error and silently return a model missing its self link if the self link is a required part of the contract.

## Testing with WebTestClient

For WebFlux applications, `WebTestClient` is the right integration testing tool to verify reactive controllers and HAL responses. Example:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class OrderWebFluxControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void detailReturnsHalWithSelfAndItemsLinks() {
        UUID id = UUID.fromString("7d3d5f70-8fcb-4d5d-9b3c-7c52b2a10042");

        webTestClient.get()
                .uri("/api/orders/{id}", id)
                .accept(MediaTypes.HAL_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectHeader().contentTypeCompatibleWith(MediaTypes.HAL_JSON)
                .expectBody()
                .jsonPath("$._links.self.href").exists()
                .jsonPath("$._links.items.href").exists();
    }
}
```

This example assumes the test context has loaded the WebFlux/HAL configuration, fixtures contain an order with the specified UUID, and the service returns the corresponding data. In actual tests, keep only needed imports; the code focuses on the request and JSONPath assertions. You can also test 404 responses when the repository returns `Mono.empty()` and empty collections when the service returns `Flux.empty()`.

Key things to verify in tests:

- The response has a `Content-Type` compatible with `application/hal+json`.
- The self link and required relations appear in `_links`.
- `href` contains the right path variables and query parameters.
- An empty publisher produces HTTP 404 on detail endpoints.
- An empty collection still returns a valid representation and the collection's self link.
- Permission-dependent links only appear when the user is allowed to perform the operation.

## Common mistakes

| Issue | Consequence | How to Fix |
| --- | --- | --- |
| Using `WebMvcLinkBuilder` in WebFlux | Depends on Servlet request context or generates inappropriate URIs. | Use `WebFluxLinkBuilder`. |
| Forgetting `toMono()` | Link result is not integrated into the reactive pipeline. | End the builder with `toMono()` and compose the publisher. |
| Using `map` for a function returning `Mono` | Creates nested publishers such as `Mono<Mono<T>>`. | Use `flatMap` or `Mono.zip` depending on the relationship. |
| Calling `block()` or `subscribe()` in a controller | Blocks the event loop or detaches the subscription from the response lifecycle. | Return `Mono`/`Flux` for the framework to manage. |
| Creating links outside request context | Lacks sufficient information to build URIs for the current request. | Create links inside the WebFlux request pipeline. |
| `collectList()` on an unbounded collection | Consumes excessive memory and produces overly large responses. | Paginate or limit the number of items. |
| Missing HAL codec configuration | Responses are not serialized in the expected media type. | Check starters and hypermedia configuration. |

## Design principles

- Use `WebFluxLinkBuilder` for reactive controllers and finish with `toMono()`.
- Combine links with data using `map`, `flatMap`, `zip`, or appropriate operators; avoid nested publishers.
- Let WebFlux manage subscriptions by returning `Mono`/`Flux` from controllers.
- Create links inside the reactive request context to preserve the right host, context path, and mapping.
- Use an assembler returning a publisher when resource creation requires asynchronous links.
- Bound collections, paginate large datasets, and preserve order when clients rely on item ordering.
- Test media types, relations, `href` values, and empty publisher cases with `WebTestClient`.

Spring HATEOAS in WebFlux enables reactive controllers to return link-rich representations while preserving asynchronous processing. When the link builder, assembler, and controller all participate in the same reactive pipeline, the server can advertise self links and navigational relations matching current mappings without blocking the event loop.
