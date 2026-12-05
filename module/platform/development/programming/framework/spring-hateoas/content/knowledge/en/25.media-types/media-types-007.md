# Custom media types

Media types specify the format and semantics of data sent in an HTTP request or response. In REST APIs, beyond common media types like `application/json`, `application/hal+json`, and `application/prs.hal-forms+json`, an organization can publish its own media type to describe its data contract. For example, `application/vnd.acme.order+json` is a vendor-specific media type for Acme's order representation.

With Spring HATEOAS, using a custom media type must be designed at two layers: declaring content negotiation in Spring MVC/WebFlux and providing an appropriate serialization/deserialization mechanism. Simply changing the `produces` string to a new media type does not automatically turn plain JSON into hypermedia. If the representation contains `EntityModel`, `CollectionModel`, links, and affordances, the converter and `ObjectMapper` must understand the Spring HATEOAS structure to serialize.

## 1. What is a media type?

A media type (formerly often called a MIME type) identifies the format and content type of an HTTP message. The basic structure is:

```text
type/subtype; parameter=value
```

Examples:

| Media type | Meaning |
| --- | --- |
| `application/json` | Plain JSON data |
| `application/hal+json` | Hypermedia representation per HAL, using JSON as syntax |
| `application/prs.hal-forms+json` | HAL-FORMS representation, capable of describing operation templates |
| `application/vnd.acme.order+json` | Vendor-specific JSON representation defined by Acme |
| `application/vnd.acme.order.v2+json` | A dedicated variant/version of the order representation |

`type` is typically `application` for APIs. `subtype` specifies the concrete format. The `+json` suffix is a structured syntax suffix indicating the content uses JSON syntax; it does not by itself define data structure or hypermedia rules.

Therefore, `application/vnd.acme.order+json` and `application/hal+json` can both contain JSON, yet do not share the same semantics. A client can only understand `_links`, `_embedded`, or templates if the media type contract defines that structure and the client supports it.

## 2. When are custom media types needed?

A dedicated media type is useful when an API needs to publish a representation with distinct semantics or processing rules:

- A vendor wants to identify a data format it manages.
- An API needs to distinguish a business representation from generic JSON.
- A contract requires an explicit semantic version or profile.
- An internal hypermedia format extends a known structure and has corresponding serializers/clients.
- A group of APIs wants content negotiation based on representation capability rather than URL paths alone.

Do not create a new media type merely to rename `application/json`. If the representation carries no extra semantics, using a standard media type generally makes integration easier for clients and tools. Custom media types add maintenance responsibilities for documentation, converters, clients, and compatibility testing.

## 3. Vendor-specific media type syntax

A vendor-specific media type typically uses the `vnd.` registration tree in the subtype:

```text
application/vnd.<vendor>.<format>+json
```

Examples:

```text
application/vnd.acme.order+json
application/vnd.acme.order.v2+json
application/vnd.acme.inventory+json
```

Vendor and format names should be stable, clear, and independent of Java class names. Do not name them after internal packages or implementation names that could change.

Media types can be declared in Java using `MediaType`:

```java
import org.springframework.http.MediaType;

public final class ApiMediaTypes {

    public static final MediaType ORDER_JSON =
            MediaType.parseMediaType("application/vnd.acme.order+json");

    public static final MediaType ORDER_V2_JSON =
            MediaType.parseMediaType("application/vnd.acme.order.v2+json");

    private ApiMediaTypes() {
    }
}
```

Placing constants in a shared location avoids subtype typos across controllers, converter configurations, and tests. Since a media type is part of the public contract, changing its name or meaning must be managed as an API change.

## 4. Content negotiation: Accept and Content-Type

HTTP uses two key headers to negotiate formats:

- `Accept` indicates which media type the client wants to receive in the response.
- `Content-Type` indicates the format of the request body the client is sending.

Example of a client requesting a vendor media type:

```http
GET /orders/ORD-101 HTTP/1.1
Host: api.example.test
Accept: application/vnd.acme.order+json
```

When sending a request body in a custom media type:

```http
PUT /orders/ORD-101 HTTP/1.1
Host: api.example.test
Content-Type: application/vnd.acme.order+json
Accept: application/vnd.acme.order+json

{
  "note": "Deliver after 17:00"
}
```

The server uses `Accept` to choose the response representation and `Content-Type` to choose the converter that reads the request body. The two headers serve different directions; they should not be used interchangeably.

If the server cannot produce any representation matching `Accept`, it may return `406 Not Acceptable`. If no converter can read the request body per `Content-Type`, the server typically returns `415 Unsupported Media Type`.

## 5. Declaring media types in controller mappings

Spring MVC allows restricting accepted or returned media types with `consumes` and `produces`:

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.ResponseEntity;

public record UpdateOrderRequest(String note) {
}

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    OrderController(OrderService orderService, OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = "application/vnd.acme.order+json")
    EntityModel<OrderRepresentation> one(@PathVariable("id") UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }

    @PutMapping(
            value = "/{id}",
            consumes = "application/vnd.acme.order+json")
    ResponseEntity<Void> update(
            @PathVariable("id") UUID id,
            @RequestBody UpdateOrderRequest request) {
        orderService.update(id, request);
        return ResponseEntity.noContent().build();
    }
}
```

`produces` and `consumes` participate in selecting handlers via content negotiation. They do not automatically register a new `HttpMessageConverter`. If existing converters do not support the requested media type or do not know how to serialize `EntityModel`, the request can still fail even if the mapping declares `produces`.

The controller example above assumes `OrderService` and `OrderModelAssembler` are injected via constructor. `UpdateOrderRequest` is a simplified request DTO illustrating the data type read from the body.

In the example, the GET endpoint returns an `EntityModel` in the vendor media type, so the application must have a converter and mapper that know how to serialize HATEOAS representations under that media type. The PUT endpoint reads a request body in the vendor media type, so it needs a converter supporting reading `UpdateOrderRequest` with the corresponding `Content-Type`. If the API has no reason to use a vendor media type for the request body, it can keep requests as `application/json` and use the custom media type only for responses.

## 6. Custom media types and Spring HATEOAS

Spring HATEOAS provides `HypermediaMappingInformation` to register mapping information for a hypermedia media type. This is the extension point letting the framework know which media types are supported and which `ObjectMapper` to use to serialize hypermedia representations.

Distinguish two cases. If the custom media type only carries a plain JSON DTO, a Jackson converter supporting that media type may suffice. If the response contains `EntityModel`, `CollectionModel`, or affordances and needs to expose them in a hypermedia format, a serializer/mapper that understands Spring HATEOAS types and the media type's contract is required. `HypermediaMappingInformation` serves the second case.

A basic configuration can declare a custom media type:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.HypermediaMappingInformation;
import org.springframework.http.MediaType;

@Configuration
class AcmeOrderHypermediaConfiguration implements HypermediaMappingInformation {

    private final ObjectMapper objectMapper;

    AcmeOrderHypermediaConfiguration(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public MediaType getMediaType() {
        return MediaType.parseMediaType("application/vnd.acme.order+json");
    }

    @Override
    public ObjectMapper getMediaTypeObjectMapper() {
        return objectMapper;
    }
}
```

This code demonstrates the extension point and how to declare the media type. The returned `ObjectMapper` must be properly configured for the hypermedia format the API commits to. Injecting an arbitrary JSON mapper does not automatically add rules for serializing links, embedded resources, or affordances. For a HAL-based format, configure the necessary Spring HATEOAS modules, mixins, and serializers; for an entirely custom format, implement serializers/deserializers according to that format's schema.

Ensure hypermedia configuration is enabled and the `HypermediaMappingInformation` implementation is discovered by Spring in the application context. Spring Boot with the HATEOAS starter usually auto-configures the baseline; with plain Spring configuration, enable hypermedia support and register mappings/converters for the MVC or WebFlux stack.

SPI methods and registration mechanisms can change across Spring HATEOAS versions. Cross-check API signatures against the dependency version your application uses and confirm the converter is registered in MVC/WebFlux message conversion. Do not copy HAL mapper configuration from another version without verifying compatibility.

## 7. Custom media types do not automatically create a new hypermedia format

Naming a subtype `application/vnd.acme.order+json` only identifies the media type. It does not automatically create rules such as:

- Links being placed under the `_links` property.
- Related resources being placed inside `_embedded`.
- How relation names are determined.
- How URI templates or affordances are represented.
- How clients must send follow-up requests.

If a custom format intends to keep the HAL structure, clearly document it as a HAL-compatible variant, specify which rules are preserved, and provide the corresponding serializers/clients. If you want standard HAL, return `application/hal+json` rather than creating a custom alias with no semantic difference.

Similarly, if you need to represent forms and affordances per standard HAL-FORMS, use `application/prs.hal-forms+json` and configure clients to support that media type. Do not rename HAL-FORMS to a vendor type without clearly defining compatibility and transformation rules.

## 8. Combining EntityModel and custom media types

A HATEOAS representation can be built independently of the media type:

```java
import org.springframework.hateoas.EntityModel;

import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.linkTo;
import static org.springframework.hateoas.server.mvc.WebMvcLinkBuilder.methodOn;

EntityModel<OrderRepresentation> toModel(Order order) {
    return EntityModel.of(
            OrderRepresentation.from(order),
            linkTo(methodOn(OrderController.class)
                    .one(order.getId())).withSelfRel(),
            linkTo(methodOn(CustomerController.class)
                    .one(order.getCustomerId())).withRel("customer"));
}
```

The assembler builds the content and links. The converter/mapper decides how that representation is serialized for the negotiated media type. Separating these two responsibilities lets the same model be represented in different media types if the application has configured the corresponding serializers.

The code snippet is the body of an assembler and assumes `Order`, `OrderRepresentation`, `OrderController`, and `CustomerController` are already declared in the application.

For example, one client may request standard HAL while another requests a vendor-specific representation. Although both draw data from the assembler, response structures remain compatible only when each media type's converter fulfills the advertised contract.

## 9. Versioning via media types

An API can use media types to distinguish representation versions:

```text
application/vnd.acme.order.v1+json
application/vnd.acme.order.v2+json
```

Or use a media type parameter if the contract chooses that approach:

```text
application/vnd.acme.order+json;version=2
```

Versioning via media types allows the same URI to return different representations based on `Accept`. This can be useful when the resource-identifying URI stays stable while the representation schema changes.

However, media type versioning requires the server to maintain corresponding converters, mappings, or representation selection logic. Clients must also send the exact `Accept` header. If changes are backward-compatible additions, creating a new version is not strictly necessary. Only bump the version when semantics or structure change enough that older clients cannot process them safely.

Do not simultaneously version via path, query, and media type without clear precedence rules. Pick one primary strategy, document how versions are selected, and keep behavior consistent.

## 10. Caching and Vary: Accept

If the same URI returns different responses depending on `Accept`, caches need to know that the selected representation depends on this header. Responses should include `Vary: Accept` so caches distinguish variants:

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.acme.order+json
Vary: Accept
```

Without `Vary: Accept`, a shared cache could return a HAL representation to a client requesting the vendor type or vice versa. How headers are configured depends on your caching infrastructure and framework; inspect actual responses when implementing content negotiation.

## 11. Testing content negotiation

With Spring MVC, `MockMvc` can verify the media type selected based on `Accept`:

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMediaTypeTest {

    @Autowired
    MockMvc mockMvc;

    private final UUID orderId = UUID.fromString(
            "a6a1f2b4-1f0d-4a7c-8e12-123456789abc");

    @Test
    void returnsVendorMediaTypeWhenRequested() throws Exception {
        mockMvc.perform(get("/orders/{id}", orderId)
                        .accept("application/vnd.acme.order+json"))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        "application/vnd.acme.order+json"));
    }
}
```

The test must prepare an order with the corresponding ID before calling the endpoint. This test only passes when the mapping accepts the media type and a matching converter actually serializes the response. If the mapping has `produces` while no converter supports the media type, the test may fail with a content negotiation error or a missing converter.

Additional checks to include:

- `Accept: application/hal+json` returns proper HAL if supported by the endpoint.
- `Accept` containing an unsupported media type leads to `406 Not Acceptable` per configuration.
- Request bodies with a supported `Content-Type` are read properly.
- Request bodies with an unsupported `Content-Type` lead to `415 Unsupported Media Type`.
- Response `Content-Type` matches the negotiated media type.
- `EntityModel` is serialized with the expected link structure per the advertised format.
- `Vary: Accept` is present if the same URI returns multiple representation variants.

## 12. Common mistakes

**Declaring only `produces` and assuming a converter appears automatically:** the mapping only participates in handler selection. Converters and mappers supporting the actual media type are required.

**Confusing `+json` with HAL:** the `+json` suffix only indicates JSON syntax; it does not automatically add `_links`, `_embedded`, or relation rules.

**Using a plain JSON mapper to serialize EntityModel:** the mapper may lack the necessary Spring HATEOAS modules/mixins. Configure the mapper appropriately for the hypermedia format.

**Using undocumented vendor media types:** clients do not know the structure or semantics of the representation. Publish schemas, examples, link relations, and compatibility rules.

**Confusing Accept with Content-Type:** `Accept` chooses the response; `Content-Type` describes the request body.

**Adding versions without maintaining compatibility:** clients sending the v1 media type may receive unexpected representations if the server changes serializers. Test every supported version.

**Omitting Vary when responses depend on Accept:** caches may return the wrong representation variant. Check headers and cache configuration.

## 13. Custom media type design checklist

- Create a custom media type only when there are clear semantic or compatibility needs.
- Choose a stable, clear subtype and use the `+json` suffix when the payload follows JSON syntax.
- Declare media types via shared `MediaType` constants.
- Use `Accept` to negotiate responses and `Content-Type` to describe request bodies.
- Declare `produces`/`consumes` matching the endpoint contract.
- Register `HypermediaMappingInformation` or an appropriate converter for custom hypermedia formats.
- Configure `ObjectMapper` with the modules/mixins/serializers required for the representation.
- Do not assume `+json` automatically provides HAL or HAL-FORMS semantics.
- Document schemas, relations, links, affordances, and versioning strategy.
- Test 406/415 status codes, Content-Type, representation structure, and Vary.
- Keep media type versions behaving consistently throughout their support window.

Custom media types allow an API to advertise a representation contract with its own name and semantics. In Spring HATEOAS, for clients to actually consume that representation, the media type must be wired into content negotiation and converters/mappers that understand hypermedia structure. When the contract is thoroughly documented and tested, the API can evolve representations while maintaining clear compatibility for each client group.
