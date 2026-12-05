# Media Type Versioning with Spring HATEOAS

A resource can keep the same URI while being represented under multiple contract versions. For example, a client accesses the same order at `/orders/42` but receives either the V1 or V2 structure depending on the media type it requests. This is media type versioning: the client describes the representation it understands using HTTP headers, and the server selects the appropriate representation.

With Spring MVC, content negotiation based on `Accept` and `Content-Type` can be combined with the `produces` and `consumes` attributes on mappings. Spring HATEOAS remains responsible for serializing representations with links in HAL or a registered hypermedia media type.

## 1. What Is Media Type Versioning?

A media type identifies the representation format and how the recipient should process the data. HTTP uses `Accept` for the client to state the representation types it can receive, and `Content-Type` for the server to describe the actual representation sent in the response.

Media type versioning places version information in the subtype or a parameter of the media type. For example:

~~~http
Accept: application/hal+json;v=1
~~~

The client requests HAL JSON under contract version 1. The server can respond with:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json;v=1
~~~

The same URI can support multiple versions:

~~~http
GET /orders/42
Accept: application/hal+json;v=1
~~~

or:

~~~http
GET /orders/42
Accept: application/hal+json;v=2
~~~

The server selects the V1 or V2 representation based on the accepted media type. The resource URI remains `/orders/42`.

The key point is that the version is bound to the representation the client wants to exchange, rather than directly to the resource path.

## 2. Distinguishing Accept and Content-Type

These two headers play different roles:

| Header | Direction | Meaning |
|---|---|---|
| `Accept` | Sent by client | Media types the client wants to receive in the response |
| `Content-Type` | Returned by server | Actual media type of the response body |
| `Content-Type` | Sent by client | Media type of the request body |

For GET requests without a body, `Accept` is the primary signal for choosing the response version.

For POST or PUT requests with a body, the client must also declare the version of the request representation using `Content-Type`. The server uses `consumes` to decide which handler can read that body.

For example, a client sends data in V1 format but wants the response in V2 format:

~~~http
POST /orders
Content-Type: application/hal+json;v=1
Accept: application/hal+json;v=2

{
  "customerId": 7,
  "total": 1250000
}
~~~

The request body and response body can use two different versions if the API clearly defines how to convert between them.

## 3. Two Ways to Represent Versions in Media Types

There are two common approaches.

**Version parameter on a stable media type**

~~~text
application/hal+json;v=1
application/hal+json;v=2
~~~

Both still use the HAL JSON format. The `v` parameter is defined by the API to indicate the contract version.

The advantage is keeping the familiar hypermedia media type and distinguishing versions solely by parameter. This is a good fit when versions continue to share the same format such as HAL.

**Vendor-specific media type per version**

~~~text
application/vnd.acme.order-v1+json
application/vnd.acme.order-v2+json
~~~

Each version has its own media type subtype. The `vnd.` prefix belongs to the vendor tree according to media type registration rules.

This approach gives each representation a distinct identifier. However, the `+json` suffix only indicates that the data uses JSON syntax. It does not by itself state that the representation follows HAL, HAL-FORMS, or a specific hypermedia format.

If you want a vendor-specific media type to carry HAL semantics, the application needs to configure the appropriate serializer, deserializer, and link discovery support. Spring HATEOAS provides an SPI for integrating custom hypermedia media types.

## 4. When Should You Use Media Type Versioning?

Media type versioning is appropriate when the same resource needs to provide multiple representation contracts for different client groups.

For example:

- Older mobile apps continue reading the V1 representation.
- New web apps use the V2 representation.
- An integration partner needs the legacy schema during a transition period.
- The API keeps URIs unchanged while modifying representation structure or semantics.

Example on the same resource:

| URI | Accept | Representation |
|---|---|---|
| `/orders/42` | `application/hal+json;v=1` | Order V1 |
| `/orders/42` | `application/hal+json;v=2` | Order V2 |

Not every change requires bumping the version. Adding an optional field that older clients can ignore is usually backward-compatible. Changing data types, field meanings, hypermedia relations, or how clients execute a workflow can be contract-breaking changes.

Define your API's compatibility policy before deciding when to introduce a new version.

## 5. Comparing Media Type Versioning and URI Versioning

| Criterion | Media type versioning | URI versioning |
|---|---|---|
| Example | `Accept: application/hal+json;v=2` | `/api/v2/orders/42` |
| Resource URI | Can remain unchanged | Usually includes a version path segment |
| Version selection | Content negotiation | Path |
| Serving multiple representations | Natural via media types | Usually separated by URI |
| Client complexity | Must send the right Accept header | Must know the versioned URI |
| Caching | Must differentiate by Accept | Caches differentiate by URI |

Media type versioning keeps URIs stable and explicitly expresses which representation a client wants. URI versioning is easy to observe and call from simple tools, but makes the version part of the address structure.

No single option fits every API. What matters is keeping a consistent policy and publishing it clearly in the contract.

## 6. Adding a Version Parameter to HAL JSON

The example below defines two parameterized media types:

~~~java
import org.springframework.http.MediaType;

public final class OrderMediaTypes {

    public static final MediaType HAL_V1 =
        MediaType.parseMediaType("application/hal+json;v=1");

    public static final MediaType HAL_V2 =
        MediaType.parseMediaType("application/hal+json;v=2");

    private OrderMediaTypes() {
    }
}
~~~

Spring HATEOAS provides built-in media types such as `MediaTypes.HAL_JSON`, `MediaTypes.HAL_FORMS_JSON`, and `MediaTypes.VND_HAL_JSON`. These constants identify the hypermedia format. Application version parameters are appended to the appropriate media type.

Using shared constants prevents controllers, tests, and client configurations from duplicating media type strings across multiple places.

## 7. Selecting Versions with produces in Spring MVC

The `produces` attribute restricts which media types a handler can return. Spring MVC matches it against the media types in `Accept`.

You can declare two methods on the same path that serve two versions:

~~~java
import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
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

    @GetMapping(
        path = "/orders/{id}",
        produces = "application/hal+json;v=1"
    )
    EntityModel<OrderV1> getV1(@PathVariable Long id) {
        return v1Assembler.toModel(orderService.getById(id));
    }

    @GetMapping(
        path = "/orders/{id}",
        produces = "application/hal+json;v=2"
    )
    EntityModel<OrderV2> getV2(@PathVariable Long id) {
        return v2Assembler.toModel(orderService.getById(id));
    }
}
~~~

Both handlers share the same URI and HTTP method. The parameter value in `Accept` lets Spring select the matching method.

Separate assemblers keep each version's mapping clear. Domain objects can be shared, while DTOs and representation models vary according to the V1 or V2 contract.

### Note when clients omit the version parameter

Spring MVC has specific media type parameter matching rules: if a mapping declares a parameter but the request media type does not include that parameter, the request may be treated as accepting any value of that parameter. Therefore, do not assume `Accept: application/hal+json` will automatically be rejected or always choose a specific version.

The API needs a clear policy for requests without a version:

- Choose a default version and document it.
- Require clients to send the version parameter and validate it at the boundary.
- Provide a bootstrap endpoint for clients to discover supported versions.

If multiple handlers share the same path and differ only by parameter, test the missing-parameter case to avoid ambiguous mappings or selecting the wrong representation.

## 8. Selecting Request Body Versions with consumes

For write endpoints, `consumes` can select a handler based on `Content-Type`.

~~~java
@PostMapping(
    path = "/orders",
    consumes = "application/hal+json;v=1",
    produces = "application/hal+json;v=1"
)
ResponseEntity<EntityModel<OrderV1>> createV1(
        @RequestBody CreateOrderV1 request) {

    Order created = orderService.create(
        request.customerId(),
        request.total()
    );

    EntityModel<OrderV1> model = v1Assembler.toModel(created);

    return ResponseEntity
        .created(model.getRequiredLink(IanaLinkRelations.SELF).toUri())
        .body(model);
}
~~~

Another handler can accept V2 requests:

~~~java
@PostMapping(
    path = "/orders",
    consumes = "application/hal+json;v=2",
    produces = "application/hal+json;v=2"
)
void createV2(
        @RequestBody CreateOrderV2 request) {
    // Map the V2 request to a business command.
}
~~~

In this example, V1 and V2 bodies bind to two distinct request types. The service can still use a shared command/domain model if the business semantics are equivalent.

As with `produces`, verify your policy when `Content-Type` omits the version parameter. If the endpoint requires an explicit version, add boundary validation and write tests for missing or invalid parameters.

## 9. Separating DTO Versions from the Domain Model

Do not turn HTTP versions into persistence entity versions.

For example:

~~~java
public record OrderV1(
    Long id,
    String status,
    long total
) {}
~~~

V2 can represent currency more explicitly:

~~~java
public record OrderV2(
    Long id,
    OrderStatusView status,
    MoneyView amount
) {}

public record OrderStatusView(
    String code,
    String label
) {}

public record MoneyView(
    BigDecimal value,
    String currency
) {}
~~~

The domain model can still store order status and monetary amounts in a single consistent structure. Assemblers convert the domain model into V1 or V2.

Separating DTOs by version helps:

- Keep the domain model decoupled from HTTP contracts.
- Maintain legacy responses while clients migrate.
- Control fields and data types per version.
- Write clear tests for each representation.

Do not create two separate domain entities just because the API has two media type versions.

## 10. Hypermedia Links in Versioned Responses

Media type versioning changes the representation contract, while links remain an essential part of the response.

Example V1:

~~~json
{
  "id": 42,
  "status": "PAID",
  "total": 1250000,
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    }
  }
}
~~~

Example V2:

~~~json
{
  "id": 42,
  "status": {
    "code": "PAID",
    "label": "Paid"
  },
  "amount": {
    "value": 1250000,
    "currency": "VND"
  },
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "customer": {
      "href": "/customers/7"
    }
  }
}
~~~

The `self` and `customer` relations can stay the same if their semantics do not change. If a relation changes its meaning or target, evaluate whether that is a breaking change and whether a new relation or new version is needed.

Clients must continue sending the appropriate `Accept` version when following links. An `href` does not carry over the `Accept` header from the previous request. A hypermedia client should retain its selected media type and use it consistently across subsequent workflow requests.

## 11. Advertising Media Types in Links

A link can carry a `type` attribute to hint at the target resource's media type. For example, a response can advertise:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42",
      "type": "application/hal+json;v=2"
    }
  }
}
~~~

The `type` attribute is metadata hinting at the target's media type. Clients should still use `Accept` to negotiate the representation. Do not treat `type` as a replacement for content negotiation or a guarantee that the server will always return the version the client wants.

With Spring HATEOAS, you can attach media type metadata to a `Link` when building a representation:

~~~java
Link self = Link.of("/orders/42")
    .withSelfRel()
    .withType(OrderMediaTypes.HAL_V2.toString());

model.add(self);
~~~

## 12. Vendor-Specific Media Types per Version

If an organization wants to identify each contract with its own subtype, it can use:

~~~text
application/vnd.acme.order-v1+json
application/vnd.acme.order-v2+json
~~~

The client sends:

~~~http
GET /orders/42
Accept: application/vnd.acme.order-v2+json
~~~

The server returns:

~~~http
Content-Type: application/vnd.acme.order-v2+json
~~~

This gives each contract a distinct media type name. However, there is an important distinction: `application/vnd.acme.order-v2+json` is not automatically HAL JSON.

If the vendor media type is simply an alias for HAL JSON, Spring HATEOAS lets you register the alias via `HalConfiguration.withMediaType`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.mediatype.hal.HalConfiguration;
import org.springframework.http.MediaType;

@Configuration
class OrderHalConfiguration {

    @Bean
    HalConfiguration halConfiguration() {
        return new HalConfiguration().withMediaType(
            MediaType.parseMediaType(
                "application/vnd.acme.order-v2+json"
            )
        );
    }
}
~~~

This configuration declares that the additional media type will be serialized as HAL JSON. It is appropriate when the representation still preserves the HAL structure.

If the vendor media type has a custom hypermedia structure, you need to implement the `HypermediaMappingInformation` SPI. This SPI lets you declare media types, Jackson module/mapper customizations, and a `LinkDiscoverer` so clients can locate link relations.

Configuration skeleton for a custom format:

~~~java
import java.util.List;

import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.HypermediaMappingInformation;
import org.springframework.http.MediaType;
import tools.jackson.databind.JacksonModule;

@Configuration
class AcmeOrderMediaTypeConfiguration
        implements HypermediaMappingInformation {

    @Override
    public List<MediaType> getMediaTypes() {
        return List.of(
            MediaType.parseMediaType(
                "application/vnd.acme.order-v2+json"
            )
        );
    }

    @Override
    public JacksonModule getJacksonModule() {
        return new AcmeOrderJacksonModule();
    }
}
~~~

`AcmeOrderJacksonModule` is an application-specific module that must implement serializers/deserializers matching the format published by the API. The application also needs a corresponding `LinkDiscoverer` if you want to use Spring HATEOAS client support to discover links in the custom format.

In Spring HATEOAS 3.1.x, `HypermediaMappingInformation` uses the Jackson 3 API. If your project uses an older Spring HATEOAS line, the module/mapper signatures may differ; follow the Javadoc for the dependency version you are running.

If you only need the same HAL structure with a version parameter added, there is no need to invent a custom vendor-specific hypermedia format just to change the version number.

## 13. Distinguishing Version Parameters from Profiles

Versions and profiles can appear alongside a media type, but they solve different problems.

- Version specifies the contract version agreed upon by client and server.
- Profile describes additional semantics or conventions of the representation.

Example media type version:

~~~http
Accept: application/hal+json;v=2
~~~

A profile link can point to semantic documentation:

~~~json
{
  "_links": {
    "profile": {
      "href": "https://api.example.com/profiles/order"
    }
  }
}
~~~

A profile can explain the meaning of status, amount, or the customer relation. It does not by itself replace version negotiation when V1 and V2 have incompatible schemas.

Do not use a profile merely as another syntax for a version. Define the role of each piece of metadata so clients know when to choose a different representation and when to simply read additional semantics.

## 14. Content Negotiation with Multiple Accept Choices

Clients can send multiple media types with preference quality weights:

~~~http
Accept: application/hal+json;v=2;q=1.0,
        application/hal+json;v=1;q=0.7
~~~

This header indicates that the client prefers V2, but can still accept V1 if V2 is unavailable and the server has an appropriate fallback selection policy.

The quality value `q` is a preference weight in content negotiation. The server should not assume every client can handle every version just because the client sends a wildcard such as `application/*` or `*/*`.

If a version is mandatory for the contract, require clients to send an explicit version parameter and define fallbacks clearly. Do not use wildcards as an automatic version selector for legacy clients.

## 15. Handling Unsupported Versions

If a client requests a media type version that the server does not support, the server should return a clear content negotiation error.

For example:

~~~http
GET /orders/42
Accept: application/hal+json;v=99
~~~

If no handler or converter supports that version, Spring MVC typically returns:

~~~http
HTTP/1.1 406 Not Acceptable
~~~

For a request body:

~~~http
POST /orders
Content-Type: application/hal+json;v=99
~~~

If the server does not accept this media type, the response is typically:

~~~http
HTTP/1.1 415 Unsupported Media Type
~~~

These two statuses have different meanings:

| Status | Meaning |
|---|---|
| `406 Not Acceptable` | The server cannot produce a representation matching Accept |
| `415 Unsupported Media Type` | The server does not support the format of the submitted request body |

Error responses should clearly guide the client on how to proceed, such as linking to documentation of supported versions or providing details about current media types.

## 16. Caching When Versions Are Selected via Accept

If the same URI returns V1 or V2 depending on `Accept`, caches must differentiate those representations.

For example:

~~~http
GET /orders/42
Accept: application/hal+json;v=1
~~~

and:

~~~http
GET /orders/42
Accept: application/hal+json;v=2
~~~

If a shared cache uses only the URI as the cache key without considering `Accept`, a V2 response could be served by mistake to a V1 client.

Responses need an appropriate caching policy, typically including:

~~~http
Vary: Accept
~~~

`Vary: Accept` informs caches that the representation can vary based on the `Accept` header. If other headers also affect the response, such as tenant or language, design your cache keys and `Vary` policy accordingly.

For responses personalized by access permissions, use `private` or `no-store` cache policies depending on sensitivity. Never let a cache serve one principal's representation to another principal.

## 17. Deprecation and Migrating Clients to a New Version

When V2 replaces V1, do not shut down V1 immediately if clients are still using it.

A typical migration roadmap includes:

1. Publish V2 and migration documentation.
2. Support V1 and V2 in parallel.
3. Measure request volume by media type version.
4. Announce the V1 end-of-support date.
5. Emit appropriate deprecation metadata and update documentation.
6. Track which clients have migrated.
7. Retire V1 according to the announced policy.

You can use the `Deprecation` header to announce that a resource is or will be deprecated, and `Sunset` to announce when a resource is expected to stop responding. These two headers have specific semantics in RFC 9745 and RFC 8594; they support migration plans but do not replace migration documentation. At the same time, the API root or profile documentation can publish information about supported versions.

Note that RFC 9745 defines `Deprecation` per resource identified by URI. When V1 and V2 share the same URI, this header does not by itself identify which media type version is deprecated. Clearly publish the convention applying to that version in documentation or via a dedicated deprecation link, avoiding giving clients the impression that the entire resource is discontinued.

Do not silently change V1 responses into the V2 structure just because the server has deployed V2. Clients sending V1 must continue receiving the V1 contract throughout the committed support window.

## 18. Testing Media Type Versioning with MockMvc

Tests should verify that the right handler is selected and the response declares the expected media type.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderVersionNegotiationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsV1WhenClientRequestsV1() throws Exception {
        MediaType v1 = MediaType.parseMediaType(
            "application/hal+json;v=1"
        );

        mockMvc.perform(
                get("/orders/42").accept(v1)
            )
            .andExpect(status().isOk())
            .andExpect(content().contentType(v1))
            .andExpect(jsonPath("$.total").value(1250000))
            .andExpect(jsonPath("$.amount").doesNotExist());
    }

    @Test
    void returnsV2WhenClientRequestsV2() throws Exception {
        MediaType v2 = MediaType.parseMediaType(
            "application/hal+json;v=2"
        );

        mockMvc.perform(
                get("/orders/42").accept(v2)
            )
            .andExpect(status().isOk())
            .andExpect(content().contentType(v2))
            .andExpect(jsonPath("$.amount.value").value(1250000))
            .andExpect(jsonPath("$.amount.currency").value("VND"));
    }
}
~~~

In real tests, mock services and import assemblers as in other MVC slice tests. Tests must assert both the body and `Content-Type`, because checking only fields does not prove content negotiation selected the right version.

Additional tests to include:

- An unknown `Accept` version returns 406.
- An unsupported request `Content-Type` returns 415.
- Requests missing the version parameter follow the documented fallback policy.
- A V1 client following links continues sending Accept V1 on subsequent hops.
- Cached responses include `Vary: Accept`.
- POST V1 and POST V2 bind to the proper request DTOs.
- HAL-FORMS or custom media types serialize properly if supported by the API.

## 19. Common Pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Using response Content-Type to request a version | Client sends the wrong header | Use Accept to select the response |
| Using Accept to describe the request body | Server does not know the body format | Use Content-Type and consumes |
| Assuming +json means HAL | Client does not know the hypermedia structure | Register the hypermedia media type and appropriate serializer |
| Modifying a DTO shared by V1 and V2 | Legacy responses may change unintentionally | Use per-version DTOs and assemblers |
| Failing to define behavior when version is omitted | Wrong handler selection or ambiguous mapping | Specify a default or require the parameter |
| Client only sends the version on the initial request | Subsequent links may return a different version | Send Accept consistently throughout the workflow |
| Cache ignores Accept | V1 clients may receive V2 responses | Use Vary: Accept |
| Creating a new version for every minor change | Increases support overhead | Bump versions only for contract-breaking changes |
| Hiding version details in documentation | Clients struggle to know how to request representations | Publish media types, schemas, and migration guides |
| Shutting down an old version abruptly | Active clients fail | Provide a deprecation window and monitor usage |

## 20. Workflow for Designing Media Type Versioning

When implementing media type versioning with Spring HATEOAS, follow this sequence:

1. Identify which changes actually break the contract.
2. Choose how to represent the version: media type parameter or vendor-specific subtype.
3. Define exact media types for each version.
4. Use `produces` to select responses and `consumes` to select request bodies.
5. Create separate DTOs and assemblers for incompatible representations.
6. Keep URIs and link relations stable when their semantics do not change.
7. Require clients to send `Accept` consistently when following links.
8. Define fallback behavior when the version is omitted and handling for unsupported versions.
9. Configure caches to differentiate representations by `Accept`.
10. Test status codes, `Content-Type`, bodies, links, caching, and migration.
11. Monitor client usage per version before retiring old versions.

Media type versioning enables an API to serve multiple representation contracts at the same URI. Spring MVC selects handlers via content negotiation; Spring HATEOAS handles representations and hypermedia links. When versions, media types, DTOs, and caching policies are clearly defined, the server can keep supporting legacy clients while introducing new representations in a controlled manner.

## References

- [Spring Framework — Mapping Requests with produces and consumes](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring HATEOAS Reference — Media types](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring HATEOAS Reference — Registering a custom media type](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes.registering-custom-media-type)
- [Spring HATEOAS API — HypermediaMappingInformation](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/config/HypermediaMappingInformation.html)
- [Spring HATEOAS API — MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [Spring HATEOAS API — HalConfiguration](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/mediatype/hal/HalConfiguration.html)
- [Spring HATEOAS API — Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [RFC 9110 — HTTP Semantics, Content-Type and Accept](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838.html)
- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745.html)
- [RFC 8594 — The Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594.html)
