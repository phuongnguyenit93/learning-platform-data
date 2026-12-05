# WebFlux and HAL

Spring WebFlux lets you build REST APIs reactively with `Mono` and `Flux`. When an API needs to return resources with hypermedia links, Spring HATEOAS provides representation models such as `EntityModel` and `CollectionModel`, along with `WebFluxLinkBuilder` to build links inside a reactive pipeline.

An important difference compared to Spring MVC is that link creation in WebFlux may require asynchronous request context. Therefore, `WebFluxLinkBuilder` provides `Mono<Link>` instead of producing a `Link` immediately. The application needs to compose that result using Reactor operators such as `map`, `flatMap`, and `zip`, then return `Mono<RepresentationModel>` or `Mono<CollectionModel<...>>` from the controller. Spring WebFlux serializes the representation into HAL JSON when the media type is properly configured and negotiated.

## How do WebFlux, HATEOAS, and HAL work together?

A WebFlux endpoint can return `Mono<EntityModel<OrderResponse>>` for a single order or `Mono<CollectionModel<EntityModel<OrderResponse>>>` for a collection. The response body carries business data; links describe relations such as `self`, `customer`, `orders`, or `cancel`.

Overall processing flow:

```mermaid
flowchart TD
    A[HTTP request] --> B[WebFlux controller]
    B --> C[Reactive service: Mono / Flux]
    C --> D[Assembler builds representation]
    D --> E[WebFluxLinkBuilder creates Mono Link]
    E --> F[Compose links in Reactor pipeline]
    F --> G[Mono EntityModel / CollectionModel]
    G --> H[WebFlux codec and HAL serializer]
    H --> I[HAL JSON response]
```

Each component has a distinct responsibility:

| Component | Role |
|---|---|
| `Mono<T>` | Represents an asynchronous result with at most one element |
| `Flux<T>` | Represents a stream that can emit multiple elements |
| `EntityModel<T>` | Wraps a single resource's content together with its links |
| `CollectionModel<T>` | Wraps representations in a collection together with collection-level links |
| `WebFluxLinkBuilder` | Creates links from controller mappings in a reactive context |
| HAL | Represents content, links, and embedded resources as hypermedia JSON |

WebFlux does not require changing the meaning of HATEOAS. Clients still navigate by relation (`rel`) and URL (`href`); what changes is how the server constructs links and returns responses in a reactive pipeline.

## Configuring dependencies for WebFlux

With Spring Boot, use the WebFlux starter and the Spring HATEOAS dependency directly. `spring-boot-starter-hateoas` is designed for Spring MVC, so that starter should not be used in a WebFlux application.

Gradle example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.hateoas:spring-hateoas'
}
```

When using Spring Boot dependency management, let Spring Boot's BOM manage a compatible Spring HATEOAS version. Avoid manually picking a Spring HATEOAS version incompatible with your application's Spring Framework and Spring Boot versions.

Spring Boot provides auto-configuration for Spring HATEOAS. If you need explicit control over enabling hypermedia for WebFlux, you can use `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;
import org.springframework.hateoas.support.WebStack;

@Configuration
@EnableHypermediaSupport(
        type = HypermediaType.HAL,
        stacks = WebStack.WEBFLUX
)
public class HypermediaConfiguration {
}
```

`HypermediaType.HAL` enables HAL serialization; `WebStack.WEBFLUX` scopes the configuration to the WebFlux stack. When using Spring Boot auto-configuration, only add this annotation if the application actively manages hypermedia configuration. Enabling configuration manually can alter how Boot customizes `JsonMapper`.

## Creating links with WebFluxLinkBuilder

`WebFluxLinkBuilder` resides in the `org.springframework.hateoas.server.reactive` package. You can create links from a simulated controller method invocation using `methodOn(...)`:

```java
import org.springframework.hateoas.Link;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

Mono<Link> selfLink = linkTo(
        methodOn(OrderController.class).one(orderId),
        exchange
).withSelfRel().toMono();
```

In this example, `exchange` is the `ServerWebExchange` of the current request. `linkTo(invocation, exchange)` uses that request context directly to construct the URI. `withSelfRel()` sets the `self` relation, and `toMono()` returns `Mono<Link>` for continued asynchronous processing.

There are two ways to obtain the request context:

- `WebFluxLinkBuilder.linkTo(invocation)` inspects the Reactor Context to find `ServerWebExchange`. If no exchange is present, the builder may generate a relative URI.
- `WebFluxLinkBuilder.linkTo(invocation, exchange)` accepts an explicit `ServerWebExchange`, which is useful when the assembler already receives the exchange.

Never call `block()` to obtain a link inside a reactive controller or assembler. Blocking the thread breaks asynchronous behavior and can stall the event loop. Keep `Mono<Link>` in the pipeline and compose it with Reactor operators.

## Building EntityModel in a reactive pipeline

The example below constructs an order representation with `self`, `customer`, and conditional `cancel` links when the state allows:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.reactive.WebFluxLinkBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@Component
public class OrderModelAssembler {

    public Mono<EntityModel<OrderResponse>> toModel(
            Order order,
            ServerWebExchange exchange
    ) {
        UUID id = order.getId();

        Mono<Link> self = linkTo(
                methodOn(OrderController.class).one(id), exchange
        ).withSelfRel().toMono();

        Mono<Link> customer = linkTo(
                methodOn(OrderController.class).customer(order.getCustomerId()), exchange
        ).withRel("customer").toMono();

        Mono<Link> cancel = order.canBeCancelled()
                ? linkTo(methodOn(OrderController.class).cancel(id), exchange)
                        .withRel("cancel").toMono()
                : Mono.empty();

        return Mono.zip(self, customer)
                .map(links -> EntityModel.of(
                        new OrderResponse(
                                id,
                                order.getStatus().name(),
                                order.getTotal()
                        ),
                        links.getT1(),
                        links.getT2()
                ))
                .flatMap(model -> cancel
                        .map(model::add)
                        .defaultIfEmpty(model));
    }
}
```

`self` and `customer` are built as two `Mono<Link>` instances, then `Mono.zip(...)` awaits both links before creating the `EntityModel`. `cancel` is an optional link; when the order cannot be cancelled, `Mono.empty()` allows the pipeline to return the model without adding the link. When cancellation is allowed, `flatMap(...)` attaches the link to the model.

Types like `Order`, `OrderResponse`, and the controller methods belong to the application. The essential takeaway is that creating and composing links both happen inside the reactive pipeline without blocking threads to wait for results.

## Creating controllers returning Mono and Flux

WebFlux controllers return publishers directly. Spring WebFlux subscribes and writes results to the response while handling the HTTP request.

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(OrderService service, OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public Mono<EntityModel<OrderResponse>> one(
            @PathVariable UUID id,
            ServerWebExchange exchange
    ) {
        return service.findById(id)
                .switchIfEmpty(Mono.error(new OrderNotFoundException(id)))
                .flatMap(order -> assembler.toModel(order, exchange));
    }
}
```

`service.findById(...)` returns `Mono<Order>`. `flatMap(...)` invokes the assembler because the assembler also returns `Mono<EntityModel<OrderResponse>>`. `switchIfEmpty(...)` converts the resource-not-found case into an HTTP error according to the application's exception handler.

Do not call `subscribe()` inside the controller. If a controller subscribes manually, Spring WebFlux loses proper control over the result lifecycle, errors, and response writing. Return the publisher for the framework to manage.

## Creating collection responses from Flux

For collections, the service returns `Flux<Order>`. Each element can be transformed into an `EntityModel` and collected into a `CollectionModel`. Example:

```java
import java.util.UUID;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
public Mono<CollectionModel<EntityModel<OrderResponse>>> all(
        ServerWebExchange exchange
) {
    return service.findAll()
            .flatMap(order -> assembler.toModel(order, exchange))
            .collectList()
            .flatMap(orders -> linkTo(
                    methodOn(OrderController.class).all(exchange), exchange
            ).withSelfRel().toMono()
                    .map(self -> CollectionModel.of(orders, self)));
}
```

`flatMap(...)` transforms each order into a representation asynchronously. `collectList()` gathers the models into a list; then the collection's `self` link is created and used to construct `CollectionModel`.

For larger codebases, Spring HATEOAS also provides `ReactiveRepresentationModelAssembler<T, D>` in the `server.reactive` package. This interface defines `toModel(T, ServerWebExchange)` returning `Mono<D>` and a default method `toCollectionModel(Flux<T>, ServerWebExchange)` returning `Mono<CollectionModel<D>>`. You can implement this interface to standardize how resources and collections are converted across controllers.

Example declaring an assembler with the reactive interface:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.reactive.ReactiveRepresentationModelAssembler;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@Component
public class OrderModelAssembler
        implements ReactiveRepresentationModelAssembler<Order, EntityModel<OrderResponse>> {

    @Override
    public Mono<EntityModel<OrderResponse>> toModel(
            Order order,
            ServerWebExchange exchange
    ) {
        OrderResponse content = new OrderResponse(
                order.getId(),
                order.getStatus().name(),
                order.getTotal()
        );

        return linkTo(methodOn(OrderController.class).one(order.getId()), exchange)
                .withSelfRel()
                .toMono()
                .map(self -> EntityModel.of(content, self));
    }
}
```

The controller can then call `assembler.toCollectionModel(service.findAll(), exchange)` to build the collection. Once the collection is produced, collection-level links can still be added using `flatMap(...)` and `WebFluxLinkBuilder`.

## How is HAL JSON returned?

Clients request HAL using the header:

```http
GET /api/orders/8a31 HTTP/1.1
Accept: application/hal+json
```

The controller returns `Mono<EntityModel<OrderResponse>>`. When the publisher emits the model, WebFlux codecs combine with Spring HATEOAS's Jackson module to produce HAL JSON:

```json
{
  "id": "8a31",
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "http://localhost:8080/api/orders/8a31"
    },
    "customer": {
      "href": "http://localhost:8080/api/customers/C-100"
    },
    "cancel": {
      "href": "http://localhost:8080/api/orders/8a31/cancel"
    }
  }
}
```

Data fields come from the `EntityModel` content; links are represented under `_links`. For collections, HAL places items inside `_embedded` under the collection relation and collection links in the top-level `_links`. Each item can carry its own `_links`.

You do not need to invoke Jackson manually to serialize `EntityModel` into a JSON string in the controller. Return the model from the endpoint so WebFlux codecs perform serialization according to the negotiated media type.

## Content negotiation and media types

`Accept` indicates which format the client wants to receive. For HAL JSON, use `application/hal+json`. Controllers can declare `produces` to clarify the supported format:

```java
@GetMapping(value = "/{id}", produces = "application/hal+json")
public Mono<EntityModel<OrderResponse>> one(...) {
    // Return representation model.
}
```

If a client requests a media type the endpoint does not support, WebFlux may return `406 Not Acceptable`. Agree on media types with clients and verify the actual response `Content-Type`.

In Spring Boot configuration, current documentation notes that requests accepting `application/json` may receive HAL responses by default. If you want to disable that behavior, you can set `spring.hateoas.use-hal-as-default-json-media-type=false` and configure hypermedia mappings accordingly. For public APIs, explicitly document the media types clients should send.

## Handling forwarded headers in WebFlux

A WebFlux application may run behind a reverse proxy or load balancer. In that setup, the application's internal address can differ from the public address. If the link builder only sees internal URIs, `href` values may contain hostnames, schemes, or ports unreachable by clients.

Spring WebFlux provides `ForwardedHeaderTransformer` to handle forwarded headers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Configuration
public class ForwardedHeaderConfiguration {

    @Bean
    ForwardedHeaderTransformer forwardedHeaderTransformer() {
        return new ForwardedHeaderTransformer();
    }
}
```

The transformer ensures the request reflects the public scheme, host, and port forwarded by the proxy. Only enable forwarded header handling when proxy infrastructure is controlled and explicitly trusted. Never allow arbitrary clients to send `Forwarded` or `X-Forwarded-*` headers and dictate the host appearing in links; doing so can cause the server to emit URLs pointing to untrusted domains.

## Testing with WebTestClient

With Spring WebFlux, `WebTestClient` is the right tool for invoking reactive endpoints and inspecting responses. You can verify status, media type, content, and HAL links using JSONPath:

```java
import java.util.UUID;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.junit.jupiter.api.Test;

@SpringBootTest
@AutoConfigureWebTestClient
class OrderWebFluxTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void returnsOrderAsHal() {
        UUID orderId = UUID.fromString("8a31f7a0-45a1-4a8c-9d9e-3b28e5f16d10");

        webTestClient.get()
                .uri("/api/orders/{id}", orderId)
                .accept(MediaTypes.HAL_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectHeader().contentTypeCompatibleWith(MediaTypes.HAL_JSON)
                .expectBody()
                .jsonPath("$.id").isEqualTo(orderId.toString())
                .jsonPath("$._links.self.href").exists()
                .jsonPath("$._links.customer.href").exists();
    }
}
```

The test verifies an actual HTTP response: status, `Content-Type`, data, and link relations. You can add tests for non-cancellable orders to confirm `_links.cancel` does not appear.

If you need to decode responses into `EntityModel<T>` or `CollectionModel<T>` in tests, apply `HypermediaWebTestClientConfigurer` to `WebTestClient.Builder`:

```java
import org.springframework.hateoas.config.HypermediaWebTestClientConfigurer;
import org.springframework.hateoas.server.core.TypeReferences;

@Autowired
WebTestClient.Builder builder;

@Autowired
HypermediaWebTestClientConfigurer hypermediaConfigurer;

WebTestClient hypermediaClient = builder
        .apply(hypermediaConfigurer)
        .build();
```

You can then use `TypeReferences.EntityModelType<OrderResponse>` or `TypeReferences.CollectionModelType<EntityModel<OrderResponse>>` to decode the body into the corresponding Spring HATEOAS type. This is helpful when you want to inspect `getRequiredLink(...)` or `getContent()` directly instead of only reading JSONPath.

## Common mistakes when using WebFlux with HAL

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using `WebMvcLinkBuilder` in a WebFlux controller | Uses the wrong Servlet request link-building mechanism | Use `WebFluxLinkBuilder` |
| Calling `block()` to get a `Link` | Blocks the pipeline and can stall the event loop | Use `toMono()`, `map`, `flatMap`, `zip` |
| Calling `subscribe()` in a controller | Detaches processing from the HTTP lifecycle and complicates error handling | Return `Mono` or `Flux` to WebFlux |
| Using `spring-boot-starter-hateoas` for WebFlux | Pulls in starter configuration designed for Spring MVC | Use `spring-hateoas` with `spring-boot-starter-webflux` |
| Not configuring hypermedia support | `EntityModel` is not serialized as HAL as expected | Use Boot auto-configuration or enable HAL for WebFlux |
| Omitting `ServerWebExchange` when absolute URIs are needed | Builder may only generate relative URIs if no exchange is in Reactor Context | Use `linkTo(invocation, exchange)` or ensure Reactor Context is preserved |
| Ignoring forwarded headers | Links contain internal addresses behind a reverse proxy | Configure `ForwardedHeaderTransformer` from a trusted proxy |
| Checking only HTTP status | Misses errors in `_links` or media types | Use WebTestClient to check JSONPath and `Content-Type` |

## Implementation workflow for WebFlux and HAL

1. Add `spring-boot-starter-webflux` and the compatible `spring-hateoas` dependency.
2. Configure HAL hypermedia via Boot auto-configuration or `@EnableHypermediaSupport` for `WebStack.WEBFLUX`.
3. Use `Mono` for single resources and `Flux` for multi-element data.
4. Build links via `WebFluxLinkBuilder` and keep results in `Mono<Link>`.
5. Combine links with representations using `map`, `flatMap`, or `zip`; never block threads with `block()`.
6. Return `Mono<EntityModel<T>>` or `Mono<CollectionModel<T>>` from controllers.
7. Verify HAL media types, forwarded headers, and public URIs when running behind a proxy.
8. Use `WebTestClient` to test status, content, relations, and `href` values.

## References

- [Spring Boot – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html): dependencies and auto-configuration for WebFlux.
- [Spring HATEOAS – WebFluxLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html): building links in a reactive pipeline.
- [Spring HATEOAS – ReactiveRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/ReactiveRepresentationModelAssembler.html): reactive conversion for resources and collections.

## Conclusion

Spring WebFlux can return HATEOAS representations reactively using `Mono`, `Flux`, `EntityModel`, and `CollectionModel`. `WebFluxLinkBuilder` creates links in the `ServerWebExchange` context and returns `Mono<Link>`, so applications must compose links within the Reactor pipeline instead of blocking threads. When HAL is properly configured, WebFlux codecs serialize models into JSON with `_links` and `_embedded`; `WebTestClient` helps confirm responses, relations, and URIs in realistic scenarios.
