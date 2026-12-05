# Links in Spring WebFlux with Spring HATEOAS

Spring WebFlux processes requests reactively, commonly using `Mono` and `Flux` to represent asynchronous data. When building hypermedia APIs on WebFlux, link creation must also fit the reactive flow. Spring HATEOAS provides `WebFluxLinkBuilder` to build `Link` instances from controller mappings and return results as `Mono<Link>`, along with `ReactiveRepresentationModelAssembler` to convert data into representation models within the pipeline.

This lesson focuses on creating links for WebFlux endpoints, combining multiple asynchronous links, building representations for items and collections, using `ServerWebExchange`, configuring public addresses when running behind a proxy, and testing with `WebTestClient`. The running example uses an order management API.

## 1. Why does WebFlux need its own way to build links?

In Spring MVC, `WebMvcLinkBuilder` typically reads request information from the servlet request context to build URIs. Spring WebFlux does not use the Servlet API; requests are represented by `ServerWebExchange` and Reactor's reactive context. Therefore, Spring HATEOAS provides `WebFluxLinkBuilder` in the `org.springframework.hateoas.server.reactive` package.

The main differences lie in how request information is obtained and the return type:

| Spring MVC | Spring WebFlux |
| --- | --- |
| `WebMvcLinkBuilder` | `WebFluxLinkBuilder` |
| Based on the Servlet MVC request context. | Based on `ServerWebExchange` in the Reactor Context or an explicitly passed exchange. |
| Produces a `Link` directly. | Builds links through a pipeline ending in `Mono<Link>`. |
| Commonly uses `RepresentationModelAssembler`. | Can use `ReactiveRepresentationModelAssembler`. |
| HTTP testing commonly uses MockMvc. | HTTP testing commonly uses WebTestClient. |

Do not bring `WebMvcLinkBuilder` into a WebFlux controller. Choose the builder that matches the application's web stack to avoid depending on the Servlet API and to keep URI generation compatible with reactive requests.

## 2. Declaring WebFlux endpoints

A WebFlux controller typically returns `Mono<T>` for a single result or `Flux<T>` for a stream of multiple elements. Example endpoint reading a single order:

```java
@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{id}")
    Mono<OrderView> getOrder(@PathVariable UUID id) {
        return orderService.findById(id)
                .map(order -> new OrderView(
                        order.getId(),
                        order.getStatus().name(),
                        order.getTotal()
                ));
    }
}
```

In this example, `orderService.findById(id)` returns `Mono<Order>`. The controller maps the domain object to a DTO with `map` without blocking the thread to wait for data. When adding hypermedia, we wrap `OrderView` in `EntityModel` and attach links.

## 3. Creating a self link with WebFluxLinkBuilder

`WebFluxLinkBuilder` provides two key static methods:

- `methodOn(Controller.class).method(...)` creates a reference to a controller method and the arguments needed to analyze the mapping.
- `linkTo(...)` creates a builder from that method invocation. You can call `withSelfRel()` or `withRel(...)`, then use `toMono()` to obtain `Mono<Link>`.

Common static imports:

```java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;
```

Example creating a self link for an order:

```java
Mono<Link> selfLink = linkTo(
        methodOn(OrderController.class).getOrder(orderId)
).withSelfRel().toMono();
```

`toMono()` returns `Mono<Link>` because building the link requires information from the WebFlux environment. During an active request, `WebFluxLinkBuilder` can look up `ServerWebExchange` from the Reactor Context and combine it with Spring Web mapping annotations to build a full URI. If no exchange is present in the context, the builder may fall back to a relative URI.

`methodOn` creates a proxy reference to read mapping metadata; it does not actually invoke the controller method to query the database or run business logic. Use services to fetch data, and use the builder to construct URIs.

## 4. Combining data and links inside Mono

After retrieving the data, you can create the link asynchronously and map the result into an `EntityModel`:

```java
@GetMapping("/{id}")
Mono<EntityModel<OrderView>> getOrder(@PathVariable UUID id) {
    return orderService.findById(id)
            .flatMap(order -> linkTo(
                    methodOn(OrderController.class).getOrder(id)
            ).withSelfRel().toMono()
             .map(self -> {
                 OrderView view = new OrderView(
                         order.getId(),
                         order.getStatus().name(),
                         order.getTotal()
                 );

                 return EntityModel.of(view, self);
             }));
}
```

Here:

- `findById` returns `Mono<Order>`.
- `flatMap` is used because the next step returns another publisher, `Mono<Link>`.
- `toMono()` builds the link within the reactive stream.
- `map` turns the link and DTO into `EntityModel<OrderView>`.
- The final result is `Mono<EntityModel<OrderView>>`, suitable for a WebFlux controller.

If you are only transforming an object synchronously, use `map`. When invoking an operation that returns `Mono` or `Flux`, use `flatMap`, `concatMap`, or an appropriate combining operator. Never call `.block()` to retrieve a `Link` synchronously inside a controller; doing so breaks the non-blocking nature of the pipeline and can stall the event loop.

## 5. Creating multiple links for the same representation

An item may require both a self link and links to related resources. Each `WebFluxLinkBuilder` call returns a publisher, so they can be combined using `Mono.zip`:

```java
@GetMapping("/{id}")
Mono<EntityModel<OrderView>> getOrder(@PathVariable UUID id) {
    return orderService.findById(id)
            .flatMap(order -> {
                Mono<Link> self = linkTo(
                        methodOn(OrderController.class).getOrder(id)
                ).withSelfRel().toMono();

                Mono<Link> customer = linkTo(
                        methodOn(CustomerController.class)
                                .getCustomer(order.getCustomerId())
                ).withRel("customer").toMono();

                OrderView view = new OrderView(
                        order.getId(),
                        order.getStatus().name(),
                        order.getTotal()
                );

                return Mono.zip(self, customer)
                        .map(links -> EntityModel.of(
                                view,
                                links.getT1(),
                                links.getT2()
                        ));
            });
}
```

`Mono.zip` waits for both links to complete and then creates one model. The `self` relation points to the order GET endpoint; `customer` points to the related customer GET endpoint. Custom relations like `customer` should be defined and maintained consistently in the API contract.

If one link depends on the result of another link, use sequential `flatMap` calls. If multiple links are independent, `Mono.zip` lets you combine them in the same pipeline. When a publisher may emit no value, `zip` behavior must be considered; required links should produce a value or have appropriate error handling.

## 6. Creating a collection model from Flux

A list endpoint can read data as `Flux<Order>`. If you want to return a collection representation with collection-level links and per-item links, convert each element into an `EntityModel`, collect them into a list, and wrap them with `CollectionModel`.

```java
@GetMapping
Mono<CollectionModel<EntityModel<OrderView>>> listOrders() {
    return orderService.findAll()
            .concatMap(order -> {
                OrderView view = new OrderView(
                        order.getId(),
                        order.getStatus().name(),
                        order.getTotal()
                );

                return linkTo(methodOn(OrderController.class)
                        .getOrder(order.getId()))
                        .withSelfRel()
                        .toMono()
                        .map(self -> EntityModel.of(view, self));
            })
            .collectList()
            .flatMap(items -> linkTo(
                    methodOn(OrderController.class).listOrders()
            ).withSelfRel().toMono()
             .map(collectionSelf -> CollectionModel.of(items, collectionSelf)));
}
```

`concatMap` transforms each order while preserving source `Flux` element order. `collectList()` creates the list of representations; then the collection's `self` link is built and attached to `CollectionModel`.

If the API simply returns `Flux<EntityModel<OrderView>>`, the client receives a stream of elements without an explicit collection envelope to hold collection-level links. Use `Mono<CollectionModel<...>>` when you need to expose `self`, `next`, `prev`, or other collection-level relations.

For large lists or streaming responses, consider the memory cost of collecting all elements into memory. A complete collection representation typically needs all items and collection-level links before serialization. If element-by-element streaming is needed, clearly define the media type and contract that clients will receive.

## 7. Using ReactiveRepresentationModelAssembler

Spring HATEOAS provides `ReactiveRepresentationModelAssembler<T, D>` in the `org.springframework.hateoas.server.reactive` package. It is the reactive counterpart of `RepresentationModelAssembler`:

- `toModel(T entity, ServerWebExchange exchange)` returns `Mono<D>`.
- `toCollectionModel(Flux<? extends T> entities, ServerWebExchange exchange)` returns `Mono<CollectionModel<D>>`.

Example assembler for orders:

```java
@Component
class OrderModelAssembler
        implements ReactiveRepresentationModelAssembler<Order, EntityModel<OrderView>> {

    @Override
    public Mono<EntityModel<OrderView>> toModel(
            Order order,
            ServerWebExchange exchange) {

        OrderView view = new OrderView(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return WebFluxLinkBuilder.linkTo(
                methodOn(OrderController.class).getOrder(order.getId()),
                exchange
        ).withSelfRel().toMono()
         .map(self -> EntityModel.of(view, self));
    }
}
```

The assembler receives `ServerWebExchange` explicitly and passes it to the `linkTo(invocation, exchange)` overload. This is useful when representation-building logic is separated from the controller and needs the current request to construct URIs. `toCollectionModel(...)` by default uses `toModel(...)` to convert elements in `Flux` into a collection model.

If you need direct control over collection-level links, you can add links after `toCollectionModel(...)` completes:

```java
@GetMapping
Mono<CollectionModel<EntityModel<OrderView>>> listOrders(ServerWebExchange exchange) {
    return assembler.toCollectionModel(orderService.findAll(), exchange)
            .flatMap(collection -> WebFluxLinkBuilder.linkTo(
                    methodOn(OrderController.class).listOrders(null), exchange
            ).withSelfRel().toMono()
             .map(link -> collection.add(link)));
}
```

In this example, `exchange` is passed explicitly to the assembler and builder. `null` in `methodOn(...).listOrders(null)` acts as a placeholder for the `ServerWebExchange` parameter supplied by WebFlux at request time; it does not become a path variable or query parameter in the URI. Another option is to design the route method without an exchange parameter and rely on the Reactor Context when links are created inside the request pipeline.

`SimpleReactiveRepresentationModelAssembler<T>` is a convenient variant when you only need to wrap data in `EntityModel<T>` and add links synchronously via `addLinks(...)` methods. When link creation requires composing asynchronous publishers, implementing `ReactiveRepresentationModelAssembler` directly gives clearer pipeline control.

## 8. Passing ServerWebExchange explicitly

`WebFluxLinkBuilder.linkTo(invocation)` checks the Reactor Context for `ServerWebExchange`. In most WebFlux request flows, this is convenient because the exchange is propagated through the reactive context.

The builder also provides an overload:

```java
WebFluxLinkBuilder.linkTo(invocation, exchange)
```

This overload is useful when:

- An assembler or service receives `ServerWebExchange` as a parameter and needs to build links from that request.
- Representation creation is invoked from a component where the Reactor Context no longer holds the exchange.
- You want to pass the exact request context to use when generating URIs.

Never store `ServerWebExchange` in a field of a singleton service or assembler. An exchange belongs to a single request; pass it as a parameter or rely on the Reactor Context according to the request lifecycle.

If the builder cannot find an exchange, API documentation notes that it may fall back to a relative URI. Therefore, when absolute URIs or public host reflection are required, verify actual responses and consider passing the exchange explicitly.

## 9. Links for query parameters and URI templates

WebFlux controllers can accept query parameters via `@RequestParam`. When creating links to a method with filtering or pagination parameters, use `methodOn` so Spring HATEOAS can analyze the mapping and parameters.

Example order search endpoint:

```java
@GetMapping("/search")
Mono<CollectionModel<EntityModel<OrderView>>> searchOrders(
        @RequestParam(required = false) OrderStatus status,
        @RequestParam(defaultValue = "0") int page) {
    // Find orders by status and page.
}
```

Creating a search link with known values:

```java
Mono<Link> pendingPage = linkTo(
        methodOn(OrderController.class)
                .searchOrders(OrderStatus.PENDING, 0)
).withRel("pending-orders").toMono();
```

If the client needs to choose filter values itself, you can expose a URI template instead of a pre-filled URI:

```java
Link search = Link.of("/orders/search{?status,page}", "search");
```

Clients will see `templated: true` in HAL and expand the template with desired values. Verify generated links to ensure query parameter names match the controller, filter/sort parameters are preserved across page transitions, and values with special characters are properly encoded.

## 10. Configuring hypermedia and HAL for WebFlux

Models such as `EntityModel`, `CollectionModel`, and subclasses of `RepresentationModel` can be returned directly from WebFlux controllers. When the application supports HAL and the client sends `Accept: application/hal+json`, Spring HATEOAS serializes links under `_links` and collection elements under `_embedded`.

Example response for a single order:

```json
{
  "id": "42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    }
  }
}
```

In a Spring Boot application with the appropriate starters and auto-configuration, hypermedia support is usually configured according to the active web stack. For manually configured applications, enable hypermedia support for the desired media type, such as HAL, according to the Spring HATEOAS configuration for your version.

Inspect both `Content-Type` and the JSON structure. A plain JSON response does not prove HAL is configured. Clients must receive the expected media type and be able to locate relations inside `_links`.

## 11. Reverse proxies and public URIs in WebFlux

A WebFlux application may run behind a reverse proxy, ingress, or load balancer. Internal requests may use a different host, port, or scheme than the public address. If forwarded headers are not processed, generated links may contain internal addresses unreachable by clients.

Spring HATEOAS recommends using `ForwardedHeaderTransformer` for WebFlux:

```java
@Bean
ForwardedHeaderTransformer forwardedHeaderTransformer() {
    return new ForwardedHeaderTransformer();
}
```

The transformer processes `X-Forwarded-*` headers so request information reflects the original address forwarded by the proxy. Only enable forwarded header processing when the application sits behind a trusted proxy configured to control those headers. Never allow untrusted clients to dictate the host or scheme of URIs advertised by the server.

Test self links in a deployment-like environment to confirm the right scheme, host, port, and context path. This is especially important when the API returns absolute URIs.

## 12. Limitations to know when using WebFlux

Some Spring MVC helper APIs do not yet have equivalent default implementations in WebFlux. Current Spring HATEOAS documentation notes that `EntityLinks` and its implementations are not provided out of the box for Spring WebFlux because the SPI was originally designed around Spring MVC without fully accounting for Reactor types.

Therefore, in WebFlux you typically create links using `WebFluxLinkBuilder` and controller method references. If an application needs a controller-independent abstraction to build links by entity type, you can build a custom component or implementation suited to the project's reactive architecture.

In addition:

- `WebMvcLinkBuilder` is not an option for WebFlux controllers.
- `WebFluxLinkBuilder` creates links asynchronously; do not call `.block()` in the request pipeline.
- `ReactiveRepresentationModelAssembler` requires `ServerWebExchange` when converting entities.
- `Flux<T>` does not automatically produce a collection envelope with collection-level links; use `CollectionModel` when the contract requires list-level navigation.
- Without `ServerWebExchange` in the Reactor Context, the builder may fall back to relative URIs.
- Do not store a request's exchange in a singleton or share it across multiple requests.

## 13. Testing WebFlux links

You can test the link creation pipeline with `StepVerifier`. Example when executed in an appropriate context:

```java
StepVerifier.create(
        linkTo(methodOn(OrderController.class).getOrder(orderId))
                .withSelfRel()
                .toMono()
)
    .assertNext(link -> {
        assertThat(link.getRel()).isEqualTo(IanaLinkRelations.SELF);
        assertThat(link.getHref()).endsWith("/orders/" + orderId);
    })
    .verifyComplete();
```

When testing absolute links, set up a request context or pass `ServerWebExchange` explicitly. Otherwise, the builder may produce relative URIs; assertions should reflect the URI policy chosen by the application.

For HTTP endpoint testing, use `WebTestClient`:

```java
webTestClient.get()
        .uri("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectHeader().contentTypeCompatibleWith(MediaTypes.HAL_JSON)
        .expectBody()
        .jsonPath("$._links.self.href")
        .value(endsWith("/orders/" + orderId));
```

Collection tests should verify both the collection-level self link and individual self links on each item. With multiple links, assert relation names and `href` values without relying on link order in JSON. Also test service or repository errors to ensure error publishers translate into HTTP errors according to application policy.

## 14. Common mistakes

**Using WebMvcLinkBuilder in WebFlux.** Both builders rely on different web stacks. Use `WebFluxLinkBuilder` for reactive controllers.

**Calling block to obtain a Link.** `toMono()` already provides the link as a publisher. Compose with `flatMap`, `map`, or `Mono.zip`; never block the event loop.

**Using map for a nested publisher.** If the callback returns `Mono<Link>`, use `flatMap` or `Mono.zip` to avoid producing `Mono<Mono<...>>`.

**Returning only a Flux of items when collection links are needed.** A stream of items does not create a collection representation by itself. Wrap in `CollectionModel` when collection-level relations are needed.

**Ignoring ServerWebExchange.** When building links outside the request context or inside an assembler, pass the exchange explicitly so the builder generates URIs for the intended request.

**Assuming EntityLinks is available.** Current documentation states this API lacks a default WebFlux implementation. Use WebFluxLinkBuilder or build a custom reactive abstraction.

**Trusting forwarded headers unchecked.** Configure `ForwardedHeaderTransformer` alongside a trusted proxy to avoid advertising spoofed URIs.

## 15. Practice exercises and completion criteria

Migrate an order API to Spring WebFlux and add hypermedia:

1. Create a controller returning `Mono<OrderView>` for detail GET and `Flux<Order>` from the list-reading service.
2. Use `WebFluxLinkBuilder` to create a self link from the detail GET mapping.
3. Combine data and links into `Mono<EntityModel<OrderView>>` without calling `block()`.
4. Create a `customer` link with a separate publisher and combine them using `Mono.zip`.
5. Convert each item in `Flux` into an `EntityModel`, collect into `CollectionModel`, and add a collection self link.
6. Try implementing `ReactiveRepresentationModelAssembler` to separate conversion logic.
7. Compare how the builder obtains the exchange from the Reactor Context versus the overload accepting an explicit `ServerWebExchange`.
8. Request HAL JSON and inspect `_links`, `_embedded`, and the content type with WebTestClient.
9. Configure `ForwardedHeaderTransformer` in a test proxy environment and confirm public URIs are generated properly.
10. Test service errors, empty collections, and multiple items to ensure the reactive pipeline completes or errors appropriately.

You have mastered WebFlux links when you can generate `Mono<Link>` from controller mappings, compose publishers with data without blocking threads, use reactive assemblers for items and collections, pass `ServerWebExchange` when needed, and verify HAL responses with WebTestClient. This forms the foundation for building reactive REST APIs with hypermedia navigation in Spring HATEOAS.

## Official references

- [Spring HATEOAS API: WebFluxLinkBuilder](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [Spring HATEOAS API: ReactiveRepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/ReactiveRepresentationModelAssembler.html)
- [Spring HATEOAS API: SimpleReactiveRepresentationModelAssembler](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/SimpleReactiveRepresentationModelAssembler.html)
- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
