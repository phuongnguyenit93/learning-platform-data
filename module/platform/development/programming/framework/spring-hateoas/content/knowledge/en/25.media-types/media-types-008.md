# Versioning via media types

## Objectives

An API can keep a resource's URI unchanged while providing multiple representation versions. For example, the same order can be returned under a V1 or V2 contract: V1 uses a `customerName` field, while V2 switches to a nested `customer` structure and adds currency information. Versioning via media types lets clients choose a representation contract via HTTP headers instead of forcing resource path changes.

In Spring MVC, content negotiation can select handlers based on the media type accepted by the client. Spring HATEOAS adds a serializer requirement: if the versioned media type is vendor-specific yet the body still requires HAL, the application must register the corresponding hypermedia configuration.

After this lesson, you can:

- Explain versioning via media types and distinguish it from URI versioning.
- Distinguish `Accept` and `Content-Type` when selecting versions.
- Design vendor media types or version parameters.
- Use `produces` and `consumes` to route to the appropriate representation.
- Organize separate DTOs and assemblers per version.
- Register custom hypermedia media types when serializing HAL under a vendor media type.
- Handle 406, 415, caching, and version contract testing.

## What is versioning via media type?

A media type describes the format and semantics of HTTP content. For example:

~~~http
Content-Type: application/json
Accept: application/hal+json
~~~

Versioning via media type uses the media type to identify a version of the representation contract. The same resource and URI can return different content depending on the media type the client requests:

~~~http
GET /api/orders/42
Accept: application/vnd.acme.order-v1+json
~~~

or:

~~~http
GET /api/orders/42
Accept: application/vnd.acme.order-v2+json
~~~

The server selects the corresponding representation and returns the actual media type in `Content-Type`:

~~~http
HTTP/1.1 200 OK
Content-Type: application/vnd.acme.order-v2+json
Vary: Accept
~~~

The URI `/api/orders/42` still identifies the same order. The media type determines the representation structure the client receives. Thus, versioning via media type primarily versions the data representation contract without creating a different domain resource.

## Two ways to put a version into a media type

There are two common conventions.

### Version in the vendor subtype

~~~text
application/vnd.acme.order-v1+json
application/vnd.acme.order-v2+json
~~~

In the example:

- `application` is the top-level type.
- `vnd.acme.order-v1` is the vendor-specific subtype.
- `+json` is the structured syntax suffix, indicating the content uses JSON syntax.

The advantage is that each version has its own media type, making it easy to identify and route. The disadvantage is that with Spring HATEOAS, a vendor media type is not automatically treated as HAL just because it ends with `+json`.

### Version in a media type parameter

Another convention is keeping the HAL media type and adding a parameter:

~~~text
application/hal+json;version=1
application/hal+json;version=2
~~~

The client sends:

~~~http
Accept: application/hal+json;version=2
~~~

This approach preserves the HAL subtype and only varies the `version` parameter. However, the parameter name `version` and how values `1`/`2` are interpreted are API conventions, not a universal versioning standard applicable to every media type.

| Criterion | Vendor subtype | Version parameter |
|---|---|---|
| Example | application/vnd.acme.order-v2+json | application/hal+json;version=2 |
| Version identification | Each version has its own subtype. | Same media type, different parameter. |
| HAL integration | Must register vendor media type support if a HAL serializer is desired. | Can leverage the base HAL media type; still must test content negotiation and converters. |
| Clarity | Media type explicitly shows product name and version. | Concise, preserves HAL format. |
| Risk | Easy to confuse `+json` with automatic HAL support. | The `version` parameter is a custom convention; wildcards or `Accept` missing the parameter need a clear default policy. |

Choose one convention for the entire API and document it clearly in client docs. Do not mix vendor subtypes for some endpoints with version parameters for others without a specific compatibility reason.

## Accept and Content-Type select two different directions

These two headers are often confused when versioning APIs:

| Header | Content direction | Question |
|---|---|---|
| Accept | Response from server to client. | Which representation version does the client want to receive? |
| Content-Type | Request body from client to server. | Which media type version is the client sending the payload in? |

Example of a client sending a V1 payload while wanting a V2 response:

~~~http
POST /api/orders
Content-Type: application/vnd.acme.order-v1+json
Accept: application/vnd.acme.order-v2+json
~~~

The server uses `Content-Type` to choose how to read the request body, and `Accept` to choose how to build the response. The two versions do not have to match, though the API must clearly define which combinations are supported.

For GET requests without a request body, `Accept` is the primary header for selecting a representation. For POST, PUT, or PATCH requests with a body, both `Content-Type` and `Accept` can participate in routing.

## Declaring media type constants

Centralize media type names in a class so controllers, assemblers, and tests use them consistently:

~~~java
import org.springframework.http.MediaType;

public final class OrderMediaTypes {

    public static final String V1_VALUE =
            "application/vnd.acme.order-v1+json";

    public static final String V2_VALUE =
            "application/vnd.acme.order-v2+json";

    public static final MediaType V1 =
            MediaType.parseMediaType(V1_VALUE);

    public static final MediaType V2 =
            MediaType.parseMediaType(V2_VALUE);

    private OrderMediaTypes() {
    }
}
~~~

Defining constants prevents typos and lets tests use the exact same values as controllers. If using the version parameter approach, you can declare corresponding `MediaType` constants such as `application/hal+json;version=1` and `application/hal+json;version=2`.

## Using produces to select a representation version

Spring MVC supports `produces` conditions on handler mappings. Spring matches the request's `Accept` against the list of media types a method can return. Two handlers with the same path and HTTP method can be distinguished via `produces`:

~~~java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderV1Assembler v1Assembler;
    private final OrderV2Assembler v2Assembler;

    OrderController(
            OrderService orderService,
            OrderV1Assembler v1Assembler,
            OrderV2Assembler v2Assembler) {
        this.orderService = orderService;
        this.v1Assembler = v1Assembler;
        this.v2Assembler = v2Assembler;
    }

    @GetMapping(path = "/{id}", produces = OrderMediaTypes.V1_VALUE)
    EntityModel<OrderV1> findV1(@PathVariable UUID id) {
        return v1Assembler.toModel(orderService.findById(id));
    }

    @GetMapping(path = "/{id}", produces = OrderMediaTypes.V2_VALUE)
    EntityModel<OrderV2> findV2(@PathVariable UUID id) {
        return v2Assembler.toModel(orderService.findById(id));
    }
}
~~~

When a client sends `Accept: application/vnd.acme.order-v1+json`, Spring selects `findV1`. When sending `Accept: application/vnd.acme.order-v2+json`, Spring selects `findV2`. Same URI and HTTP method, yet each handler returns a different representation type.

Do not create two controller methods with duplicate mappings lacking distinct `produces`. If mapping conditions cannot distinguish a request, Spring may report an ambiguous handler mapping.

## Using consumes to select the request body version

For endpoints receiving payloads, `consumes` constrains `Content-Type`:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping(
        path = "/api/orders",
        consumes = OrderMediaTypes.V1_VALUE,
        produces = OrderMediaTypes.V1_VALUE)
ResponseEntity<EntityModel<OrderV1>> createV1(
        @RequestBody CreateOrderV1 request) {

    Order order = orderService.create(CreateOrderV1.toCommand(request));
    return ResponseEntity.ok(v1Assembler.toModel(order));
}

@PostMapping(
        path = "/api/orders",
        consumes = OrderMediaTypes.V2_VALUE,
        produces = OrderMediaTypes.V2_VALUE)
ResponseEntity<EntityModel<OrderV2>> createV2(
        @RequestBody CreateOrderV2 request) {

    Order order = orderService.create(CreateOrderV2.toCommand(request));
    return ResponseEntity.ok(v2Assembler.toModel(order));
}
~~~

`consumes` selects the handler based on the request's `Content-Type`. `produces` selects the response media type based on `Accept`. When the client sends an unsupported media type, Spring MVC can return `415 Unsupported Media Type` for the request body or `406 Not Acceptable` when no representation matches `Accept`.

The example above illustrates two matching request/response contracts. An application can support other combinations, such as accepting V1 while returning V2; in that case, declare separate mappings and conversion rules rather than assuming request and response versions always match.

## Separating representations and assemblers by version

Do not alter the same DTO across versions using scattered conditional branches. Creating dedicated representations for each contract helps control data fields and links:

~~~java
public record OrderV1(
        UUID id,
        String customerName,
        BigDecimal total) {
}

public record OrderV2(
        UUID id,
        CustomerSummary customer,
        Money total,
        String fulfillmentStatus) {
}
~~~

V1 returns `customerName` as a string. V2 returns a structured `CustomerSummary`, uses `Money` to represent the amount, and adds `fulfillmentStatus`. The domain model can remain a single `Order`; the assembler is responsible for mapping the domain to the corresponding representation version.

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.server.RepresentationModelAssembler;
import org.springframework.stereotype.Component;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

@Component
class OrderV2Assembler
        implements RepresentationModelAssembler<Order, EntityModel<OrderV2>> {

    @Override
    public EntityModel<OrderV2> toModel(Order order) {
        OrderV2 body = new OrderV2(
                order.getId(),
                CustomerSummary.from(order.getCustomer()),
                Money.of(order.getTotal(), order.getCurrency()),
                order.getFulfillmentStatus().name());

        return EntityModel.of(body,
                linkTo(methodOn(OrderController.class)
                        .findV2(order.getId())).withSelfRel());
    }
}
~~~

Link relations should keep consistent semantics across versions when the action retains the same meaning. V1 and V2 clients can read the same `self`, `customer`, or `cancel` relations, even if detailed fields and URIs differ. Do not change relations merely because DTO names or controller method names changed.

If affordances are exposed, each version needs to describe the input model and operations corresponding to that version's contract. Do not let V1 advertise an affordance when the endpoint only accepts a V2 payload.

## Important notes when using Spring HATEOAS with vendor media types

The media type name `application/vnd.acme.order-v2+json` indicates the content uses JSON syntax. The `+json` structured syntax suffix does not mean Spring HATEOAS will automatically serialize `EntityModel` as HAL.

Spring HATEOAS has built-in mappings for supported hypermedia media types such as `application/hal+json`. If a controller returns a `RepresentationModel` under a custom vendor media type, an appropriate custom hypermedia mapping must be registered.

Spring HATEOAS provides the `HypermediaMappingInformation` SPI. A custom implementation typically needs to:

1. Return the list of media types supported by the mapping via `getMediaTypes()`.
2. Provide a Jackson module or JSON mapper configuration to serialize/deserialize `RepresentationModel`, `EntityModel`, `CollectionModel`, and `PagedModel` into the desired hypermedia structure.
3. Register a `LinkDiscoverer` bean if client-side link discovery needs to recognize links in that format.
4. Register the implementation as a Spring bean so Spring HATEOAS discovers it and configures converters.

This is the work of defining an actual hypermedia media type. Merely adding `produces = "application/vnd.acme.order-v2+json"` or using the default Jackson converter is not enough to ensure `_links` and `_embedded` fields are serialized per HAL.

If the goal is merely to version JSON DTOs without using HAL, the standard Jackson JSON converter can handle vendor media types with the `+json` suffix. If the goal is to version HATEOAS representations, inspect the message converters and hypermedia mappings selected at runtime.

A simpler option is using `application/hal+json;version=1` and `application/hal+json;version=2`, keeping HAL as the base media type. Even so, test `produces` mappings, actual `Content-Type`, and converters in the application, especially when multiple versions share the same base media type.

## Links and URIs when versioning via media types

Versioning via media type does not require the version to appear in `href`. For example, V1 and V2 can both return:

~~~json
{
  "_links": {
    "self": {
      "href": "/api/orders/42"
    },
    "collection": {
      "href": "/api/orders"
    }
  }
}
~~~

Clients continue following links and sending the corresponding `Accept` header to receive the desired representation version. Do not manually prepend `/v1` or `/v2` to `href` if the API has chosen media types as its versioning mechanism; doing so mixes two strategies and makes the API harder for clients to predict.

If two versions have different interaction capabilities, the server can advertise appropriate affordances or links in each representation. Relations should still reflect business meaning, while the media type determines representation structure.

## Content negotiation and default policy

Clients can send one or more media types in `Accept`, accompanied by quality values `q` indicating priority:

~~~http
Accept: application/vnd.acme.order-v2+json;q=1.0, application/vnd.acme.order-v1+json;q=0.8
~~~

Spring MVC uses content negotiation to select a handler matching the accepted media type. If a client does not send an explicit `Accept` or sends `*/*`, the API needs a default policy:

- Choose a default version and document it clearly.
- Or require clients to specify a version, rejecting requests where a version cannot be determined.
- Do not allow multiple handlers to match wildcards without a clear precedence rule.

With version parameters, pay attention to Spring's matching rules: if a media type in a mapping has a parameter while the media type sent by the client lacks that parameter, the parameter may be ignored during matching. Therefore, if the version parameter is mandatory, test requests where `Accept` omits the parameter and add an appropriate default policy or validation to avoid selecting an unintended version.

When no representation matches `Accept`, return `406 Not Acceptable`. When the request body's `Content-Type` is not accepted by the endpoint, return `415 Unsupported Media Type`. Do not silently return a version different from the one the client requested.

## Caching and Vary: Accept

When the same URI returns multiple representations depending on `Accept`, caches must distinguish responses by this header. Responses should include:

~~~http
Vary: Accept
~~~

The `Vary` header tells caches that the response content depends on `Accept`. If the representation also depends on `Accept-Language`, `Vary: Accept, Accept-Language` may be needed. Verify that cache, reverse proxy, and CDN configurations honor `Vary`; otherwise, a client could receive a V1 representation from cache when requesting V2.

ETags must also be computed per actual representation. For the same resource with differing V1 and V2 bodies, validators should not cause caches to treat the two representations as identical content when they are not equivalent.

Example with `ResponseEntity`:

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

return ResponseEntity.ok()
        .contentType(OrderMediaTypes.V2)
        .varyBy(HttpHeaders.ACCEPT)
        .body(v2Assembler.toModel(order));
~~~

When the handler declares matching `produces`, Spring MVC selects the media type via content negotiation. Explicitly setting `Content-Type` in the example illustrates the versioned response and can be helpful when constructing responses via `ResponseEntity`; the value must match the negotiated media type.

## Version lifecycle

Versioning is not just adding another handler. An API needs a policy for maintaining and retiring versions:

1. Identify which changes are breaking changes and require a new version.
2. Keep older representations stable while clients migrate.
3. Announce the new version and migration documentation.
4. Monitor usage of older versions before scheduling end-of-support.
5. Announce deprecation and sunset according to the API's policy.
6. Remove old handlers, assemblers, and media types once the support period ends.

Do not create a new version solely because an optional backward-compatible field was added. Conversely, changing field meanings, removing required fields, or altering payload structure are typically changes requiring evaluation for a new version.

Do not maintain an unlimited number of representations if no clients use them. Each version increases testing, documentation, caching, and maintenance costs.

## Testing versioning via media types

MockMvc can verify that the same URI returns different representations depending on `Accept`:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(OrderMediaTypes.V1))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(OrderMediaTypes.V1))
        .andExpect(jsonPath("$.customerName").exists());

mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(OrderMediaTypes.V2))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(OrderMediaTypes.V2))
        .andExpect(jsonPath("$.customer.name").exists())
        .andExpect(jsonPath("$.fulfillmentStatus").exists());
~~~

If the body is HAL, also verify the link structure:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept(OrderMediaTypes.V2))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$._links.self.href").exists())
        .andExpect(jsonPath("$._links.collection.href").exists());
~~~

Test an unsupported media type:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
                .accept("application/vnd.acme.order-v3+json"))
        .andExpect(status().isNotAcceptable());
~~~

For POST or PUT, test an unsupported `Content-Type`:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mockMvc.perform(post("/api/orders")
                .contentType("application/vnd.acme.order-v3+json")
                .accept(OrderMediaTypes.V2)
                .content("{}"))
        .andExpect(status().isUnsupportedMediaType());
~~~

Tests should verify:

- `Accept` V1 selects the right handler and V1 `Content-Type`.
- `Accept` V2 selects the right handler and V2 `Content-Type`.
- The same resource URI preserves proper link relations.
- Vendor media types serialize with the right hypermedia structure when using HAL.
- Request `Content-Type` selects the right input model.
- Accepting an unsupported version returns 406.
- Sending an unsupported `Content-Type` returns 415.
- `Accept` missing a version or using a wildcard obeys the default policy.
- Responses include `Vary: Accept` and caches distinguish representations.

## Common mistakes

- **Confusing Accept with Content-Type:** `Accept` selects the response; `Content-Type` describes the request body.
- **Assuming +json is synonymous with HAL:** the `+json` suffix only indicates JSON syntax. Hypermedia mappings are needed to serialize HATEOAS in the right format.
- **Changing only produces while sharing one DTO:** two handlers may be routed properly while the representation still does not differ per contract. Use DTOs and assemblers tailored to each version.
- **Letting links change unnecessarily across versions:** keep relations stable when semantics do not change so clients can reuse navigation logic.
- **Not handling wildcard Accept:** multiple handlers can match together; define a default version or require clients to specify one.
- **Treating version parameters as a universal standard:** version parameter names and values are API conventions; document and test matching behavior.
- **Returning another version when the client requests an unsupported version:** return 406 instead of silently falling back against the contract.
- **Omitting Vary: Accept:** caches can return the wrong version's representation.
- **Not testing converters:** mappings may select the right handler while the serializer fails to support the vendor hypermedia media type.
- **Creating a new version for every minor change:** version only when breaking compatibility contract changes are needed.

## Workflow for implementing versioning via media types

1. Identify breaking changes and representation contracts for each version.
2. Choose vendor subtypes or version parameters; define centralized `MediaType` constants.
3. Create separate DTOs and `RepresentationModelAssembler` classes for each version to support.
4. Use `produces` to select response versions by `Accept`.
5. Use `consumes` to select request body versions by `Content-Type`.
6. If using a vendor media type for HAL, register `HypermediaMappingInformation`, Jackson modules, and a matching `LinkDiscoverer`.
7. Define default version behavior, 406/415 handling, `Vary` caching, and deprecation policy.
8. Test handler selection, `Content-Type`, representation fields, links, and custom hypermedia converters.

Versioning via media types allows an API to keep resource URIs stable while providing multiple representation contracts. When Spring MVC routes via `produces`/`consumes` and Spring HATEOAS serializes the proper hypermedia media types, clients can choose a version through HTTP headers and continue navigating via links advertised by the server.

## References

- Spring Framework Reference, Mapping Requests: https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html
- Spring HATEOAS Reference, Registering a custom media type: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.custom
- Spring HATEOAS API, HypermediaMappingInformation: https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaMappingInformation.html
- RFC 6838, Media Type Specifications and Registration Procedures: https://www.rfc-editor.org/rfc/rfc6838
- RFC 6839, Additional Media Type Structured Syntax Suffixes: https://www.rfc-editor.org/rfc/rfc6839
