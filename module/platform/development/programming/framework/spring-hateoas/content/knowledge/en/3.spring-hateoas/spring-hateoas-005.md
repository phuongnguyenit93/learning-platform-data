# Spring WebFlux Integration

Spring HATEOAS can be used with Spring WebFlux to build reactive REST APIs with hypermedia links. The main difference lies in how links are created and representations are assembled: these operations can return Reactor publishers, so they must be composed inside a Mono or Flux stream rather than awaited synchronously.

This lesson focuses on integrating Spring HATEOAS with WebFlux controllers, using WebFluxLinkBuilder and ReactiveRepresentationModelAssembler, returning HAL JSON, handling state-based links, configuring addresses behind a reverse proxy, and testing with WebTestClient. The examples use an order management API; the Order and OrderService types represent the application's domain model and service layer.

## 1. How Do WebFlux and HATEOAS Work Together?

Spring WebFlux is Spring's reactive web framework. Controllers can return:

- Mono<T> when a request produces zero or one result.
- Flux<T> when a request produces a stream of multiple elements.

These publishers are processed according to Reactor's non-blocking model. WebFlux can dispatch many requests without holding a thread waiting on each I/O operation.

Spring HATEOAS adds a hypermedia layer to resource representations. A representation can contain order data along with links such as self, orders, customer, or cancel. When using WebFlux, link creation may require information from the current request and is executed inside the reactive pipeline.

The two parts have distinct responsibilities:

| Component | Responsibility |
|---|---|
| WebFlux controller | Receives requests and returns Mono or Flux |
| Reactive service/repository | Queries or mutates data in publisher form |
| Representation model | Encapsulates public data and Link instances |
| Reactive assembler | Converts domain objects into representations as a Mono |
| WebFluxLinkBuilder | Builds Link instances from WebFlux controller mappings and the current request |
| Hypermedia serializer | Converts RepresentationModel into formats such as HAL JSON |

Spring HATEOAS should not be viewed as a reactive data-access mechanism. It does not replace Reactor, WebFlux, or reactive repositories. Its role is to build hypermedia representations and links while the application maintains a reactive processing flow.

## 2. Preparing Dependencies and Application Configuration

With Spring Boot, the application requires the WebFlux web stack and Spring HATEOAS. Dependency versions should be managed by Spring Boot dependency management:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-webflux</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-hateoas</artifactId>
    </dependency>
</dependencies>
~~~

If a project includes both spring-boot-starter-web and spring-boot-starter-webflux, Spring Boot typically prioritizes Spring MVC configuration. Check the web application type and actual dependencies to ensure the application is running on WebFlux.

In plain Spring configuration, HAL support can be enabled via an annotation:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
public class HypermediaConfiguration {
}
~~~

This annotation registers the components required to serialize representation models in the selected hypermedia format. In a Spring Boot application, check the auto-configuration behavior of your Boot version before adding manual configuration to avoid duplicate registrations.

When an endpoint exposes HAL JSON, clients can send the header:

~~~http
Accept: application/hal+json
~~~

Controllers can also declare the media type explicitly using the MediaTypes.HAL_JSON_VALUE constant. This makes the response contract visible directly in the mapping.

## 3. Using Mono and Flux in Controllers

A WebFlux controller returns publishers instead of waiting for results and returning objects directly. For example, a service can provide these methods:

~~~java
public interface OrderService {
    Mono<Order> findById(UUID id);

    Flux<Order> findFirstPage(int page, int size);

    Mono<Void> cancel(UUID id);
}
~~~

This is an illustrative service contract. In real implementations, data-access methods should use corresponding reactive repositories or reactive clients, such as R2DBC, Reactive MongoDB, or WebClient.

An endpoint for reading an order might start like this:

~~~java
@GetMapping("/{id}")
public Mono<Order> findOne(@PathVariable UUID id) {
    return service.findById(id);
}
~~~

When adding HATEOAS, the return type becomes a Mono of a representation model:

~~~java
@GetMapping("/{id}")
public Mono<EntityModel<OrderRepresentation>> one(@PathVariable UUID id) {
    return service.findById(id)
        .map(order -> EntityModel.of(toRepresentation(order)));
}
~~~

The snippet above only wraps the data in EntityModel without creating links yet. The next section uses WebFluxLinkBuilder to attach links reactively.

For lists, Flux<Order> represents a stream of multiple orders. If the API wants to return a HAL collection resource with _embedded and _links, the items must be assembled into a CollectionModel. Do not assume returning Flux directly will produce a CollectionModel structure; WebFlux can serialize Flux as a stream of elements, but that shape is not equivalent to a HAL collection resource.

## 4. Creating Links with WebFluxLinkBuilder

In Spring MVC, WebMvcLinkBuilder creates Link instances synchronously. For WebFlux, Spring HATEOAS provides WebFluxLinkBuilder in the org.springframework.hateoas.server.reactive package.

Two main methods can be used:

- linkTo(invocation) creates a builder from a proxy controller invocation and looks up ServerWebExchange in the Reactor Context.
- linkTo(invocation, exchange) creates a builder with an explicitly passed ServerWebExchange.

Calling methodOn(...) creates a proxy that records the controller method and parameters needed for the URI. It does not execute the handler's business logic. Basic usage:

~~~java
import org.springframework.hateoas.Link;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

Mono<Link> selfLink =
    linkTo(methodOn(OrderController.class).one(orderId, null))
        .withSelfRel()
        .toMono();
~~~

WebFluxLinkBuilder returns a WebFluxBuilder. After selecting a relation via withSelfRel() or withRel(...), the result is a WebFluxLink; call toMono() to obtain a Mono<Link> and compose it into the pipeline.

In the example, the one handler has an extra ServerWebExchange parameter. The null value in the methodOn call is merely a placeholder for an infrastructure parameter that does not participate in the URI; methodOn records the proxy invocation, while the actual exchange is passed separately when creating the link in the next example.

Example using an explicit exchange:

~~~java
Mono<Link> selfLink =
    linkTo(
        methodOn(OrderController.class).one(orderId, null),
        exchange
    )
    .withSelfRel()
    .toMono();
~~~

When using the overload that does not accept an exchange, WebFluxLinkBuilder checks the Reactor Context to obtain the request's ServerWebExchange. If no exchange is found, the builder may generate a relative URI. The overload with an explicit exchange is useful when the assembler already receives ServerWebExchange as a parameter and wants to specify the link-creation context explicitly.

### 4.1. Why Not Call block()?

The link result is a Mono<Link>, so you should use map, flatMap, zip, or other Reactor operators to compose it into the current stream. Do not call block() to obtain a Link synchronously inside a controller.

Calling block() can force the request-handling thread to wait. If that operation happens on an event-loop thread, it can degrade throughput for other requests and trigger blocking warnings in a reactive environment.

The proper approach:

~~~java
return service.findById(id)
    .flatMap(order -> createModel(order, exchange));
~~~

Here createModel returns Mono<EntityModel<OrderRepresentation>>. The controller simply returns the publisher for WebFlux to subscribe to and orchestrate.

## 5. Assembling Representations with ReactiveRepresentationModelAssembler

Spring HATEOAS provides ReactiveRepresentationModelAssembler<T, D> for cases where a source object must be converted into a representation model as a Mono. This interface resides in the org.springframework.hateoas.server.reactive package.

Unlike the synchronous RepresentationModelAssembler, the reactive assembler's toModel method takes an additional ServerWebExchange parameter and returns Mono<D>. The interface also provides toCollectionModel accepting a source Flux and returning Mono<CollectionModel<D>>.

Example DTO:

~~~java
import java.math.BigDecimal;
import java.util.UUID;

public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

The assembler creates self, orders, and cancel links. The cancel link only appears when the order state permits the operation:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.Link;
import org.springframework.hateoas.server.reactive.ReactiveRepresentationModelAssembler;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@Component
public class OrderModelAssembler implements
        ReactiveRepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public Mono<EntityModel<OrderRepresentation>> toModel(
            Order order, ServerWebExchange exchange) {

        var body = new OrderRepresentation(
            order.getId(),
            order.getStatus().name(),
            order.getTotal()
        );

        Mono<Link> self = linkTo(
                methodOn(OrderController.class).one(order.getId(), null),
                exchange
            )
            .withSelfRel()
            .toMono();

        Mono<Link> orders = linkTo(
                methodOn(OrderController.class).all(null),
                exchange
            )
            .withRel("orders")
            .toMono();

        Mono<Link> cancel = order.canCancel()
            ? linkTo(
                    methodOn(OrderController.class).cancel(order.getId()),
                    exchange
                )
                .withRel("cancel")
                .toMono()
            : Mono.empty();

        return Mono.zip(self, orders)
            .flatMap(links -> {
                var model = EntityModel.of(
                    body,
                    links.getT1(),
                    links.getT2()
                );

                return cancel
                    .map(link -> {
                        model.add(link);
                        return model;
                    })
                    .defaultIfEmpty(model);
            });
    }
}
~~~

Here, Mono.zip combines the two mandatory links. The cancel link is an optional publisher: if the order can be cancelled, the publisher emits a Link and the assembler adds it to the model; otherwise, Mono.empty() causes defaultIfEmpty to return the model without the cancel relation.

For the ServerWebExchange parameter in methodOn, null serves as a placeholder because the proxy invocation is only used to describe the mapping. The actual exchange object is passed to the linkTo overload to construct URIs based on the current request.

The assembler takes an Order and builds an OrderRepresentation, preventing internal entities from being serialized directly. Link creation also stays inside the same reactive pipeline, making it straightforward to combine additional permission checks or related data if needed.

### 5.1. Using the Assembler for a Collection

ReactiveRepresentationModelAssembler comes with a toCollectionModel method that accepts a Flux and a ServerWebExchange. It converts each item into a representation and wraps them in a CollectionModel:

~~~java
Mono<CollectionModel<EntityModel<OrderRepresentation>>> collection =
    assembler.toCollectionModel(orders, exchange);
~~~

CollectionModel can carry collection-level links. After the assembler builds it, the controller can add self:

~~~java
return assembler.toCollectionModel(orders, exchange)
    .flatMap(model ->
        linkTo(methodOn(OrderController.class).all(null), exchange)
            .withSelfRel()
            .toMono()
            .map(model::add)
    );
~~~

In the example, orders is a Flux<Order> already bounded in size by the service. For large datasets, paginate or use a cursor to cap the number of items in a single response. Avoid collecting an unbounded dataset just to build a CollectionModel.

If the representation needs relations for the next or previous page, build links from actual page metadata and only publish applicable links. Clients should follow those relations rather than assembling query strings themselves.

## 6. Integrating the Assembler into a WebFlux Controller

The following controller combines a reactive service, an assembler, and WebFluxLinkBuilder:

~~~java
import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

import java.util.UUID;

import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService service,
            OrderModelAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    public Mono<EntityModel<OrderRepresentation>> one(
            @PathVariable UUID id,
            ServerWebExchange exchange) {

        return service.findById(id)
            .switchIfEmpty(Mono.error(new OrderNotFoundException(id)))
            .flatMap(order -> assembler.toModel(order, exchange));
    }

    @GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
    public Mono<CollectionModel<EntityModel<OrderRepresentation>>> all(
            ServerWebExchange exchange) {

        var orders = service.findFirstPage(0, 20);

        return assembler.toCollectionModel(orders, exchange)
            .flatMap(model ->
                linkTo(methodOn(OrderController.class).all(null), exchange)
                    .withSelfRel()
                    .toMono()
                    .map(model::add)
            );
    }

    @PostMapping("/{id}/cancellation")
    public Mono<ResponseEntity<Void>> cancel(@PathVariable UUID id) {
        return service.cancel(id)
            .thenReturn(ResponseEntity.noContent().build());
    }
}
~~~

OrderNotFoundException is an illustrative business exception; the application should map it to HTTP 404 using an exception handler. If a service emits Mono.empty() for a nonexistent resource, the controller needs to define explicit semantics instead of unintentionally returning an empty response.

The all() method retrieves a bounded collection from the service, calls toCollectionModel, and adds the self link. The one() method looks up the order and converts it into an EntityModel. Both endpoints expose HAL JSON.

This example assumes the Order, OrderService, and OrderNotFoundException types are defined in the application. They are not classes provided by Spring HATEOAS.

## 7. HAL JSON and Action Links in WebFlux

RepresentationModel can be returned directly from a WebFlux controller. When a client requests HAL JSON, Spring HATEOAS places links in the _links section and represents collection items under _embedded.

Order example:

~~~json
{
  "id": "ORD-42",
  "status": "PROCESSING",
  "total": 125000,
  "_links": {
    "self": {
      "href": "/orders/ORD-42"
    },
    "orders": {
      "href": "/orders"
    },
    "cancel": {
      "href": "/orders/ORD-42/cancellation"
    }
  }
}
~~~

Order collection example:

~~~json
{
  "_embedded": {
    "orders": [
      {
        "id": "ORD-42",
        "status": "PROCESSING",
        "total": 125000,
        "_links": {
          "self": {
            "href": "/orders/ORD-42"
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
~~~

The relation name of elements inside _embedded must be controlled as part of the API contract. You can use @Relation on the representation type to specify itemRelation and collectionRelation when stable names are needed.

The cancel link is conditionally created according to business state. If operation permissions depend on the user, the assembler can combine the order state with authentication information in the reactive security context before deciding whether to advertise the link. Regardless of whether the link appears, the cancel endpoint must still re-verify permissions and state when receiving a request.

### 7.1. Affordances

A Link tells the client that it can navigate to a URI under a given relation. An affordance adds a description of an operation the server offers at that link, such as updating or cancelling a resource. With WebFlux, WebFluxLinkBuilder.WebFluxLink supports adding affordances during link creation:

~~~java
var self = linkTo(
        methodOn(OrderController.class).one(orderId, null),
        exchange
    )
    .withSelfRel()
    .andAffordance(methodOn(OrderController.class).cancel(orderId));

Mono<Link> selfWithCancelAffordance = self.toMono();
~~~

This is a structural example; the affordance operation must point to an actual handler with an appropriate mapping and request/response types. The selected media type determines how affordance metadata is represented. Basic HAL primarily exposes URIs and relations; if clients need form or operation input metadata, consider HAL-FORMS or a media type with corresponding affordance support.

## 8. Reactor Context and Link Addresses

WebFluxLinkBuilder.linkTo(invocation) looks up ServerWebExchange in the Reactor Context. This mechanism allows the link builder to retrieve current request details without passing the exchange through every layer of the application.

This also means where a link is built affects the outcome. Create links inside the reactive pipeline tied to the request. If you invoke the builder during singleton initialization, inside a background task without a request context, or after detaching the stream by subscribing separately, the builder may fail to find the exchange and produce a relative URI.

If the assembler already receives ServerWebExchange, you can use the linkTo(invocation, exchange) overload as shown earlier. This makes clear which request is used to build the URI and simplifies testing.

### 8.1. Running Behind a Reverse Proxy

In deployment environments, a WebFlux application may run at an internal address such as http://service:8080 while clients access it through a gateway's HTTPS domain. If links are generated from internal connection details, responses may contain a host, scheme, or port that does not match the public address.

Spring WebFlux provides ForwardedHeaderTransformer to process forwarded headers from proxies. You can register a bean:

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

Only enable forwarded header processing when trusted proxy infrastructure strips or overwrites client-supplied headers. If an application trusts forwarded headers from arbitrary sources, callers can manipulate the host or scheme used to generate links. Proxy and transformer configuration must be treated as part of the API deployment.

## 9. Integrating Authorization and State in Reactive Flows

In a reactive API, deciding which links to advertise may depend on multiple asynchronous data sources: order status, user permissions, quotas, or workflow state.

Do not call a blocking function to fetch the current user or check permissions directly inside the assembler. Compose the corresponding publishers instead. Conceptual example:

~~~java
Mono<Boolean> canCancel =
    authorizationService.canCancel(currentUser, order);

return canCancel.flatMap(allowed -> {
    if (!allowed || !order.canCancel()) {
        return Mono.just(modelWithoutCancel);
    }

    return cancelLink(exchange)
        .map(link -> {
            modelWithoutCancel.add(link);
            return modelWithoutCancel;
        });
});
~~~

currentUser, authorizationService, modelWithoutCancel, and cancelLink are illustrative components. In a reactive Spring Security application, SecurityContext information is retrieved via ReactiveSecurityContextHolder. Do not use synchronous SecurityContextHolder to read the security context inside a reactive flow.

Links only reflect the actions the server is advertising at the time the representation is built. They are not authorization tokens. The server must always authenticate, authorize, and re-check business conditions when the request executing the action arrives.

## 10. Pagination and Response Size

A Flux can emit many elements, whereas a HAL CollectionModel is typically serialized as a finite collection representation. Fetching all data and converting it into a CollectionModel can cause memory usage to grow with element count and increase response generation time.

Several ways to keep this under control:

- Cap records per request using a page size or cursor.
- Build CollectionModel only for bounded result sets.
- Generate next, prev, first, or last links based on actual pagination metadata.
- Keep list responses lean; embed related data only when clients truly need it.
- For large continuous data streams, choose an appropriate streaming protocol and format instead of trying to wrap the entire stream in a CollectionModel.

Reactive repositories typically return Flux or Mono and do not necessarily provide a Page type like synchronous repositories. Pagination may require custom queries, cursors, or a service orchestrating both data queries and total counts. Design response boundaries clearly before constructing navigation links.

## 11. Testing with WebTestClient

WebTestClient is the appropriate testing tool for Spring WebFlux. You can verify status codes, content types, data fields, and relations in HAL JSON without calling block() in application code.

Example testing the order endpoint:

~~~java
webTestClient.get()
    .uri("/orders/{id}", orderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectHeader()
        .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
    .expectBody()
    .jsonPath("$.id").isEqualTo(orderId.toString())
    .jsonPath("$._links.self.href").exists()
    .jsonPath("$._links.orders.href").exists()
    .jsonPath("$._links.cancel.href").exists();
~~~

Testing the case where an order is already delivered and has no cancel link:

~~~java
webTestClient.get()
    .uri("/orders/{id}", deliveredOrderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$._links.self.href").exists()
    .jsonPath("$._links.cancel").doesNotExist();
~~~

For the list endpoint, verify _embedded.orders, each item's self link, and the collection-level self link. If the API is paginated, verify that next or prev appears only when the corresponding page condition holds.

If you need to decode responses into Spring HATEOAS types such as EntityModel or CollectionModel, you can apply HypermediaWebTestClientConfigurer to WebTestClient. When only testing the external JSON contract, JSONPath is usually sufficient and keeps tests focused on the structure clients observe.

Verify relations and navigation semantics rather than hardcoding the full host in every test. Public addresses can vary by context path, reverse proxy, or environment configuration. Dedicated tests for ForwardedHeaderTransformer should verify that host and scheme are handled properly under trusted proxy configuration.

## 12. Common Integration Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using WebMvcLinkBuilder in a WebFlux controller | Links may depend on servlet request context and not fit the reactive stack | Use WebFluxLinkBuilder |
| Calling block() to retrieve a Link | Interrupts the non-blocking flow and can block the event loop | Use toMono(), map, flatMap, or zip |
| Building links outside request context without passing exchange | Builder may produce relative URIs or lack request context | Build links inside the pipeline or pass ServerWebExchange |
| Returning Flux directly while expecting a HAL CollectionModel | Response shape lacks the expected collection resource structure | Use ReactiveRepresentationModelAssembler.toCollectionModel |
| Collecting an entire dataset into one collection | Large responses can consume excessive memory | Bound results with pagination or cursors |
| Using blocking repositories on the event loop | Thread starvation and reduced throughput | Use reactive repositories/clients or isolate blocking work safely |
| Checking conditions only when building links | Stale requests can still be sent after state changes | Re-verify permissions and conditions at the executing endpoint |
| Trusting all forwarded headers | Clients can spoof the origin address in links | Process headers only from trusted reverse proxies |

Another note: Spring HATEOAS provides ReactiveRepresentationModelAssembler for WebFlux. The traditional EntityLinks SPI is not provided out of the box for WebFlux applications in the same way as for Spring MVC; if you need link lookup by entity type, check the capabilities of your version or build an abstraction suitable for the reactive pipeline.

## 13. Implementation Workflow

When integrating Spring HATEOAS into an existing WebFlux API, you can proceed in this order:

1. Confirm the application runs on WebFlux and uses compatible dependencies.
2. Define representation DTOs and the model types to return.
3. Use WebFluxLinkBuilder to build links from controller mappings.
4. Use ReactiveRepresentationModelAssembler when asynchronous transformation or multiple links are needed.
5. Return Mono<EntityModel<T>> for single resources and Mono<CollectionModel<D>> for HAL collections.
6. Bound collection sizes and generate pagination links from query state.
7. Combine business state and reactive permissions when advertising actions.
8. Configure forwarded headers when deploying behind a trusted proxy.
9. Use WebTestClient to verify content, relations, media types, and cases where actions are unavailable.

Once complete, the API preserves WebFlux's non-blocking processing flow while still delivering navigable hypermedia representations. Clients read resource state, follow relations to discover related resources, and recognize actions advertised by the server. The server retains final authority by authenticating and validating conditions on every request.

## References

- [Spring HATEOAS Reference Documentation](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [WebFluxLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [ReactiveRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/ReactiveRepresentationModelAssembler.html)
- [SimpleReactiveRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/SimpleReactiveRepresentationModelAssembler.html)
