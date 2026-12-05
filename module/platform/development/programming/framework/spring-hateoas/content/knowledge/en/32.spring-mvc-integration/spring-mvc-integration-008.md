# MockMvc with HATEOAS

When a Spring MVC controller returns `EntityModel`, `CollectionModel`, or `PagedModel`, the HTTP response contains not only data but also hypermedia links and metadata. Testing the controller therefore requires verifying status codes, content negotiation headers, payloads, and serialized link relations. `MockMvc` lets you dispatch requests through Spring MVC's `DispatcherServlet` in a test environment without starting a real HTTP server.

With Spring HATEOAS, tests typically request a specific media type such as `application/hal+json` or `application/prs.hal-forms+json`, and then assert the structure of `_links`, `_embedded`, `page`, or `_templates`. Checking the exact media type is crucial: a Java object may hold links in memory, yet if the converter does not serialize using the right hypermedia format, clients will not receive the representation expected by the API contract.

## 1. What does MockMvc test?

`MockMvc` simulates Spring MVC's request processing pipeline: controller mapping, argument resolvers, validation, exception handlers, message converters, and serialization. It is well suited for testing:

- Endpoint selection by path, HTTP method, `consumes`, and `produces`.
- Correct binding of query parameters and path variables.
- Controller status codes and response headers.
- `EntityModel` serialization into a representation with `_links`.
- `CollectionModel` serialization with `_embedded` and collection links.
- `PagedModel` serialization with page metadata and navigation links.
- Affordances rendered when the client requests a media type that supports them.
- Error responses such as `404`, `400`, `406`, or `415` adhering to the API contract.

MockMvc runs inside the same JVM without opening a network port. It verifies Spring MVC integration, but does not replace end-to-end testing across reverse proxies, TLS, load balancers, or real deployment environments.

## 2. Preparing a controller that returns EntityModel

Suppose an API has an endpoint to read an order. The controller returns `EntityModel<OrderRepresentation>` instead of a plain DTO so the response can carry navigation links.

Representation DTO:

```java
import java.util.UUID;

import org.springframework.hateoas.server.core.Relation;

@Relation(itemRelation = "order", collectionRelation = "orders")
public record OrderRepresentation(UUID id, String status, UUID customerId) {
}
```

The domain type used in the example can be a simple record:

```java
import java.util.UUID;

record Order(UUID id, String status, UUID customerId) {
}
```

Abridged request DTO and service contract:

```java
import java.util.List;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

record UpdateOrderRequest(String note) {
}

interface OrderService {
    Order getRequired(UUID id);
    Order update(UUID id, UpdateOrderRequest request);
    List<Order> findAll();
    Page<Order> findPage(Pageable pageable);
}
```

Assembler building the representation and links:

```java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.afford;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderModelAssembler implements
        RepresentationModelAssembler<Order, EntityModel<OrderRepresentation>> {

    @Override
    public EntityModel<OrderRepresentation> toModel(Order order) {
        return EntityModel.of(
                new OrderRepresentation(
                        order.id(), order.status(), order.customerId()),
                linkTo(methodOn(OrderController.class)
                        .one(order.id())).withSelfRel()
                        .andAffordance(afford(methodOn(OrderController.class)
                                .update(order.id(), null))),
                linkTo(methodOn(CustomerController.class)
                        .one(order.customerId())).withRel("customer"));
    }
}
```

Controller:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import static org.springframework.http.MediaType.APPLICATION_JSON_VALUE;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = {
            "application/hal+json", "application/prs.hal-forms+json"})
    EntityModel<OrderRepresentation> one(@PathVariable("id") UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PutMapping(value = "/{id}", consumes = APPLICATION_JSON_VALUE, produces = {
            "application/hal+json", "application/prs.hal-forms+json"})
    EntityModel<OrderRepresentation> update(
            @PathVariable("id") UUID id,
            @RequestBody UpdateOrderRequest request) {
        return assembler.toModel(orderService.update(id, request));
    }
}
```

`OrderService`, `UpdateOrderRequest`, and `CustomerController` are illustrative domain/application components. In a real project, use your existing data types and services. The key point is that the assembler uses `linkTo(methodOn(...))` to build URIs from controller mappings; tests can then verify links after Spring serializes the model.

In this example, `CustomerController` must have a `one(UUID id)` handler mapped to `/customers/{id}` so `methodOn(CustomerController.class).one(...)` can generate the `customer` link relation.

## 3. Configuring tests with SpringBootTest and MockMvc

When you need to verify that MVC, Jackson, and Spring HATEOAS work together, you can load the full application context:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerHateoasTestSkeleton {

    @Autowired
    MockMvc mockMvc;
}
```

`@SpringBootTest` loads the application configuration; `@AutoConfigureMockMvc` registers `MockMvc` without starting a server. This is ideal when testing both Spring Boot auto-configuration and hypermedia converters.

If you only want to test a single controller, you can use `@WebMvcTest(OrderController.class)`. In that case, provide mock beans for dependencies excluded from the slice and import the required assembler and HATEOAS configuration. Slice tests run faster, but ensure any custom hypermedia configuration in the application is included in the test context.

With Spring Framework 6.2 and later, you can use `@MockitoBean` to replace a service with a Mockito mock. In older Spring Boot versions, projects commonly use `@MockBean`.

## 4. Testing HAL responses and self links

Example test using `@MockitoBean` to provide a fixed order:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.BDDMockito.given;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderControllerHateoasTest {

    private static final UUID ORDER_ID =
            UUID.fromString("a6a1f2b4-1f0d-4a7c-8e12-123456789abc");
    private static final UUID CUSTOMER_ID =
            UUID.fromString("b7b2f3c5-2a1e-4b8d-9f23-23456789abcd");

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    @Test
    void returnsOrderWithHalLinks() throws Exception {
        Order order = new Order(ORDER_ID, "PAID", CUSTOMER_ID);
        given(orderService.getRequired(ORDER_ID)).willReturn(order);

        mockMvc.perform(get("/orders/{id}", ORDER_ID)
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$.id").value(ORDER_ID.toString()))
                .andExpect(jsonPath("$.status").value("PAID"))
                .andExpect(jsonPath("$._links.self.href")
                        .value(containsString("/orders/" + ORDER_ID)))
                .andExpect(jsonPath("$._links.customer.href").exists());
    }
}
```

`CUSTOMER_ID` is a UUID fixture declared in the test; `Order` is the illustrative domain record from earlier. If using Spring Framework prior to 6.2, replace `@MockitoBean` with the mock bean mechanism supported by your project's Spring Boot version.

The test verifies both payload and links. `contentTypeCompatibleWith(...)` confirms the response uses a compatible HAL media type; JSONPath confirms the links are serialized under `_links`. Avoid checking only the object returned by the assembler in unit tests, because converter or content negotiation issues only surface at the MVC layer.

## 5. Distinguishing Accept and Content-Type in tests

For GET requests, clients typically send `Accept` to request the response media type:

```java
mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_JSON));
```

For POST or PUT requests with a request body, the test must specify both the body's `Content-Type` and the response's `Accept`:

```java
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

mockMvc.perform(put("/orders/{id}", ORDER_ID)
        .contentType(MediaType.APPLICATION_JSON)
        .accept(MediaTypes.HAL_JSON)
        .content("""
                {"note":"Deliver after 5 PM"}
                """));
```

`Content-Type` tells MVC which converter reads the request body; `Accept` tells the server which format the client wants for the response. Do not confuse these two headers when testing write endpoints.

If the controller declares `consumes = application/json` and `produces` includes HAL, tests should send both headers to verify the happy path. Requests missing or sending an incorrect media type can be tested separately in content negotiation error tests.

## 6. Testing CollectionModel and embedded relations

A collection endpoint can return `CollectionModel<EntityModel<OrderRepresentation>>`. HAL serializes elements inside `_embedded`; the collection relation name should be explicitly defined so clients do not depend on Java class names.

The collection relation is declared directly on the representation DTO:

`OrderRepresentation` already declared `@Relation(itemRelation = "order", collectionRelation = "orders")` in the controller section. This annotation keeps `_embedded.orders` stable even if the representation class name changes.

Controller building the collection model:

```java
import java.util.List;

import org.springframework.hateoas.CollectionModel;
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@GetMapping(value = "/all", produces = "application/hal+json")
CollectionModel<EntityModel<OrderRepresentation>> all() {
    List<EntityModel<OrderRepresentation>> orders = orderService.findAll().stream()
            .map(orderAssembler::toModel)
            .toList();

    return CollectionModel.of(orders,
            linkTo(methodOn(OrderController.class).all()).withSelfRel());
}
```

In the method above, the controller needs `OrderService` and `OrderModelAssembler` injected; imports for `EntityModel` and `linkTo`/`methodOn` follow the earlier sections.

Testing the collection:

```java
mockMvc.perform(get("/orders/all").accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._embedded.orders").isArray())
        .andExpect(jsonPath("$._embedded.orders[0].id").exists())
        .andExpect(jsonPath("$._links.self.href").exists());
```

If the application configures a custom `RelProvider`, verify the actual relation produced by that provider.

## 7. Testing PagedModel and pagination links

For paginated results, `PagedResourcesAssembler` converts `Page<T>` into `PagedModel`. MockMvc can assert page metadata and navigation links:

Paginated endpoint using the collection root `/orders`:

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PagedResourcesAssembler;
import org.springframework.hateoas.PagedModel;

@GetMapping(produces = "application/hal+json")
PagedModel<EntityModel<OrderRepresentation>> page(
        Pageable pageable,
        PagedResourcesAssembler<Order> pagedAssembler) {
    return pagedAssembler.toModel(
            orderService.findPage(pageable), orderAssembler);
}
```

```java
mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "2")
        .param("sort", "createdAt,desc")
        .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.page.size").value(2))
        .andExpect(jsonPath("$.page.number").value(0))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.next.href").exists());
```

For the `next` link to appear, the test needs more than two matching elements. When there is only one page, `next` is not expected. You should also verify that the `next` link preserves the active filters and sorting so clients do not jump to a different result set while navigating.

Do not assert that a `prev` link exists on the first page or that a `next` link exists on the last page. Their presence depends on page metadata and collection state.

## 8. Testing affordances with HAL-FORMS

If the API exposes affordances and clients request HAL-FORMS, tests must request the corresponding media type:

```java
import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_FORMS_JSON))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_FORMS_JSON))
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._templates").exists());
```

The test assumes the assembler attached an affordance to the link, such as `PUT` to update the order. `_templates` is the HAL-FORMS section used to expose operations and input metadata. Template names, properties, and detailed structures must be asserted against the application's contract; avoid hardcoding default template names if the application defines custom ones.

Plain HAL primarily represents links and embedded resources. If a test needs to verify affordance methods, content types, and input properties, use an affordance-capable media type such as HAL-FORMS.

## 9. Testing custom relations and CURIEs

If the assembler attaches custom relations, HAL tests can verify that links appear under the published relations. When using `CurieProvider`, custom relations can be shortened with a namespace:

```java
import org.springframework.hateoas.MediaTypes;

mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.curies").isArray())
        .andExpect(jsonPath("$._links['acme:payments'].href").exists());
```

This test snippet assumes the fixture order has payments and the application registers the CURIE prefix `acme`. If not using CURIEs, verify the full relation URI or the actual relation name. Do not rely on element ordering inside the `curies` array; match elements by `name` when verifying prefixes.

## 10. Testing content negotiation and errors

When a controller restricts `produces`, requests asking for an unsupported media type can receive `406 Not Acceptable`:

```java
import org.springframework.http.MediaType;

mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isNotAcceptable());
```

When a handler restricts `consumes`, requests sending an incompatible `Content-Type` can receive `415 Unsupported Media Type`:

```java
import org.springframework.http.MediaType;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;

mockMvc.perform(put("/orders/{id}", ORDER_ID)
        .contentType(MediaType.TEXT_PLAIN)
        .content("not-json"))
        .andExpect(status().isUnsupportedMediaType());
```

These results depend on configured mappings and message converters. If an endpoint allows wildcards or another converter supports the media type, results may differ. Write tests matching your actual `produces`/`consumes` contract.

You can test resource-not-found errors:

```java
given(orderService.getRequired(ORDER_ID))
        .willThrow(new OrderNotFoundException(ORDER_ID));

mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isNotFound());
```

If the API uses `@ControllerAdvice` to return hypermedia error representations, assert `Content-Type`, error body, and appropriate links. Not every error response needs links; only expose links that are meaningful in the error context.

## 11. Using @WebMvcTest for controller slices

`@WebMvcTest` restricts the application context to web components and works well when you need fast controller tests. For example:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
@Import(OrderModelAssembler.class)
class OrderControllerSliceTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;
}
```

If the assembler depends on additional beans or the application has custom HAL/CURIE configuration, import the necessary components into the slice. If the slice test lacks the hypermedia message converter used by the application, responses may not serialize the same way as in the full application context. In such cases, use `@SpringBootTest` to verify the complete configuration or explicitly configure converters for the slice.

Do not mock the assembler itself when the test's goal is to verify that links are generated correctly. Mock services/repositories to isolate data, but let the real assembler and converters execute during the request.

## 12. Using standaloneSetup when minimal MVC control is needed

`MockMvcBuilders.standaloneSetup(...)` creates a MockMvc instance directly from a controller without loading a Spring application context:

```java
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

MockMvc mockMvc = MockMvcBuilders
        .standaloneSetup(new OrderController(orderService, assembler))
        .build();
```

This approach is fast and suits simple controllers, but it does not automatically bring in Spring Boot configuration, `WebMvcConfigurer`, exception handlers, argument resolvers, or the application's HAL message converters. When testing HATEOAS representations, you must register the appropriate converters and Jackson hypermedia configuration; otherwise, tests may serialize DTOs as plain JSON or fail to handle `EntityModel`.

When the goal is to verify Spring HATEOAS integration behavior, `@WebMvcTest` with the necessary configuration or `@SpringBootTest` usually reflects the real application much better.

## 13. Testing links without locking tests to a hostname

Links generated by `WebMvcLinkBuilder` can include scheme, host, port, context path, and forwarded headers. A test running on another machine may produce a different base URI. Avoid asserting the entire URL if the hostname is not part of the contract under test.

For example:

```java
.andExpect(jsonPath("$._links.self.href")
        .value(containsString("/orders/" + ORDER_ID)))
```

If you need to verify exact base URIs, configure the request host or forwarded headers in the test and separately test deployment scenarios behind a reverse proxy. Do not modify production URLs merely to stabilize test assertions.

For custom relations, prefer asserting the relation and presence of `href`; for pagination links, verify that essential query parameters are preserved. This keeps tests focused on the hypermedia contract rather than unrelated deployment details.

## 14. Testing forwarded headers and context paths

An application may run under a context path or behind a proxy. In that case, absolute links must reflect the public address clients use to call the API. MockMvc can simulate forwarded headers to verify `ForwardedHeaderFilter` configuration or the application's forwarded header handling strategy.

Example request with headers:

```java
mockMvc.perform(get("/orders/{id}", ORDER_ID)
        .header("X-Forwarded-Proto", "https")
        .header("X-Forwarded-Host", "api.example.test")
        .accept(MediaTypes.HAL_JSON))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href")
                .value(containsString("https://api.example.test/")));
```

Headers only affect links if the application is configured to trust and process forwarded headers. Do not trust headers sent by arbitrary clients in production; trusted proxies must overwrite or strip untrusted forwarded values.

## 15. Strategy for organizing the test suite

A well-structured test suite divides responsibilities across layers:

| Test type | Scope | What to verify |
| --- | --- | --- |
| Assembler unit test | Java model before serialization | Relations, `href`, link-inclusion conditions |
| MVC slice test | Controller and required web layer | Mappings, validation, status, binding, and imported HAL converters |
| MVC integration test | Full application context with MockMvc | Content negotiation, converters, `_links`, `_embedded`, pagination, and affordances |
| End-to-end test | Application running through real infrastructure | Proxy, TLS, base URI, gateway, and caching |

There is no need to repeat every assertion at every layer. Unit tests focus on assembler logic; MVC integration tests verify actual representations; end-to-end tests verify components that only exist in deployed environments.

## 16. Common pitfalls

**Omitting `Accept` in the request:** tests may receive plain JSON or a representation different from the expected hypermedia format. Explicitly request `MediaTypes.HAL_JSON` or the target media type.

**Checking only status 200:** the endpoint may succeed without serializing links. Verify `Content-Type`, `_links`, and related metadata.

**Using standaloneSetup without converters:** the application's HATEOAS configuration is not loaded automatically. Register converters or use a Spring test context.

**Mocking the assembler in hypermedia tests:** the test no longer verifies link-generation logic. Let the real assembler run and mock services/repositories instead.

**Asserting `next` always exists:** the last page has no `next` link. Prepare test data matching the page being verified.

**Hardcoding hostnames in assertions:** tests easily break across environments. Assert paths or configure the base URI explicitly.

**Testing HAL-FORMS with the HAL media type:** affordance templates require a supporting media type such as `MediaTypes.HAL_FORMS_JSON`.

**Skipping content negotiation error cases:** `produces`/`consumes` mappings can be wrong without happy-path tests noticing. Add `406` and `415` tests per contract.

## 17. MockMvc with HATEOAS testing checklist

- Use `@SpringBootTest` or `@WebMvcTest` according to the required test scope.
- Ensure HATEOAS message converters and Jackson hypermedia modules are configured in the test context.
- Send the exact `Accept` media type.
- For requests with bodies, send the proper `Content-Type`.
- Assert both the status code and response `Content-Type`.
- Verify the `self` link and business relations.
- Verify `_embedded` and collection relations when returning collections.
- Verify `page` metadata and navigation links when returning PagedModel.
- Verify `_templates` when testing affordances with HAL-FORMS.
- Verify `400`, `404`, `406`, and `415` error cases per the contract.
- Avoid hostname/port dependencies unless they are part of the contract.
- Verify forwarded headers in dedicated tests and trust only trusted proxies in production.
- Keep the real assembler in integration tests; mock the service/repository layer.

MockMvc enables testing HATEOAS representations right at Spring MVC's HTTP boundary. When tests request explicit media types, let real hypermedia converters serialize models, and assert links and metadata with JSONPath, development teams can catch content negotiation and navigation contract bugs early before clients integrate.

## References

- [Spring Framework Reference – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Boot Reference – Testing Spring MVC applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)
- [Spring HATEOAS Reference – HAL support](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.hal)
- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
