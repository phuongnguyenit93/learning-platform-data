# Reactive base URI

In a Spring WebFlux application, the base URI of a hypermedia link is typically determined from the current request. The base URI includes the root information the client uses to access the application, such as scheme, host, port, and context path. Spring HATEOAS provides `WebFluxLinkBuilder` to retrieve the request context in a Reactor-compatible way, then combines that base URI with the controller mapping to create a `Link`.

The key to the reactive approach is that the request context is propagated through Reactor Context and `ServerWebExchange`. Therefore, link creation should be composed into the `Mono` or `Flux` pipeline. When the application runs behind a reverse proxy, `ForwardedHeaderTransformer` helps WebFlux recognize the public address forwarded by the proxy, so absolute links point to the right external host and scheme.

## Objectives

After this lesson, you will be able to:

- Explain how the base URI is formed from a WebFlux request.
- Distinguish how `WebFluxLinkBuilder` builds links compared to `WebMvcLinkBuilder`.
- Use `linkTo()` and `methodOn()` in a reactive pipeline.
- Obtain `ServerWebExchange` from the Reactor Context or pass it explicitly.
- Build `EntityModel` and `CollectionModel` with links using `Mono` and `Flux`.
- Configure forwarded headers to generate public URIs behind a reverse proxy.
- Test base URIs and links with `WebTestClient`.

## Base URI in a WebFlux request

Suppose a client calls the API at:

```text
https://api.example.test/store/orders/42
```

The URI components include:

| Component | Example Value | Role |
|---|---|---|
| Scheme | `https` | Protocol used by the client |
| Host | `api.example.test` | Public hostname |
| Port | `443` or specified port | Access port |
| Context path | `/store` | Application prefix if present |
| Path | `/orders/42` | Specific resource mapping |

The base URI of the request can be understood as the root part `https://api.example.test/store`; the `/orders/42` mapping is appended to produce the full URI for the `self` link.

In a direct-access environment, the base address can be obtained from the request WebFlux receives. With a reverse proxy, the address the application sees at the network layer might be `http://orders-service:8080`, whereas the client accesses `https://api.example.test/store`. Without handling forwarded headers, generated links could expose an internal host or scheme that external clients cannot follow.

## Why does WebFlux need reactive link building?

Spring MVC runs on the Servlet API and commonly uses current request information to construct URIs. WebFlux has a different processing model: requests are represented by `ServerWebExchange`, while execution context is carried in Reactor Context. You should not rely on ThreadLocal or assume a request is always processed on the same thread.

Spring HATEOAS provides two builders corresponding to the two web stacks:

| Web stack | Link builder | Request context |
|---|---|---|
| Spring MVC | `WebMvcLinkBuilder` | Current Servlet request |
| Spring WebFlux | `WebFluxLinkBuilder` | `ServerWebExchange` in Reactor Context or passed explicitly |

`WebFluxLinkBuilder` lives in the `org.springframework.hateoas.server.reactive` package. This API creates links asynchronously and returns results as `Mono<Link>`, allowing link creation to compose with other reactive operations.

Do not use `WebMvcLinkBuilder` in WebFlux controllers. The two builders retrieve request context differently; using the right builder ensures URIs reflect the request being handled.

## Core APIs of `WebFluxLinkBuilder`

| API | Role |
|---|---|
| `WebFluxLinkBuilder.methodOn(Controller.class)` | Creates a proxy describing an invocation of a controller method |
| `WebFluxLinkBuilder.linkTo(invocation)` | Creates a builder and looks up `ServerWebExchange` in Reactor Context |
| `WebFluxLinkBuilder.linkTo(invocation, exchange)` | Creates a builder with an explicitly passed `ServerWebExchange` |
| `withSelfRel()` | Builds a link with the `self` relation |
| `withRel("name")` | Builds a link with the specified relation |
| `andAffordance(invocation)` | Adds an action description from a controller method |
| `toMono()` | Returns `Mono<Link>` to continue the reactive pipeline |

The two `linkTo` overloads address two different situations:

- Use `linkTo(invocation)` when the request context is already present in the pipeline's Reactor Context.
- Use `linkTo(invocation, exchange)` when the handler already has `ServerWebExchange` and wants to pass that context explicitly.

If no exchange is found in the Reactor Context, `linkTo(invocation)` may generate a relative URI. Therefore, if the API contract requires absolute links, ensure links are built inside the request context or pass the exchange explicitly.

## Creating links in a `Mono` pipeline

The example below uses an API that reads details of a single order. The repository or service returns `Mono<Order>`, and the controller creates the `self` link in the same pipeline:

```java
import reactor.core.publisher.Mono;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    Mono<EntityModel<OrderView>> one(@PathVariable long id) {
        return orders.findById(id)
            .flatMap(order -> linkTo(methodOn(OrderController.class).one(id))
                .withSelfRel()
                .toMono()
                .map(self -> EntityModel.of(OrderView.from(order), self)));
    }
}
```

`methodOn(OrderController.class).one(id)` describes the target handler. `linkTo(...)` reads the controller mapping and looks up the request context from Reactor Context. `withSelfRel()` selects the standard `self` relation; `toMono()` provides `Mono<Link>`. Then `map(...)` combines the link with the DTO to build `EntityModel<OrderView>`.

Calling `linkTo` inside `flatMap` ensures link creation occurs while the pipeline is handling the request. You do not need to call `block()` to wait for the link, nor should you call `subscribe()` manually inside the controller. Return the publisher so WebFlux orchestrates subscription and propagates the Reactor Context.

Minimal data types and service contract used in the subsequent examples:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Order(long id, String status) {
    boolean canCancel() {
        return status.equals("NEW") || status.equals("SUBMITTED");
    }
}

record OrderView(long id, String status) {
    static OrderView from(Order order) {
        return new OrderView(order.id(), order.status());
    }
}

interface OrderService {
    Mono<Order> findById(long id);
    Flux<Order> findAll();
    Mono<Void> cancel(long id);
}
```

## Creating links for collections with `Flux`

For a list endpoint, the service returns `Flux<Order>`. The controller can convert each order into an `EntityModel`, collect the models into a list, and build the `self` link for `CollectionModel`:

```java
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@GetMapping
Mono<CollectionModel<EntityModel<OrderView>>> all() {
    return orders.findAll()
        .flatMap(this::toModel)
        .collectList()
        .flatMap(items -> linkTo(methodOn(OrderController.class).all())
            .withSelfRel()
            .toMono()
            .map(self -> CollectionModel.of(items, self)));
}

private Mono<EntityModel<OrderView>> toModel(Order order) {
    return linkTo(methodOn(OrderController.class).one(order.id()))
        .withSelfRel()
        .toMono()
        .map(self -> EntityModel.of(OrderView.from(order), self));
}
```

`flatMap(this::toModel)` transforms each domain object into a model with its own link. `collectList()` gathers the models into a list when the stream completes. Then the controller creates the collection-level link and wraps the list in `CollectionModel`.

If the number of items is very large, avoid collecting all data with `collectList()` without bounds. Use pagination or streaming responses suited to your API contract. For paginated results from Spring Data, you can convert data and metadata into `PagedModel` using an appropriate assembler mechanism; building links in WebFlux still requires the reactive request context.

## Advertising conditional actions

A representation can advertise a `cancel` link when the order state permits cancellation. Both `self` and `cancel` links are created as `Mono<Link>` and combined into the same model:

```java
private Mono<EntityModel<OrderView>> toModel(Order order) {
    return linkTo(methodOn(OrderController.class).one(order.id()))
        .withSelfRel()
        .toMono()
        .flatMap(self -> {
            EntityModel<OrderView> model = EntityModel.of(
                OrderView.from(order), self
            );

            if (!order.canCancel()) {
                return Mono.just(model);
            }

            return linkTo(methodOn(OrderController.class).cancel(order.id()))
                .withRel("cancel")
                .toMono()
                .map(cancel -> {
                    model.add(cancel);
                    return model;
                });
        });
}
```

The `canCancel()` check is an illustrative business rule. In real applications, advertising links can also depend on user permissions. The server must still validate state and permissions when processing the cancel request, since the resource may change after the client reads the representation.

The action endpoint can return `Mono<ResponseEntity<Void>>`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;

@PostMapping("/{id}/cancellation")
Mono<ResponseEntity<Void>> cancel(@PathVariable long id) {
    return orders.cancel(id)
        .thenReturn(ResponseEntity.noContent().build());
}
```

`thenReturn` waits for the reactive operation to complete and emits a `204 No Content` response. If business requirements call for returning the updated order state, the service can return `Mono<Order>` and the controller can convert that result into a new representation with appropriate links.

## Passing `ServerWebExchange` explicitly

In some cases, you want to specify explicitly which request exchange supplies the base URI. WebFlux allows injecting `ServerWebExchange` as a handler parameter. Then use the `linkTo(invocation, exchange)` overload:

```java
import org.springframework.web.server.ServerWebExchange;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@GetMapping("/{id}/share")
Mono<EntityModel<OrderView>> share(
        @PathVariable long id,
        ServerWebExchange exchange) {

    return orders.findById(id)
        .flatMap(order -> linkTo(
                methodOn(OrderController.class).one(id), exchange)
            .withRel("order")
            .toMono()
            .map(orderLink -> EntityModel.of(OrderView.from(order), orderLink)));
}
```

A request to `/orders/42/share` supplies the current exchange. The builder takes the base URI from that exchange while taking the target mapping from `one(id)`, so the `order` link points to the detail endpoint `/orders/42`. Explicit passing is helpful when you want to avoid relying on Reactor Context lookup or when building a helper that accepts the exchange as a parameter.

Never store `ServerWebExchange` in a singleton or global variable. An exchange belongs to one specific request and must not be reused across requests. If you need to create links outside a request lifecycle, determine the public base URI from trusted configuration and handle it according to that task's context.

## Base URI when running behind a reverse proxy

In real deployments, a proxy may receive public requests and forward them to WebFlux using an internal address. For example:

```text
Client
  https://api.example.test/store/orders/42
          |
          v
Reverse proxy
  http://orders-service:8080/orders/42
          |
          v
Spring WebFlux
```

The proxy can send headers such as `Forwarded` or `X-Forwarded-Proto`, `X-Forwarded-Host`, `X-Forwarded-Port`, and `X-Forwarded-Prefix` to describe the address the client actually used. Spring Framework does not trust these headers by default because they can alter the root URI advertised by the application. The application should enable forwarded header handling when proxy infrastructure is controlled and configured properly.

With Spring WebFlux, the corresponding component is `ForwardedHeaderTransformer`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.adapter.ForwardedHeaderTransformer;

@Configuration
class WebFluxForwardedHeaderConfiguration {

    @Bean
    ForwardedHeaderTransformer forwardedHeaderTransformer() {
        // false: use the X-Forwarded-* header group.
        ForwardedHeaderTransformer transformer = new ForwardedHeaderTransformer(false);
        transformer.setUseForwardedPrefix(true);
        return transformer;
    }
}
```

The constructor takes `false` to select the `X-Forwarded-*` header group; pass `true` if the proxy uses the standard `Forwarded` header. `X-Forwarded-Prefix` is enabled separately via `setUseForwardedPrefix(true)`. This constructor parameter and the prefix option depend on the Spring Framework version; check the version managed by your project's Spring Boot release. With Spring Boot configuration, you can also enable `server.forward-headers-strategy=framework`; when prefix handling is required, confirm the transformer is configured to accept prefix headers.

Once the transformer is applied, WebFlux uses the transformed forwarded information when constructing request URIs. For example, if the proxy forwards:

```http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Forwarded-Port: 8443
X-Forwarded-Prefix: /store
```

then the link can be generated as:

```text
https://api.example.test:8443/store/orders/42
```

Only enable forwarded header handling when a trusted proxy strips or overwrites client-supplied headers and sets accurate values itself. If the application accepts spoofed headers directly from clients, attackers can cause the API to emit links with a host or scheme under their control.

## Relative URIs when there is no request context

`WebFluxLinkBuilder.linkTo(invocation)` looks up `ServerWebExchange` in the Reactor Context. If no exchange is present, the builder may generate a relative URI. For example, a link may be only `/orders/42` instead of `https://api.example.test/orders/42`.

Relative URIs can fit certain API contracts because clients resolve them against the URI of the current representation. However, if clients or integrating systems require absolute URIs, verify responses in an actual request environment and configure forwarded headers.

Situations where no request context may be present include:

- Scheduled jobs running independently of HTTP requests.
- Processing messages from a broker.
- Background jobs generating emails or notifications containing links.
- Unit tests calling the builder outside a WebFlux pipeline.

In such cases, do not assume `WebFluxLinkBuilder` can automatically know the public host. Use an explicitly configured base URI for the environment, or construct links with a mechanism that accepts an explicit root URI. Avoid taking the host from untrusted data.

## Testing base URIs with `WebTestClient`

`WebTestClient` can send requests to a WebFlux controller and verify links in the response. The integration example below checks the base URI built from forwarded headers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class OrderBaseUriIntegrationTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void buildsLinkFromForwardedPublicOrigin() {
        webTestClient.get()
            .uri("/orders/42")
            .header("X-Forwarded-Proto", "https")
            .header("X-Forwarded-Host", "api.example.test")
            .header("X-Forwarded-Port", "8443")
            .header("X-Forwarded-Prefix", "/store")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$._links.self.href")
            .isEqualTo("https://api.example.test:8443/store/orders/42");
    }
}
```

The test must run with the `ForwardedHeaderTransformer` bean registered and order 42 fixture data available. If using `@WebFluxTest` instead of an integration test, import the transformer configuration and provide a mock for `OrderService`. When not testing forwarded headers, you can assert the path portion of the link and let host/port depend on WebTestClient configuration.

Additional test cases to include:

- Normal requests generate links matching the scheme and host WebFlux receives.
- Proxied requests generate links matching the forwarded scheme, host, port, and prefix.
- When no exchange is present, the builder produces relative URIs as expected.
- `self` links and action links point to the exact mappings.
- Different requests do not accidentally reuse each other's base URIs.

## Common mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using `WebMvcLinkBuilder` in WebFlux | Relies on Servlet request context which does not fit | Use `WebFluxLinkBuilder` |
| Calling `.block()` to get a link | Blocks threads inside the reactive pipeline | Use `.toMono()`, `map`, and `flatMap` |
| Calling `subscribe()` inside a controller | Detaches work from request lifecycle and loses error control | Return `Mono` or `Flux` to WebFlux |
| Building links without Reactor Context while expecting absolute URLs | Builder may return relative URIs | Build links inside request pipeline or pass `ServerWebExchange` |
| Not processing forwarded headers | Links may contain internal hosts or wrong schemes | Configure `ForwardedHeaderTransformer` behind a trusted proxy |
| Trusting forwarded headers from all clients | Risk of generating links with client-spoofed hosts | Trust only headers controlled and overwritten by the proxy |
| Storing `ServerWebExchange` for reuse | Mixes request contexts across requests | Use exchange only within the current request |
| Building links in background tasks without base URI config | No public origin to build absolute URIs | Use an explicitly configured base URI for background tasks |

## Key takeaways

In Spring WebFlux, the base URI is determined from the `ServerWebExchange` attached to the current request. `WebFluxLinkBuilder.linkTo(invocation)` looks up the exchange in Reactor Context and may fall back to relative URIs if no context exists; the `linkTo(invocation, exchange)` overload lets you pass the exchange explicitly. Link results enter the pipeline via `toMono()` to compose with `Mono` and `Flux` without blocking threads. When running behind a reverse proxy, `ForwardedHeaderTransformer` enables WebFlux to recognize the public scheme, host, port, and prefix so links point to the right external address. Only trust forwarded headers from trusted proxies and test links in the corresponding deployment environment.

## References

- [Spring HATEOAS – WebFluxLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [Spring HATEOAS – Forwarded header handling](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#server.forwarded-headers)
- [Spring Framework – ForwardedHeaderTransformer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/adapter/ForwardedHeaderTransformer.html)
