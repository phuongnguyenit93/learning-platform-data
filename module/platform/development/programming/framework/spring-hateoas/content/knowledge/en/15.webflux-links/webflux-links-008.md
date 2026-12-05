# Testing WebFlux links

In Spring WebFlux, hypermedia links are built inside a reactive stream and typically depend on the current request. Therefore, testing links requires verifying both the URI, the relation, and how Spring WebFlux propagates request context through Reactor Context. A link may be right when created with an explicit ServerWebExchange yet become a relative URI if created outside a request context.

Spring HATEOAS provides WebFluxLinkBuilder to build Link instances from WebFlux controller mappings and ReactiveRepresentationModelAssembler to convert domain objects into Mono-wrapped representation models. WebTestClient lets you test controller HTTP responses without starting a real server; HypermediaWebTestClientConfigurer registers encoders/decoders to decode HAL responses into EntityModel and CollectionModel types.

This lesson guides testing links at three levels: testing link-building publishers, testing assemblers, and testing endpoints with WebTestClient. It also covers URI templates, state-dependent optional links, error handling, request context, HAL JSON, and common mistakes when testing reactive APIs.

## 1. What should WebFlux link tests verify?

A WebFlux endpoint can return Mono<EntityModel<T>> for a single resource or Mono<CollectionModel<D>> for a collection. Links are built inside the processing flow and may depend on the request URI, scheme, host, context path, and business state.

Required assertion groups:

| Component | What to Verify |
|---|---|
| Relation | Link has the expected relation such as self, orders, customer, or cancel |
| Href | URI points to the right handler and includes accurate path variables |
| Request context | Link uses the appropriate request scheme, host, and base path |
| URI template | Variable names and templated flag match the contract |
| HAL | Response has the right media type and hypermedia structure |
| Business conditions | Action links only appear when permitted |
| Reactive behavior | Publishers complete properly without unintended subscribe or block calls |
| HTTP errors | Missing resources or failed operations map to appropriate statuses |

Do not verify only status 200 or the mere presence of the _links property. A response may return the expected status while missing links, using wrong relations, or emitting href values pointing to internal addresses unreachable from clients.

## 2. WebFluxLinkBuilder and request context

WebFluxLinkBuilder resides in the org.springframework.hateoas.server.reactive package. It creates Link instances from simulated calls to controller methods.

There are two ways to obtain request context:

- linkTo(invocation) looks up ServerWebExchange in the Reactor Context. If no exchange is present, the builder may generate a relative URI.
- linkTo(invocation, exchange) uses an explicitly passed ServerWebExchange.

Example controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    @GetMapping("/{id}")
    public Mono<EntityModel<OrderRepresentation>> one(
            @PathVariable UUID id,
            ServerWebExchange exchange) {
        // Find the order and create the representation
    }
}
~~~

Creating a self link with an explicit exchange:

~~~java
Mono<Link> self = linkTo(
        methodOn(OrderController.class).one(orderId, null),
        exchange
    )
    .withSelfRel()
    .toMono();
~~~

methodOn(...) records the handler method and parameters needed for the mapping; it does not execute controller business logic. The exchange parameter in the simulated call serves as a placeholder because the real exchange is passed separately to linkTo(...).

Static imports can be used:

~~~java
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;
~~~

WebFluxLinkBuilder returns a WebFluxBuilder. After choosing a relation via withSelfRel() or withRel(...), the result is a WebFluxLink. Call toMono() to obtain Mono<Link> and compose it into the reactive pipeline.

## 3. Testing WebFluxLinkBuilder in isolation with StepVerifier

When you need to test link creation on its own, you can create a MockServerWebExchange and pass it directly to linkTo(...). This keeps the test independent of a real HTTP server.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.Link;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.ServerWebExchange;
import reactor.test.StepVerifier;

import java.util.UUID;
import reactor.core.publisher.Mono;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.linkTo;
import static org.springframework.hateoas.server.reactive.WebFluxLinkBuilder.methodOn;

class OrderLinkBuilderTest {

    @Test
    void createsSelfLinkFromHandlerMapping() {
        UUID id = UUID.fromString(
            "7f2d8a6e-3f16-4f41-9a73-1f0b4e6c9a20"
        );

        MockServerHttpRequest request =
            MockServerHttpRequest.get(
                "https://api.example.test/orders"
            ).build();

        ServerWebExchange exchange =
            MockServerWebExchange.from(request);

        Mono<Link> self = linkTo(
                methodOn(OrderController.class).one(id, null),
                exchange
            )
            .withSelfRel()
            .toMono();

        StepVerifier.create(self)
            .assertNext(link -> {
                assertThat(link.getRel())
                    .isEqualTo(IanaLinkRelations.SELF);
                assertThat(link.getHref())
                    .endsWith("/orders/" + id);
            })
            .verifyComplete();
    }
}
~~~

The test verifies two properties: the self relation and an href containing the expected path variable. You can also assert the scheme and host if they are part of the test target:

~~~java
assertThat(link.getHref())
    .startsWith("https://api.example.test/");
~~~

MockServerWebExchange helps test the overload accepting an explicit exchange. It does not replace integration tests with WebTestClient, because this unit test does not verify controller, serializer, and message codec interaction.

When merely verifying that a publisher produces the right link, StepVerifier is better suited than calling block() in tests. In WebFlux application code, never call block() to wait for links; keep using map, flatMap, zip, or other Reactor operators.

## 4. Testing links that retrieve exchange from Reactor Context

Some controllers build links using the overload without passing an exchange:

~~~java
Mono<Link> self = linkTo(
        methodOn(OrderController.class).one(orderId, null)
    )
    .withSelfRel()
    .toMono();
~~~

In this case, WebFluxLinkBuilder looks up ServerWebExchange in the Reactor Context. When no exchange is found, the API may generate a relative URI. Therefore, do not write unit tests calling linkTo(...) outside a request context and expect the result to include the public host.

The right way to test this is by calling the endpoint through WebTestClient. WebFlux establishes the request context during request handling; the test can assert the resulting links in the response.

If an assembler accepts ServerWebExchange, passing the exchange explicitly usually makes the dependency clearer and easier to test directly. If the application intentionally relies on Reactor Context, write integration tests demonstrating that links are built properly during real requests.

Never manually subscribe to a publisher inside a controller or assembler to extract a link and attach it to a model. A separate subscribe() call detaches work from the request lifecycle, loses request context, and can cause the response to return before link building completes.

## 5. Organizing reactive assemblers for testability

ReactiveRepresentationModelAssembler<T, D> is the reactive counterpart of RepresentationModelAssembler. Its toModel method takes a source object along with ServerWebExchange and returns Mono<D>. Its toCollectionModel method takes a source Flux and returns Mono<CollectionModel<D>>.

Example DTO:

~~~java
public record OrderRepresentation(
    UUID id,
    String status,
    BigDecimal total
) {}
~~~

Assembler creating self and orders links:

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
        ReactiveRepresentationModelAssembler<
            Order, EntityModel<OrderRepresentation>> {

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

        return Mono.zip(self, orders)
            .map(links -> EntityModel.of(
                body,
                links.getT1(),
                links.getT2()
            ));
    }
}
~~~

In this example, handlers one and all accept ServerWebExchange. Passing null in methodOn(...) acts as a placeholder for the infrastructure parameter; the real exchange is passed to linkTo(...).

You can test the assembler in isolation using MockServerWebExchange and StepVerifier:

~~~java
@Test
void assemblesOrderWithSelfAndCollectionLinks() {
    Order order = sampleOrder();

    ServerWebExchange exchange = MockServerWebExchange.from(
        MockServerHttpRequest.get(
            "https://api.example.test/orders"
        ).build()
    );

    StepVerifier.create(assembler.toModel(order, exchange))
        .assertNext(model -> {
            assertThat(model.getContent().id())
                .isEqualTo(order.getId());
            assertThat(model.hasLink(IanaLinkRelations.SELF))
                .isTrue();
            assertThat(model.hasLink("orders"))
                .isTrue();
        })
        .verifyComplete();
}
~~~

StepVerifier belongs to the reactor-test module, usually declared with test scope. When using @WebFluxTest, regular components such as assemblers are not necessarily scanned automatically; include them in the test using @Import or an appropriate slice configuration.

Assembler tests are ideal for verifying data conversion and link sets. They do not verify HAL JSON or HTTP statuses; those aspects must be tested at the endpoint level.

## 6. Testing conditional action links

An action link can depend on resource state and user permissions. For example, newly created or processing orders can be cancelled, while delivered orders cannot.

The assembler can create the cancel link as an optional publisher:

~~~java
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
~~~

When canCancel() is true, the publisher emits a link and the model receives the cancel relation. When the condition is false, Mono.empty() causes defaultIfEmpty to return the model without that link.

You should write two separate tests:

~~~java
@Test
void includesCancelWhenOrderCanBeCancelled() {
    Order order = orderInProcessingState();

    StepVerifier.create(assembler.toModel(order, exchange))
        .assertNext(model ->
            assertThat(model.hasLink("cancel")).isTrue()
        )
        .verifyComplete();
}

@Test
void omitsCancelWhenOrderCannotBeCancelled() {
    Order order = deliveredOrder();

    StepVerifier.create(assembler.toModel(order, exchange))
        .assertNext(model ->
            assertThat(model.hasLink("cancel")).isFalse()
        )
        .verifyComplete();
}
~~~

If the action also depends on user permissions, tests must provide an appropriate reactive SecurityContext or mock the authorization abstraction used by the assembler. Links only reflect actions the server advertises when creating the response; the endpoint must still verify permissions and state upon receiving a request.

## 7. Setting up WebTestClient for hypermedia

WebTestClient is the HTTP client for testing WebFlux applications. It can be bound to a controller, an ApplicationContext, or a running server.

With Spring HATEOAS, if you only check raw JSON then JSONPath may suffice. If you want to decode responses into EntityModel or CollectionModel, you must register encoders and decoders supporting hypermedia.

Spring HATEOAS provides HypermediaWebTestClientConfigurer in the org.springframework.hateoas.config package. This configurer registers the necessary Jackson encoders/decoders for hypermedia.

With Spring Boot, you can configure the builder:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class OrderWebFluxLinkTests {

    @Autowired
    WebTestClient.Builder builder;

    @Autowired
    HypermediaWebTestClientConfigurer configurer;

    private WebTestClient client;

    @BeforeEach
    void setUp() {
        client = builder.apply(configurer).build();
    }
}
~~~

If the application has not auto-configured hypermedia, enable the desired format, such as HAL:

~~~java
@Configuration
@EnableHypermediaSupport(
    type = EnableHypermediaSupport.HypermediaType.HAL
)
class HypermediaConfiguration {
}
~~~

In a Spring Boot project that already has auto-configuration for Spring HATEOAS, check the existing configuration before adding EnableHypermediaSupport manually.

WebTestClient is an immutable value type. Keep the instance created from the builder with the configurer applied; do not assume mutating the builder or an old client automatically updates already-built instances.

## 8. Testing HAL responses with JSONPath

The simplest approach is to inspect the JSON response received by the client:

~~~java
client.get()
    .uri("/orders/{id}", orderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectHeader()
        .contentTypeCompatibleWith(MediaTypes.HAL_JSON)
    .expectBody()
    .jsonPath("$.id").isEqualTo(orderId.toString())
    .jsonPath("$._links.self.href").exists()
    .jsonPath("$._links.orders.href").exists();
~~~

Verify the cancel link when the order is eligible for cancellation:

~~~java
client.get()
    .uri("/orders/{id}", processingOrderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$._links.cancel.href").exists();
~~~

And verify the link does not appear when the order has been delivered:

~~~java
client.get()
    .uri("/orders/{id}", deliveredOrderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$._links.cancel").doesNotExist();
~~~

JSONPath checks the exact external structure seen by clients. This is a good choice when the test goal is to guard relation names, href values, and media types without decoding the response into Java objects.

## 9. Decoding HAL into EntityModel and CollectionModel

When you want to assert using the Spring HATEOAS API, use TypeReferences to preserve generic type information when decoding the response.

Single resource example:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.hateoas.server.core.TypeReferences;

client.get()
    .uri("/orders/{id}", orderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody(
        new TypeReferences.EntityModelType<OrderRepresentation>() {}
    )
    .consumeWith(result -> {
        EntityModel<OrderRepresentation> model =
            result.getResponseBody();

        assertThat(model).isNotNull();
        assertThat(model.getContent().id()).isEqualTo(orderId);
        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
    });
~~~

Collection example:

~~~java
client.get()
    .uri("/orders")
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody(
        new TypeReferences.CollectionModelType<
            EntityModel<OrderRepresentation>>() {}
    )
    .consumeWith(result -> {
        CollectionModel<EntityModel<OrderRepresentation>> model =
            result.getResponseBody();

        assertThat(model).isNotNull();
        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
        assertThat(model.getContent()).isNotEmpty();
    });
~~~

TypeReferences.EntityModelType and CollectionModelType are convenient ParameterizedTypeReference utilities from Spring HATEOAS. They preserve generic types when decoding JSON, instead of passing raw EntityModel.class or CollectionModel.class and losing the concrete content type.

When testing empty collections, replace isNotEmpty() with isEmpty() and confirm the self link is still advertised if that is part of the endpoint contract. If the application uses a RepresentationModelProcessor for empty collections, verify the processor is also applied for the configured fallback type.

## 10. Testing endpoints with directly bound WebTestClient

You do not always need to boot the entire application to test a controller. You can bind WebTestClient to an ApplicationContext configured with WebFlux:

~~~java
WebTestClient client = WebTestClient
    .bindToApplicationContext(context)
    .build()
    .mutateWith(configurer);
~~~

This creates a WebHandler chain from the ApplicationContext and lets you test controllers, filters, codecs, and related configuration in a mock request/response environment.

You can also bind directly to a controller:

~~~java
WebTestClient client = WebTestClient
    .bindToController(new OrderController(service, assembler))
    .build();
~~~

Direct binding suits narrow tests, but you must supply required dependencies and hypermedia configuration yourself. If you need to test Spring Security, forwarded headers, filters, or application-wide codec setup, bind to the ApplicationContext or run tests against a real server.

Different test levels have different scopes:

| Setup | Appropriate Scope |
|---|---|
| StepVerifier with assembler | Verifies publishers, models, and links |
| WebTestClient.bindToController | Verifies a controller with minimal mock infrastructure |
| WebTestClient.bindToApplicationContext | Verifies controllers with the context's WebFlux configuration |
| @SpringBootTest + WebTestClient | Broader integration testing, optionally with a real server |
| WebTestClient.bindToServer | End-to-end testing over HTTP against a running application |

Choose the test level based on the risk you need to verify. You do not need a full server for every case if the bug risk is isolated to assembler logic.

## 11. Testing URI templates and query links

Search links can include URI templates so clients can fill in query parameters:

~~~java
Mono<Link> search = linkTo(
        methodOn(OrderController.class).search(null, null),
        exchange
    )
    .withRel("search")
    .toMono();
~~~

The snippet above illustrates template creation in a reactive context. In application code, keep the result as Mono<Link> and compose it into the pipeline. In tests, use StepVerifier or inspect the template after the endpoint returns a response; never call block() in controllers or assemblers.

Example verification via WebTestClient:

~~~java
client.get()
    .uri("/orders")
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$._links.search.templated").isEqualTo(true)
    .jsonPath("$._links.search.href").exists();
~~~

If you want to verify variable names, decode the model or extract href from the JSON response and check the advertised template variables. Then expand the template with concrete values and send a follow-up request to confirm the endpoint accepts the query properly.

Do not assume passing null for every methodOn argument always produces URI templates for all parameter types. Verify that the mapping, request parameter annotations, and URI contributors actually produce the expected template.

## 12. Testing errors and HTTP status codes

Links only help clients navigate; endpoints must still return proper status codes if a resource does not exist or an operation is invalid.

Example controller:

~~~java
@GetMapping("/{id}")
public Mono<EntityModel<OrderRepresentation>> one(
        @PathVariable UUID id,
        ServerWebExchange exchange) {

    return service.findById(id)
        .switchIfEmpty(Mono.error(new OrderNotFoundException(id)))
        .flatMap(order -> assembler.toModel(order, exchange));
}
~~~

If the service returns Mono.empty(), switchIfEmpty turns that case into a domain error. An exception handler can map the error to HTTP 404.

Test:

~~~java
client.get()
    .uri("/orders/{id}", missingOrderId)
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isNotFound();
~~~

Other cases should be tested accordingly:

- 400 when query parameters or request bodies are invalid.
- 401/403 when authentication or authorization fails.
- 404 when a single resource does not exist.
- 409 when an operation conflicts with business state.
- 5xx when unexpected errors occur and are handled per application policy.

Do not return an empty EntityModel with HTTP 200 just to keep a hypermedia response. If a resource does not exist, the status must accurately reflect the outcome of the request.

## 13. Testing request context and reverse proxies

WebFluxLinkBuilder can build URIs from ServerWebExchange. When an application runs behind a reverse proxy, the service's internal URI may differ from the address clients access.

Verify the following items when they are part of deployment configuration:

- Whether the public scheme is HTTPS or HTTP.
- Host and port advertised in href.
- Gateway context path or prefix.
- Forwarded or X-Forwarded-* headers processed according to trusted configuration.
- Links do not accidentally contain internal container or service hostnames.

You can use WebTestClient with forwarded request headers in integration tests to confirm links match application configuration. However, do not trust arbitrary headers sent by clients. The reverse proxy must strip or overwrite untrusted forwarded headers before forwarding requests to the application.

For tests using MockServerWebExchange, set the target request URI properly and pass the exchange explicitly to WebFluxLinkBuilder. For end-to-end tests, configure filters or transformers to match the deployment environment and inspect actual href values in HAL responses.

## 14. Testing collections and finite publishers

A reactive controller can return Flux<T>, whereas a HAL collection resource typically requires a finite CollectionModel. ReactiveRepresentationModelAssembler.toCollectionModel(...) takes a source Flux and returns Mono<CollectionModel<D>>.

Example:

~~~java
@GetMapping
public Mono<CollectionModel<EntityModel<OrderRepresentation>>> all(
        ServerWebExchange exchange) {

    Flux<Order> orders = service.findFirstPage(0, 20);

    return assembler.toCollectionModel(orders, exchange)
        .flatMap(model ->
            linkTo(methodOn(OrderController.class).all(null), exchange)
                .withSelfRel()
                .toMono()
                .map(model::add)
        );
}
~~~

In tests, verify the response contains the expected collection size and collection-level links:

~~~java
client.get()
    .uri("/orders")
    .accept(MediaTypes.HAL_JSON)
    .exchange()
    .expectStatus().isOk()
    .expectBody(
        new TypeReferences.CollectionModelType<
            EntityModel<OrderRepresentation>>() {}
    )
    .consumeWith(result -> {
        var model = result.getResponseBody();

        assertThat(model).isNotNull();
        assertThat(model.hasLink(IanaLinkRelations.SELF)).isTrue();
        assertThat(model.getContent()).hasSize(2);
    });
~~~

If a Flux can emit a large number of items, bound it with pagination or a cursor before converting it into a CollectionModel. Never collect an infinite stream into a collection just to build a HAL response.

For continuous event streams such as Server-Sent Events, test streaming using FluxExchangeResult and StepVerifier. This is a different streaming contract from a standard HAL collection resource; do not use CollectionModel to wrap an unbounded stream.

## 15. Common mistakes when testing WebFlux links

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using WebMvcLinkBuilder in WebFlux | Fails to use the reactive request context properly | Use WebFluxLinkBuilder |
| Calling linkTo(...) outside request context expecting absolute URIs | Builder may return relative URIs | Pass ServerWebExchange or test through WebTestClient |
| Calling block() in controllers/assemblers | Blocks the reactive execution thread | Use toMono(), map, flatMap, or zip |
| Calling subscribe() manually to get links | Detaches work from request lifecycle and can lose context | Return the publisher for WebFlux to coordinate |
| Not configuring HypermediaWebTestClientConfigurer | Cannot decode HAL into EntityModel/CollectionModel | Apply the configurer to WebTestClient |
| Checking only HTTP 200 status | Misses missing or incorrect links | Verify relation, href, and media type |
| Checking only JSONPath | Does not verify model decoding with generic types | Add TypeReferences tests when needed |
| Testing only the assembler | Misses serializer or content negotiation errors | Add WebTestClient integration tests |
| Using unbounded Mono/Flux for CollectionModel | Response never completes or holds data too long | Bound collections or use a streaming protocol |
| Trusting forwarded headers from all sources | Href values may have spoofed host/scheme | Trust only controlled proxies |

## 16. Checklist for a WebFlux link test suite

Before completing a Spring HATEOAS endpoint on WebFlux, confirm:

1. Links are created using WebFluxLinkBuilder.
2. Links use the proper ServerWebExchange or obtain it from Reactor Context during requests.
3. The self relation and business relations have accurate names.
4. Href values contain accurate path variables and query parameters.
5. URI templates have accurate variables and templated state.
6. Assemblers return a Mono of a representation model and do not block.
7. Action links appear or disappear according to state and permissions.
8. WebTestClient receives the HAL JSON media type as specified by the contract.
9. HypermediaWebTestClientConfigurer is applied when decoding into models.
10. Tests cover both JSONPath and TypeReferences when both external structure and Java types need protection.
11. Collections are bounded; infinite streams are tested as streaming protocols.
12. Request context, context path, and forwarded headers are tested against deployment configuration.
13. Missing resources and authorization errors return appropriate HTTP statuses.

Testing WebFlux links needs to cover both the reactive pipeline and the HTTP contract clients receive. StepVerifier helps test publishers and assemblers; WebTestClient tests controllers, request context, serializers, and media types. By testing relations, href values, action conditions, and HAL decoding together, an API can evolve mappings while preserving clear navigation for clients.

## References

- [Spring HATEOAS Reference Documentation – Configuring WebTestClient instances](https://docs.spring.io/spring-hateoas/docs/current/reference/html/)
- [WebFluxLinkBuilder API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/WebFluxLinkBuilder.html)
- [ReactiveRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/ReactiveRepresentationModelAssembler.html)
- [SimpleReactiveRepresentationModelAssembler API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/reactive/SimpleReactiveRepresentationModelAssembler.html)
- [HypermediaWebTestClientConfigurer API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaWebTestClientConfigurer.html)
- [TypeReferences API](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/server/core/TypeReferences.html)
- [Spring Framework WebTestClient Reference](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
