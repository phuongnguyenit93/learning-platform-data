# Reactive path variables

In Spring WebFlux, `@PathVariable` extracts a value from the request path and passes it into a controller method parameter. For example, the route `/orders/{id}` receives an order ID from the URL. When combined with Spring HATEOAS, that path variable value is also used to create links to the corresponding endpoint.

The difference when working with WebFlux is that building links is reactive. `WebFluxLinkBuilder` creates links through `Mono<Link>`, because it needs the `ServerWebExchange` context to determine the base URI of the request. Therefore, compose link creation into the Reactor pipeline using `flatMap`, `map`, or `Mono.zip`; do not block the pipeline with `block()`.

## Path variables in WebFlux controllers

A path variable is part of the path, commonly used to identify a specific resource:

```java
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/orders")
class OrderController {

    @GetMapping("/{id}")
    Mono<OrderRepresentation> one(@PathVariable("id") UUID id) {
        return orderService.findById(id);
    }
}
```

With a `GET /orders/8f2c...` request, Spring WebFlux extracts the path segment corresponding to `{id}`, converts it to `UUID`, and passes it to the `id` parameter. The name in `@PathVariable("id")` must match the variable name in the mapping. You can omit the explicit name if Java parameter names are preserved in compilation metadata, but specifying the name explicitly makes the contract easier to read and less dependent on build configuration.

`@PathVariable` receives a value already resolved during request handling. In a reactive controller, this parameter is typically a plain Java type such as `UUID`, `Long`, or `String`; it is the I/O processing and data querying that return `Mono<T>` or `Flux<T>`. There is no need to wrap a path variable in `Mono` just because the endpoint uses WebFlux.

Path variables differ from query parameters:

| Type | Example | Purpose |
| --- | --- | --- |
| Path variable | `/orders/42` | Identifies order resource `42` |
| Query parameter | `/orders?status=PENDING` | Filters or adjusts the result set |

A URI can combine both, for example `/customers/7/orders?status=PENDING`: `7` identifies the customer, while `status` filters that customer's order collection.

## Creating reactive links with WebFluxLinkBuilder

Spring HATEOAS provides `WebFluxLinkBuilder` in the `org.springframework.hateoas.server.reactive` package. This is the builder for Spring WebFlux. It reads the controller mapping and parameter values to create links; `methodOn(...)` creates a mock invocation to record the method and arguments rather than executing controller logic.

Commonly used methods:

| API | Role |
| --- | --- |
| `methodOn(Controller.class).method(args...)` | Describes the controller method and arguments to include in the URI |
| `linkTo(invocation)` | Creates a builder from the mock invocation |
| `withSelfRel()` | Attaches the `self` relation |
| `withRel(...)` | Attaches another relation |
| `andAffordance(invocation)` | Attaches an interaction description from another controller method |
| `toMono()` | Converts the link result to `Mono<Link>` to compose into the pipeline |

Example creating a self link for an order:

```java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.Link;
import reactor.core.publisher.Mono;

Mono<Link> selfLink = linkTo(methodOn(OrderController.class).one(orderId))
    .withSelfRel()
    .toMono();
```

`orderId` is used as the value for the path variable in the `/{id}` mapping. `toMono()` returns `Mono<Link>` instead of a synchronous `Link`. When a WebFlux request is being processed, the builder obtains `ServerWebExchange` from the Reactor Context to build a complete URI for the current request.

If the builder is called outside a reactive request context, it may only create a relative URI. When a `ServerWebExchange` is already available, you can pass the exchange explicitly to the `linkTo(invocation, exchange)` overload to determine the base URI.

## Combining path variables with reactive data

Suppose a repository returns `Mono<Order>` and the controller needs to return `EntityModel<OrderRepresentation>` with a self link. You can combine finding the order and building the link in the same pipeline:

```java
import java.util.UUID;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

@GetMapping("/{id}")
Mono<EntityModel<OrderRepresentation>> one(@PathVariable("id") UUID id) {

    return orderRepository.findById(id)
        .switchIfEmpty(Mono.error(
            new ResponseStatusException(HttpStatus.NOT_FOUND)))
        .flatMap(order -> linkTo(
                methodOn(OrderController.class).one(order.getId()))
            .withSelfRel()
            .toMono()
            .map(self -> EntityModel.of(toRepresentation(order), self)));
}
```

This example assumes `orderRepository.findById(id)` returns `Mono<Order>`, `toRepresentation(order)` converts the domain object to a DTO, and `OrderController.one(UUID)` is the resource's mapping. If the order is not found, `switchIfEmpty` emits a 404 error. If found, `flatMap` continues with the reactive link-building operation; once the link is ready, `map` builds the `EntityModel`.

Do not call `.block()` to obtain a `Link` inside a controller. `block()` can block the request-handling thread and defeat the non-blocking model. Keep the link as `Mono<Link>` and combine it with data using Reactor operators.

## Creating multiple links and affordances

A representation can contain multiple links, such as `self`, `orders`, and `cancel`. You can build them concurrently and merge them into `EntityModel`:

```java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import reactor.core.publisher.Mono;

Mono<EntityModel<OrderRepresentation>> toModel(Order order) {

    Mono<Link> self = linkTo(methodOn(OrderController.class).one(order.getId()))
        .withSelfRel()
        .toMono();

    Mono<Link> collection = linkTo(methodOn(OrderController.class).all())
        .withRel("orders")
        .toMono();

    return Mono.zip(self, collection)
        .map(links -> EntityModel.of(
            toRepresentation(order), links.getT1(), links.getT2()));
}
```

`Mono.zip` waits for both links to complete and emits a pair of results. `getT1()` is the self link, and `getT2()` is the collection link. You can use `EntityModel.of(content, links)` with a list of links when the number of links is generated dynamically.

If you want to advertise an affordance for a cancel action, you can attach another mock invocation to the link:

```java
Mono<Link> selfWithCancel = linkTo(
        methodOn(OrderController.class).one(order.getId()))
    .withSelfRel()
    .andAffordance(methodOn(OrderController.class).cancel(order.getId()))
    .toMono();
```

`cancel(id)` must be an actual controller mapping, such as `@PostMapping("/{id}/cancel")`. Affordances provide metadata about interactions; how they are represented depends on the hypermedia media type. Links and affordances do not replace permission or business state checks at the endpoint.

## Nested path variables

An API can use multiple path variables to express resource relationships. For example, `/customers/{customerId}/orders/{orderId}` identifies an order belonging to a customer:

```java
@RestController
@RequestMapping("/customers/{customerId}/orders")
class CustomerOrderController {

    @GetMapping("/{orderId}")
    Mono<EntityModel<OrderRepresentation>> one(
            @PathVariable UUID customerId,
            @PathVariable UUID orderId) {

        return orderRepository.findByCustomerIdAndId(customerId, orderId)
            .flatMap(order -> linkTo(methodOn(CustomerOrderController.class)
                    .one(customerId, orderId))
                .withSelfRel()
                .toMono()
                .map(self -> EntityModel.of(toRepresentation(order), self)));
    }
}
```

When calling `methodOn(...).one(customerId, orderId)`, the arguments corresponding to both path variables are placed into the URI according to the controller mapping. You must verify the relationship between them in the query: never look up by `orderId` alone and return an order belonging to a different customer when the URL contains a mismatched `customerId`.

If the endpoint needs to create links to the customer resource or the customer's orders collection, use the right mapping and relation for each target. Avoid building URLs by manually concatenating `customerId` and `orderId` into strings.

## Path variable conversion and encoding

Spring WebFlux converts path segment values to parameter types via its conversion mechanism. If a client sends a malformed UUID to an endpoint expecting `UUID`, the request is typically rejected with a conversion error before query logic runs. You can use `String` if the identifier format is managed separately by the application, though explicit validation is needed.

Path variable values must also be properly encoded when creating URIs. Using `WebFluxLinkBuilder` with arguments to `methodOn(...)` lets the builder handle URIs according to the mapping and Spring's URI rules. Do not manually concatenate strings containing `/`, `?`, `#`, or reserved characters into path segments. If an identifier may contain slashes, design a suitable ID format or encode it into a safe segment before using it as a path variable.

Do not confuse path variables with URI template variables. `@PathVariable("id")` declares a variable on the server route; `methodOn(...).one(id)` supplies a concrete value to build a link. By contrast, a link template like `/orders{/id}` advertises an unfilled variable for the client to expand later.

## Creating links when an explicit ServerWebExchange is needed

Normally, `WebFluxLinkBuilder` reads `ServerWebExchange` from the Reactor Context. If a component already has the exchange and wants to pass it explicitly, you can use the corresponding overload:

```java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import java.util.UUID;

import org.springframework.hateoas.Link;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

Mono<Link> selfLink(UUID id, ServerWebExchange exchange) {
    return linkTo(methodOn(OrderController.class).one(id), exchange)
        .withSelfRel()
        .toMono();
}
```

This is useful when representation-building logic is called from a component that no longer holds the original Reactor context but still receives the exchange. Do not store `ServerWebExchange` in shared fields or retain it past the request lifecycle; the exchange belongs to the active request.

## WebFlux and WebMvc use different builders

Spring HATEOAS has separate builders for the two web models:

| Model | Builder | Link Creation Result |
| --- | --- | --- |
| Spring MVC | `WebMvcLinkBuilder` | Synchronous `Link` |
| Spring WebFlux | `WebFluxLinkBuilder` | Reactive `Mono<Link>` |

Do not use `WebMvcLinkBuilder` in a WebFlux controller just because the `linkTo(methodOn(...))` syntax looks similar. `WebFluxLinkBuilder` can read request context from the Reactor Context and needs to be composed into the pipeline. Using the wrong builder can produce links missing a base URI or failing to reflect the current request.

In Spring Boot, ensure the application includes Spring WebFlux and Spring HATEOAS compatible with the Spring Boot version in use. WebFlux controllers can return types based on `RepresentationModel` directly or wrapped in `Mono`/`Flux`; Spring HATEOAS integrates with WebFlux to serialize hypermedia representations. For HAL JSON, clients typically send `Accept: application/hal+json`.

## Testing path variables and self links

You should test actual HTTP responses to verify path variables bind properly and links point to the right resources. With `WebTestClient`:

```java
import static org.hamcrest.Matchers.endsWith;

import org.springframework.hateoas.MediaTypes;

webTestClient.get()
    .uri("/orders/{id}", orderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectHeader().contentTypeCompatibleWith(MediaTypes.HAL_JSON)
    .expectBody()
    .jsonPath("$.id").isEqualTo(orderId.toString())
    .jsonPath("$._links.self.href").value(endsWith("/orders/" + orderId));
```

Tests should cover these scenarios:

- Valid ID and existing resource: response contains data and the self link contains the right ID.
- Valid ID but missing resource: response returns 404 according to endpoint policy.
- Malformed ID: request is rejected during path variable conversion.
- Nested resources: `customerId` and `orderId` must belong together in a valid relationship.
- URI behind a reverse proxy or with a context path: the self link must use the configured public base URI.

If an endpoint returns a collection via `Flux`, verify each element has the right self link and the collection link also points to the corresponding endpoint. Do not check only element count; verify relations and `href` values in the HAL representation.

## Common mistakes

- **Using the wrong builder:** using `WebMvcLinkBuilder` in WebFlux and getting links without the proper request context.
- **Forgetting `toMono()`:** failing to turn the `WebFluxLink` result into `Mono<Link>` to compose into the pipeline.
- **Calling `block()`:** blocking the reactive stream just to obtain a link synchronously.
- **Mismatched path variable name:** mapping declares `{orderId}` while the annotation or parameter uses a different name.
- **Querying without checking nested relationships:** ignoring `customerId` can expose resources belonging to another customer.
- **Manual URL concatenation:** prone to producing invalid URIs when a context path, reverse proxy, or special characters are involved.
- **Treating links as access control:** endpoints must still authenticate and authorize incoming requests.

`@PathVariable` in WebFlux lets controllers receive identifiers from the path; `WebFluxLinkBuilder` uses those exact values to build links reactively. By keeping `Mono`/`Flux` throughout the pipeline, using `methodOn(...)` against real mappings, and testing HAL responses via `WebTestClient`, an API can advertise accurate self links without blocking asynchronous processing.

## References

- [Spring HATEOAS API – WebFluxLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [Spring HATEOAS – WebFlux support and reactive link building](https://spring.io/blog/2019/03/05/spring-hateoas-1-0-m1-released/)
