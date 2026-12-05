# Reactive representation

Spring WebFlux processes HTTP requests reactively, commonly using Reactor with two publisher types: Mono and Flux. When building REST APIs with hypermedia, representations must also be created inside that reactive flow. A detail endpoint can return Mono<EntityModel<T>>, while a collection endpoint can return Mono<CollectionModel<EntityModel<T>>>. Publishers allow data querying and link creation to be composed into a single pipeline without blocking threads waiting for results.

Spring HATEOAS provides WebFlux-specific components such as ReactiveRepresentationModelAssembler and WebFluxLinkBuilder. They help convert domain objects into representations with links and build URIs based on controller mappings and the current ServerWebExchange.

This lesson covers how to organize reactive representations, create links in WebFlux, handle collections, configure HAL, understand streaming limitations for hypermedia collections, and test with WebTestClient.

## 1. What is a reactive representation?

In Spring MVC, controllers typically return an already-built object such as EntityModel<OrderDto> or CollectionModel<EntityModel<OrderDto>>. In WebFlux, data may not yet be ready when the controller returns. A reactive repository may emit results later, so the controller returns a publisher describing the result that will be emitted.

Two fundamental types:

| Type | Number of Elements | When to Use |
| --- | --- | --- |
| Mono<T> | Zero or one element | Reading a single resource, returning one representation or one completed collection model |
| Flux<T> | Zero, one, or multiple elements | Reading a data stream, querying multiple records, or emitting events |

A hypermedia representation is still EntityModel, CollectionModel, or a subclass of RepresentationModel. The difference is the publisher wrapping the representation:

| Need | Common WebFlux Return Type |
| --- | --- |
| A single resource with links | Mono<EntityModel<OrderDto>> |
| A collection with collection-level and per-item links | Mono<CollectionModel<EntityModel<OrderDto>>> |
| A stream of elements emitted progressively | Flux<EntityModel<OrderDto>> or a stream type matching the media type |

Do not confuse the publisher with the representation. Mono and Flux control when and how data is emitted; EntityModel and CollectionModel describe the data along with hypermedia links.

## 2. Dependencies for Spring WebFlux and Spring HATEOAS

In a Spring Boot application using WebFlux, core dependencies include:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.hateoas</groupId>
    <artifactId>spring-hateoas</artifactId>
</dependency>
~~~

Use a Spring HATEOAS version compatible with the Spring Boot and Spring Framework versions your application uses. The direct spring-hateoas dependency provides representation types, assemblers, and link builders.

Note on starters: spring-boot-starter-hateoas is designed for Spring MVC. When using WebFlux, add spring-hateoas directly alongside spring-boot-starter-webflux; do not use the MVC-oriented HATEOAS starter in the same WebFlux configuration.

Spring Boot has auto-configuration mechanisms for hypermedia support in appropriate setups. If you need to enable the format and web stack explicitly, you can use:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.support.WebStack;

@Configuration
@EnableHypermediaSupport(
        type = EnableHypermediaSupport.HypermediaType.HAL,
        stacks = WebStack.WEBFLUX
)
public class HypermediaConfiguration {
}
~~~

Do not add duplicate explicit configuration if Boot already auto-configures the application properly. When HAL is selected, message conversion must know how to serialize EntityModel, CollectionModel, and links according to the HAL media type.

## 3. Keeping data and services reactive

The example uses orders. Simplified domain object and DTO:

~~~java
import java.math.BigDecimal;

public record Order(
        Long id,
        String status,
        BigDecimal total
) {
}
~~~

~~~java
import java.math.BigDecimal;

import org.springframework.hateoas.server.core.Relation;

@Relation(value = "order", collectionRelation = "orders")
public record OrderDto(
        Long id,
        String status,
        BigDecimal total
) {
}
~~~

In a real Java project, each public type is placed in its own source file. The Relation annotation sets the item and collection relation names so HAL can use _embedded.orders for the order list.

The service provides publishers:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface OrderService {

    Mono<Order> findById(Long id);

    Flux<Order> findAll();

    Mono<Void> cancel(Long id);
}
~~~

Mono<Order> represents an operation looking up one order. If not found, the publisher may complete without emitting an element. Flux<Order> represents orders emitted on demand from the web layer.

Services and repositories should use appropriate reactive APIs, such as Spring Data R2DBC or a reactive client. Calling JDBC, JPA, or a blocking API directly on an event-loop thread can bottleneck WebFlux concurrency. Never use block() to force a reactive result into a synchronous object within the request flow.

## 4. ReactiveRepresentationModelAssembler

A standard RepresentationModelAssembler has a toModel(T) method returning a representation directly. For WebFlux, Spring HATEOAS provides ReactiveRepresentationModelAssembler<T, D>, where:

- toModel(T entity, ServerWebExchange exchange) returns Mono<D>.
- toCollectionModel(Flux<? extends T> entities, ServerWebExchange exchange) returns Mono<CollectionModel<D>>.

D must be a type extending RepresentationModel. The ServerWebExchange parameter supplies the WebFlux request context to build links matching the current host, scheme, context path, and mapping.

Assembler for orders:

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.reactive.ReactiveRepresentationModelAssembler;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@Component
public class OrderModelAssembler
        implements ReactiveRepresentationModelAssembler<
                Order,
                EntityModel<OrderDto>
        > {

    @Override
    public Mono<EntityModel<OrderDto>> toModel(
            Order order,
            ServerWebExchange exchange
    ) {
        OrderDto dto = new OrderDto(
                order.id(),
                order.status(),
                order.total()
        );

        Mono<Link> selfLink = linkTo(
                methodOn(OrderController.class).one(order.id(), null),
                exchange
        ).withSelfRel().toMono();

        Mono<Link> collectionLink = linkTo(
                methodOn(OrderController.class).all(null),
                exchange
        ).withRel("orders").toMono();

        return Mono.zip(selfLink, collectionLink)
                .map(links -> EntityModel.of(
                        dto,
                        links.getT1(),
                        links.getT2()
                ));
    }
}
~~~

The example assumes OrderController has methods one(Long id, ServerWebExchange exchange) and all(ServerWebExchange exchange). Passing null in methodOn acts as a placeholder for the ServerWebExchange parameter in the controller signature; this parameter is not a path variable. WebFluxLinkBuilder receives the actual exchange as its separate argument to build URIs in the right request context.

Notice that linkTo(...).withSelfRel() returns an intermediate WebFluxLink; call toMono() to obtain Mono<Link>. Because link creation is a reactive operation, the assembler combines the publishers with Mono.zip and builds EntityModel once the links are ready.

Do not call block() in the assembler. Blocking to obtain a Link defeats the reactive pipeline and can cause deadlocks or exhaust request-handling threads.

## 5. WebFluxLinkBuilder and ServerWebExchange

WebMvcLinkBuilder is for Spring MVC. With WebFlux, use WebFluxLinkBuilder in the org.springframework.hateoas.server.reactive package.

Two ways to create links:

~~~java
// Explicit approach: pass the ServerWebExchange currently handling the request.
WebFluxLinkBuilder.linkTo(invocation, exchange)

// Reactor Context approach: the builder looks up ServerWebExchange in the context.
WebFluxLinkBuilder.linkTo(invocation)
~~~

The explicit approach is useful when the assembler already receives ServerWebExchange via ReactiveRepresentationModelAssembler. The exchange-free approach relies on Reactor Context; if no exchange is found, the builder may fall back to a relative URI.

Common steps:

1. Call WebFluxLinkBuilder.methodOn(Controller.class) to reference the controller method.
2. Call linkTo(invocation, exchange) to create a builder matching the mapping and current request.
3. Choose the relation with withSelfRel() or withRel("...").
4. Call toMono() to obtain Mono<Link>.
5. Use map or zip to attach links to the representation.

Example creating a standalone self link:

~~~java
Mono<Link> self = linkTo(
        methodOn(OrderController.class).one(orderId, null),
        exchange
).withSelfRel().toMono();
~~~

WebFluxLinkBuilder checks the Reactor Context when using the overload without exchange. It combines that information with Spring Web annotations to generate full URIs. Do not hard-code hostnames or ports inside the assembler.

## 6. Integrating reactive representations into controllers

WebFlux controllers return publishers instead of waiting for data to finish before returning. Example:

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler
    ) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public Mono<EntityModel<OrderDto>> one(
            @PathVariable Long id,
            ServerWebExchange exchange
    ) {
        return orderService.findById(id)
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(HttpStatus.NOT_FOUND)
                ))
                .flatMap(order -> assembler.toModel(order, exchange));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public Mono<CollectionModel<EntityModel<OrderDto>>> all(
            ServerWebExchange exchange
    ) {
        Mono<CollectionModel<EntityModel<OrderDto>>> collection =
                assembler.toCollectionModel(
                        orderService.findAll(),
                        exchange
                );

        Mono<Link> self = linkTo(
                methodOn(OrderController.class).all(null),
                exchange
        ).withSelfRel().toMono();

        return Mono.zip(collection, self)
                .map(result -> result.getT1().add(result.getT2()));
    }

    @DeleteMapping("/{id}/cancellation")
    public Mono<ResponseEntity<Void>> cancel(@PathVariable Long id) {
        return orderService.cancel(id)
                .thenReturn(ResponseEntity.noContent().build());
    }
}
~~~

In the detail endpoint, the service returns Mono<Order>. flatMap is used because the assembler also returns Mono<EntityModel<OrderDto>>. Using map here would produce Mono<Mono<EntityModel<OrderDto>>> instead of the flattened publisher the controller needs.

In the collection endpoint, the service returns Flux<Order>. toCollectionModel accepts that Flux and returns Mono<CollectionModel<EntityModel<OrderDto>>>. The controller creates an additional self link for the collection and combines the two publishers using Mono.zip.

The methodOn calls in the example match the controller's exact signatures. The ServerWebExchange parameter is passed as null in the proxy call because the link builder receives the actual exchange separately; the exchange is not a URI variable.

## 7. map, flatMap, and zip when building representations

When combining data and links in WebFlux, choose the Reactor operator based on the result type:

| Operator | When to Use | Example |
| --- | --- | --- |
| map | Synchronous transformation returning a single object | Order -> OrderDto |
| flatMap | Transformation returning a Mono or another publisher | Order -> Mono<EntityModel<OrderDto>> |
| zip | Need to wait for multiple independent publishers and combine results | Mono<Link> self + Mono<Link> collection |
| flatMapSequential | Process multiple elements asynchronously while preserving source order | Flux<Order> -> Flux<EntityModel<OrderDto>> |
| collectList | Collect Flux elements into Mono<List<T>> | Building a collection representation from elements |

Example of map for plain data:

~~~java
Mono<OrderDto> dto = orderService.findById(42L)
        .map(order -> new OrderDto(
                order.id(),
                order.status(),
                order.total()
        ));
~~~

Example of flatMap when the assembler builds links asynchronously:

~~~java
Mono<EntityModel<OrderDto>> model = orderService.findById(42L)
        .flatMap(order -> assembler.toModel(order, exchange));
~~~

Example of zip combining two links:

~~~java
Mono<EntityModel<OrderDto>> model = Mono.zip(selfLink, collectionLink)
        .map(links -> EntityModel.of(dto, links.getT1(), links.getT2()));
~~~

Do not call subscribe() inside a controller or assembler to trigger the pipeline yourself. WebFlux subscribes to the publisher returned by the handler. Subscribing manually detaches the work from the request lifecycle, making error handling, cancellation, and HTTP result delivery hard to control.

## 8. Conditional links in a reactive assembler

Hypermedia can advertise operations based on a resource's current state. For example, an order only has a cancel link when status is PENDING. In WebFlux, conditional links are also constructed as Mono<Link>:

~~~java
Mono<Link> cancelLink = order.status().equals("PENDING")
        ? linkTo(
                methodOn(OrderController.class).cancel(order.id()),
                exchange
        ).withRel("cancel").toMono()
        : Mono.empty();
~~~

You can combine the optional link with the required links:

~~~java
return Mono.zip(selfLink, collectionLink)
        .flatMap(links -> cancelLink
                .map(cancel -> EntityModel.of(
                        dto,
                        links.getT1(),
                        links.getT2(),
                        cancel
                ))
                .defaultIfEmpty(EntityModel.of(
                        dto,
                        links.getT1(),
                        links.getT2()
                )));
~~~

This is an illustrative extension; the controller would need a cancel(Long id, ServerWebExchange exchange) method and corresponding endpoint. When the state does not allow cancellation, cancelLink completes empty and the representation contains only the required links.

Omitting the cancel link does not replace authentication or state checks at the endpoint. The server must still re-verify permissions and state when the client sends the request because the resource can change after the representation was created.

## 9. Hypermedia collections and streaming limitations

An important aspect of the reactive assembler API is:

~~~java
Mono<CollectionModel<D>> toCollectionModel(
        Flux<? extends T> entities,
        ServerWebExchange exchange
)
~~~

The result is Mono<CollectionModel<D>>, not Flux<CollectionModel<D>>. To produce a single collection representation with _embedded and collection-level links, elements must be gathered into the collection model before serialization.

This means an input Flux does not automatically turn a HAL response into an infinite stream emitting item by item. CollectionModel suits finite, bounded sets, such as a page of data. For large datasets, paginate or limit item counts before building a CollectionModel.

If the business requirement is a continuous data stream—such as market prices or sensor events—choose an appropriate streaming response type like application/x-ndjson or text/event-stream. You can attach navigational metadata to individual events or provide a separate entry-point resource. Do not try to collect an unbounded stream into a single HAL CollectionModel.

Backpressure allows subscribers to regulate data consumption rates in a reactive pipeline. However, when calling collectList or toCollectionModel, the application must accumulate items to build the complete collection. Backpressure does not eliminate the memory cost of an overly large collection.

## 10. HAL and content negotiation in WebFlux

RepresentationModel can be returned from WebFlux controllers. When a client requests HAL:

~~~http
GET /api/orders/42
Accept: application/hal+json
~~~

The endpoint can declare:

~~~java
@GetMapping(
        value = "/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public Mono<EntityModel<OrderDto>> one(...) {
    // ...
}
~~~

With HAL support configured, Spring serializes EntityModel into JSON containing _links. CollectionModel is serialized as a collection representation, typically using _embedded for elements and _links for collection-level links.

Example response:

~~~json
{
  "id": 42,
  "status": "PENDING",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "https://api.example.com/api/orders/42"
    },
    "orders": {
      "href": "https://api.example.com/api/orders"
    },
    "cancel": {
      "href": "https://api.example.com/api/orders/42/cancellation"
    }
  }
}
~~~

The example above only illustrates HAL structure. Actual URIs are generated from controller mappings and request context. If a client requests a media type the endpoint does not support, Spring WebFlux can return 406 Not Acceptable through content negotiation.

## 11. Reverse proxies and forwarded headers

When an application runs behind a reverse proxy or load balancer, the internal address may differ from the address clients use. Hypermedia links need to reflect the public scheme, host, port, and prefix.

Spring WebFlux provides ForwardedHeaderTransformer to process forwarded headers. You can register a bean:

~~~java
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
~~~

Only enable forwarded header processing when a trusted proxy is configured to overwrite client-supplied headers. Do not blindly trust forwarded headers from public requests because they can alter the host or scheme used to build links.

## 12. Testing with WebTestClient

WebTestClient supports testing WebFlux controllers without sending requests over a real network. Tests should assert status, media type, payload content, and hypermedia links.

Example:

~~~java
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.reactive.server.WebTestClient;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@WebFluxTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerTest {

    @Autowired
    WebTestClient webTestClient;

    @MockBean
    OrderService orderService;

    @Test
    void returnsOrderAsHalRepresentation() {
        when(orderService.findById(42L)).thenReturn(
                Mono.just(new Order(
                        42L,
                        "PENDING",
                        BigDecimal.valueOf(1250000)
                ))
        );

        webTestClient.get()
                .uri("/api/orders/42")
                .accept(MediaTypes.HAL_JSON)
                .exchange()
                .expectStatus().isOk()
                .expectHeader()
                    .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
                .expectBody()
                    .jsonPath("$.id").isEqualTo(42)
                    .jsonPath("$.status").isEqualTo("PENDING")
                    .jsonPath("$._links.self.href")
                        .value(org.hamcrest.Matchers.endsWith(
                                "/api/orders/42"
                        ))
                    .jsonPath("$._links.orders.href").exists();
    }
}
~~~

This is a test slice example; types Order, OrderDto, OrderService, controller, and assembler must reside in application packages. @Import registers the assembler in WebFluxTest, while the service is mocked to control returned publishers.

For a collection endpoint, you can verify:

~~~java
when(orderService.findAll()).thenReturn(Flux.just(
        new Order(42L, "PENDING", BigDecimal.valueOf(1250000)),
        new Order(43L, "PAID", BigDecimal.valueOf(900000))
));

webTestClient.get()
        .uri("/api/orders")
        .accept(MediaTypes.HAL_JSON)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$._embedded.orders.length()").isEqualTo(2)
        .jsonPath("$._embedded.orders[0]._links.self.href").exists()
        .jsonPath("$._links.self.href").exists();
~~~

Additional tests to include:

- Mono.empty() publishers map to 404 if that is the endpoint contract.
- Errors from reactive services map to appropriate HTTP statuses.
- Empty collections still return valid HAL structure and collection links.
- Each item in a collection has a self link.
- Collection-level links point to the right endpoint.
- Conditional links only appear in appropriate states.
- Media types and forwarded headers produce environment-accurate representations.

Beyond WebFluxTest, integration tests with a full application context help verify that reactive repositories, HAL codecs, security configuration, and mappings work together.

## 13. Common mistakes

**Using WebMvcLinkBuilder in a WebFlux controller.** WebMvcLinkBuilder relies on Servlet MVC context. Use WebFluxLinkBuilder to build links from WebFlux mappings and ServerWebExchange.

**Assuming EntityLinks is available for WebFlux.** Standard EntityLinks implementations currently focus on Spring MVC. For WebFlux, use WebFluxLinkBuilder to reference controller mappings or build a custom reactive abstraction suited to your application.

**Using spring-boot-starter-hateoas with WebFlux.** That starter is intended for Spring MVC. With WebFlux, add spring-boot-starter-webflux and the spring-hateoas dependency directly.

**Calling block() to obtain a Link.** WebFluxLinkBuilder returns Mono<Link>. Compose publishers with map, flatMap, or zip instead of blocking.

**Using map when a function returns Mono.** The result becomes a nested publisher. Use flatMap to flatten the stream.

**Calling subscribe() manually in a controller or assembler.** WebFlux manages subscriptions for publishers returned by handlers. Subscribing manually detaches work from the request and pipeline.

**Assuming an input Flux always produces a streaming response.** ReactiveRepresentationModelAssembler.toCollectionModel returns Mono<CollectionModel<D>> and requires a complete collection. Bound item counts or use a dedicated streaming format for unbounded data.

**Using blocking JPA or JDBC on the event loop.** Blocking calls can stall request-handling threads. Use reactive repositories/clients or isolate blocking work with an appropriate strategy.

**Forgetting ServerWebExchange when building links.** The link builder needs WebFlux context to generate accurate URIs. Pass the exchange explicitly or ensure the Reactor Context contains the exchange when using the overload without an exchange parameter.

**Treating links as an authorization mechanism.** Links only advertise navigation possibilities. Endpoints must still authenticate, authorize, and check business state.

## 14. Key takeaways

Reactive representations combine Spring HATEOAS hypermedia models with Reactor publishers. Mono<EntityModel<T>> fits a single resource; Mono<CollectionModel<EntityModel<T>>> fits a complete collection. Flux<T> typically serves as the data source for collections or streams.

ReactiveRepresentationModelAssembler converts a domain object into Mono<RepresentationModel> and can convert Flux<T> into Mono<CollectionModel<D>>. WebFluxLinkBuilder creates links in the ServerWebExchange context; withSelfRel or withRel selects the relation, and toMono() puts the Link into the reactive pipeline.

In controllers, use flatMap when the assembler or subsequent step returns a publisher; use Mono.zip when combining multiple links; avoid block() and manual subscribe(). CollectionModel requires a finite set, so paginate or bound data. For continuous streams, pick a streaming media type and design hypermedia suited to individual events.

Testing with WebTestClient should verify data, media types, resource-level and collection-level links, and empty or error publisher behavior. When deploying behind a proxy, configure ForwardedHeaderTransformer only with trusted proxies so links advertise the address clients actually use.

## References

- [Spring Boot – Spring HATEOAS](https://docs.spring.io/spring-boot/reference/web/spring-hateoas.html)
- [ReactiveRepresentationModelAssembler – Spring HATEOAS API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/ReactiveRepresentationModelAssembler.html)
- [WebFluxLinkBuilder – Spring HATEOAS API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [WebFluxLinkBuilder.WebFluxLink – Spring HATEOAS API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.WebFluxLink.html)
- [Spring WebFlux Reference](https://docs.spring.io/spring-framework/reference/web/webflux.html)
