# What is a media type?

A media type is a standardized label that indicates the format in which an HTTP message body is represented and how it should be interpreted. When an API sends a JSON object, a PDF file, a PNG image, or a hypermedia representation such as HAL, the media type helps the receiver choose the appropriate reader and processing logic.

In a REST API, a media type is part of the data exchange contract. The client uses the `Accept` header to state which response formats it can handle; the server uses `Content-Type` to declare the actual format of the body. With Spring HATEOAS, media types such as `application/hal+json` and `application/prs.hal-forms+json` also tell the client which hypermedia conventions the response follows.

## Media types describe representations

HTTP transfers data in the message body. A body can be JSON, XML, plain text, images, audio, multipart content, or a specialized application format. Looking solely at the bytes of the body, the receiver cannot always determine with certainty how to interpret it. The media type provides that information.

For example:

| Media type | Typical content | Interpretation |
| --- | --- | --- |
| `application/json` | Generic JSON | Parse into a JSON object/array. |
| `application/xml` | XML | Parse according to XML syntax and the corresponding contract. |
| `text/plain` | Plain text | Read as text. |
| `text/html` | HTML | Render or parse as an HTML document. |
| `image/png` | PNG image | Process as PNG image data. |
| `application/pdf` | PDF document | Open with a PDF reader. |
| `application/hal+json` | HAL-formatted JSON | Parse JSON and read `_links`, `_embedded`. |
| `application/prs.hal-forms+json` | HAL-FORMS-formatted JSON | Read links together with `_templates` describing actions and inputs. |

A media type describes the representation sent in the current message. It does not by itself describe the entire domain model, replace a data schema, or determine which resources are permitted to be accessed. For example, `application/json` indicates that the body has JSON syntax, but does not state what the `orderId` field means; that meaning comes from the API contract.

## Type and subtype structure

A basic media type has the form:

```text
type/subtype
```

For example, `application/json` consists of:

- `type`: `application`, the category of data formats intended for applications.
- `subtype`: `json`, the specific format within that category.

Some common types:

| Type | Typical content category | Examples |
| --- | --- | --- |
| `application` | Application data or structured formats | `application/json`, `application/pdf` |
| `text` | Textual content | `text/plain`, `text/html`, `text/csv` |
| `image` | Image data | `image/png`, `image/jpeg` |
| `audio` | Audio data | `audio/mpeg`, `audio/wav` |
| `video` | Video data | `video/mp4` |
| `multipart` | A body consisting of multiple separate parts | `multipart/form-data`, `multipart/mixed` |

Type and subtype names are case-insensitive according to HTTP rules. Even so, they should be written consistently in lowercase for readability and to avoid unnormalized string comparisons.

## Media types can have parameters

After type/subtype, a media type can have parameters separated by semicolons:

```text
type/subtype; parameter=value
```

For example:

```http
Content-Type: text/plain; charset=UTF-8
Content-Type: multipart/form-data; boundary=----WebKitFormBoundaryabc123
Content-Type: application/json; charset=UTF-8
```

Parameters provide additional information needed to interpret the body. Some examples:

- `charset` indicates the character encoding of textual content.
- `boundary` defines the delimiter between parts in a `multipart` body.
- `profile` can reference a profile describing how to interpret the representation in formats that support it.

Not all media types use the same parameters. Only send parameters that are meaningful for the format in use and ensure the server/client supports them. For modern JSON, UTF-8 is the encoding to use; do not rely on an arbitrary charset to alter how JSON is interpreted.

For file uploads, `multipart/form-data` describes a body composed of multiple parts. Each part can carry its own `Content-Disposition` and `Content-Type`. `Content-Disposition` is a header describing how to handle the content part; it is not a media type.

## Structured syntax suffixes like `+json`

Some media types have a structured syntax suffix at the end of the subtype, such as `+json` or `+xml`:

```text
application/hal+json
application/vnd.example.order-v2+json
application/problem+json
application/prs.hal-forms+json
```

The `+json` suffix indicates that the format uses JSON syntax and can be processed at the syntax level by generic JSON tools. However, it does not give all `+json` media types the same semantics. A client that understands JSON still needs to know the specific conventions of HAL, Problem Details, or the business representation.

Therefore, `application/hal+json` is not simply synonymous with `application/json`. A client requesting `application/json` specifically should not assume by default that every `+json` media type is an equivalent substitute. Declare and request the exact media type specified by the contract.

## Standard, extended, and vendor-specific media types

Media types are registered according to standardized conventions. Beyond common types, an application may need a custom format. For example:

```text
application/vnd.example.order-v2+json
```

`vnd.` is the naming convention in the vendor tree; `example.order-v2` describes a vendor-defined format; `+json` indicates the underlying syntax is JSON. This approach can be used when an API wants to represent a specialized representation or a versioned variant.

You should not create a vendor media type merely to rename things arbitrarily. Before using one, define its structure, semantics, compatibility, versioning strategy, and client behavior. Media type versioning is a design choice and does not automatically solve API evolution.

For hypermedia relationships, prefer well-defined media types such as HAL or HAL-FORMS when they fit. Do not invent a new media type just to add a `_links` field to JSON if a standard hypermedia format meets your needs.

## How do `Content-Type` and `Accept` differ?

These two headers are often confused, yet they have different directions and roles:

| Header | Where it appears | Meaning |
| --- | --- | --- |
| `Content-Type` | Request or response | Describes the format of the body being sent. |
| `Accept` | Request | Lists the media types the client is willing to receive in the response. |

When a client sends JSON to create an order and wants to receive HAL, the request might look like:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": "c-17",
  "note": "Deliver during business hours"
}
```

Here:

- `Content-Type: application/json` describes the request body.
- `Accept: application/hal+json` asks the server to return the response in HAL.

The response might be:

```http
HTTP/1.1 201 Created
Content-Type: application/hal+json
Location: https://shop.example/api/orders/o-42

{
  "id": "o-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "https://shop.example/api/orders/o-42"
    }
  }
}
```

`Accept` does not describe the request body, and `Content-Type` is not how the client requests a response format. If a request has no body, `Content-Type` is typically unnecessary for that request; `Accept` can still be sent to select the response format.

## What is content negotiation?

Content negotiation is the process by which a client and server select an appropriate representation for a request. A client may support multiple formats; a server may offer multiple representations of the same resource. The `Accept` header allows the client to express a preference order.

For example:

```http
Accept: application/hal+json;q=1.0, application/json;q=0.8, */*;q=0.1
```

`q` is a quality value from `0` to `1`, indicating the relative preference of a media range. The default value is `1`. `q=0` means the client does not accept that media range. In the example, the client prefers HAL first, then generic JSON, and finally any format if the server needs to fall back.

Clients can also use wildcards:

| Accept value | Meaning |
| --- | --- |
| `application/hal+json` | Accepts HAL JSON specifically. |
| `application/*` | Accepts subtypes belonging to the `application` type. |
| `*/*` | Accepts any media type. |

If `Accept` is omitted, the server typically treats the client as placing no specific restriction on the response media type. If multiple options match, the server chooses based on configuration, priority order, and application support. Do not assume all servers always choose the same representation when a client sends a wildcard.

## When media type negotiation fails

Content negotiation can fail in two common situations:

| HTTP status | Situation | Example |
| --- | --- | --- |
| `406 Not Acceptable` | The server cannot produce a response in a media type the client accepts. | The client sends only `Accept: application/xml` while the endpoint only returns HAL. |
| `415 Unsupported Media Type` | The server does not support the format of the request body sent. | The client sends `Content-Type: application/xml` while the endpoint only accepts JSON. |

These two statuses describe two different directions. `406` relates to the response representation; `415` relates to the format of the request content. Validation errors on JSON data are usually a different error, such as `400 Bad Request` or an application-defined status.

## Media types in Spring Framework

Spring represents media types with the `org.springframework.http.MediaType` class. This class helps parse, compare, and check compatibility instead of handling strings manually.

```java
import org.springframework.http.MediaType;

MediaType json = MediaType.APPLICATION_JSON;
MediaType plainText = MediaType.TEXT_PLAIN;
MediaType custom = MediaType.parseMediaType(
        "application/vnd.example.order-v2+json");
String type = custom.getType();
String subtype = custom.getSubtype();
```

When checking compatibility with `isCompatibleWith(...)`, note that Spring compares media ranges according to type/subtype and wildcard rules; the `+json` structured suffix does not automatically turn a specialized media type into `application/json`. You should not infer that any JSON-based media type can substitute for `application/json` in every contract or every content negotiation. Use `MediaType` to work with the specific media type that the API declares.

Spring HATEOAS adds constants in `org.springframework.hateoas.MediaTypes`:

```java
import org.springframework.hateoas.MediaTypes;

MediaTypes.HAL_JSON;             // application/hal+json
MediaTypes.HAL_JSON_VALUE;       // String used in annotations
MediaTypes.HAL_FORMS_JSON;       // application/prs.hal-forms+json
MediaTypes.HAL_FORMS_JSON_VALUE;
```

These constants prevent typos in media type strings and make clear which representation an endpoint exposes. HAL JSON uses `_links` and `_embedded`; HAL-FORMS adds `_templates` to describe actions with inputs.

## Declaring media types in controllers

In Spring MVC, `produces` specifies the response media types a handler can produce; `consumes` restricts the request body media types a handler accepts.

```java
import java.util.UUID;

import org.springframework.hateoas.EntityModel;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService service;
    private final OrderAssembler assembler;

    OrderController(OrderService service, OrderAssembler assembler) {
        this.service = service;
        this.assembler = assembler;
    }

    @GetMapping(value = "/{id}", produces = MediaTypes.HAL_JSON_VALUE)
    EntityModel<OrderDto> one(@PathVariable UUID id) {
        return assembler.toModel(service.findById(id));
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaTypes.HAL_JSON_VALUE)
    ResponseEntity<EntityModel<OrderDto>> create(
            @RequestBody CreateOrderRequest request) {
        Order created = service.create(request);
        EntityModel<OrderDto> model = assembler.toModel(created);

        return ResponseEntity
                .created(model.getRequiredLink("self").toUri())
                .body(model);
    }
}
```

The client calls the detail endpoint with `Accept: application/hal+json`. For the creation endpoint, the request body must have `Content-Type: application/json`; the response is selected via `Accept` and declares HAL. The types `Order`, `OrderDto`, `OrderService`, `OrderAssembler`, and `CreateOrderRequest` are illustrative application components.

If an endpoint supports multiple representations, you can declare multiple values in `produces` or create corresponding handlers/representations. Ensure that message converters can serialize the return type into each declared media type.

## Message converters and media types

In Spring MVC, `HttpMessageConverter` reads request bodies and writes response bodies. Converters are selected based on the Java type, the request/response media type, and application configuration.

| Task | Spring MVC component |
| --- | --- |
| Read JSON request into DTO | Jackson HTTP message converter |
| Write DTO as JSON | Jackson HTTP message converter |
| Write `EntityModel`/`CollectionModel` as HAL | Spring HATEOAS hypermedia message converter |
| Select handler by media type | Request mapping with `consumes`/`produces` and content negotiation |

With WebFlux, the corresponding mechanism uses `HttpMessageReader` and `HttpMessageWriter`/codecs. Therefore, a WebFlux application needs configuration and starters suited to the WebFlux stack; do not assume Servlet converters are used as-is.

When a response contains an `EntityModel` but is missing `_links`, check the return type, the requested media type, and the hypermedia converter. A DTO having a field named `links` does not automatically turn it into a HAL representation.

## Media types and caching

If the same URI can return different representations depending on `Accept`, intermediate caches need to know which header the response varies on. The server often needs to send:

```http
Vary: Accept
```

`Vary: Accept` instructs caches to separate response variants by the `Accept` header value. Without this information in a compliant caching system, a client could mistakenly receive a response cached for a different media type.

The cache key also depends on other headers if the representation varies by them. Do not add `Vary` arbitrarily; configure it according to the factors that actually alter the response and your application's caching policy.

## Media types are not languages or content encodings

Several HTTP headers relate to how the client receives content, but are not media types:

| Header | Meaning |
| --- | --- |
| `Accept-Language` | The natural language the client prefers, for example `vi`, `en`. |
| `Content-Encoding` | How the body is encoded/compressed at the transport layer, for example `gzip`, `br`. |
| `Content-Disposition` | Hint for how the browser should handle the content, such as downloading a file with a given name. |
| `Accept-Encoding` | The content codings the client can decompress. |

For example, a response can have `Content-Type: application/json`, `Content-Encoding: gzip`, and `Content-Language: vi`. JSON is the media type; gzip is the content coding; Vietnamese is the language of the content. Do not use `Accept-Language` to choose between HAL and JSON.

## Testing media types with MockMvc

Tests should verify both content negotiation and representation structure. Example of an endpoint returning HAL:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMediaTypeTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsHalWhenClientAcceptsHal() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href").exists());
    }

    @Test
    void rejectsUnsupportedAcceptType() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", "o-42")
                        .accept(MediaType.APPLICATION_XML))
                .andExpect(status().isNotAcceptable());
    }
}
```

The test fixture needs order `o-42`. The `406` test assumes the endpoint only supports HAL and the application has no other XML converter or handler. If the application supports XML, pick a media type unsupported by the endpoint in the test.

For endpoints accepting JSON, test `415` by sending a request body with a `Content-Type` not accepted by `consumes`. With WebFlux, use `WebTestClient` for similar checks.

Useful assertions:

- The response `Content-Type` is compatible with the requested media type.
- `_links` and `_embedded` are present when the response is HAL.
- `_templates` appears when the response is HAL-FORMS and affordances are exposed.
- JSON requests are read properly when `Content-Type` matches.
- `406` and `415` occur according to the application's content negotiation contract.
- The `Vary` cache header is present if the response varies by `Accept`.

## Common mistakes

| Issue | Consequence | How to handle |
| --- | --- | --- |
| Confusing `Accept` with `Content-Type` | Client requests the wrong format or server misreads the body. | `Accept` selects the response; `Content-Type` describes the body being sent. |
| Returning HAL with `application/json` | Client does not know the response follows HAL structure. | Declare `application/hal+json`. |
| Treating all `+json` as `application/json` | Client misunderstands the semantics of specialized representations. | Use the exact media type and format-specific parser. |
| Omitting `produces`/`consumes` when strict limits are needed | Handlers may be selected or rejected unexpectedly. | Declare appropriate media types and test negotiation. |
| Missing converter/codec | Spring cannot read or write the body for the media type. | Check the corresponding starter and message converter/codec. |
| Ignoring `Vary: Accept` | Caches may serve the wrong response variant. | Declare `Vary` when responses depend on `Accept`. |
| Confusing `Accept-Language` with media type | Wrong representation selected. | Use a separate language header for localization. |

## Design principles

- Choose media types that accurately reflect the structure and semantics of the representation.
- Use `type/subtype` along with parameters according to the format's conventions.
- Distinguish `+json` syntax from the specific semantics of HAL or specialized media types.
- Use `Accept` to negotiate responses and `Content-Type` to describe bodies.
- In Spring, use `MediaType`, `MediaTypes`, `produces`, and `consumes` instead of arbitrary string concatenation.
- Ensure message converters or WebFlux codecs support the declared media types.
- Handle `406` and `415` consistently with the API contract.
- Test media types, hypermedia structure, and cache variation.

Media types form the foundation for clients and servers to agree on how HTTP representations are interpreted. In Spring HATEOAS, choosing the right media type also determines which conventions the client uses to read hypermedia: HAL for links and embedded resources, HAL-FORMS for links alongside action templates. When headers, converters, and response structures align, clients can consume the API properly and continue navigating according to the contract exposed by the server.
# What is a media type?

When a REST API returns data, the client needs to know how to interpret the body of the HTTP response. A JSON string, an XML document, and a PNG image have different structures; a client cannot always guess the right format just by looking at the data bytes. HTTP uses **media types** to declare the kind of content sent in a request or response.

In Spring HATEOAS, the media type also indicates which convention the hypermedia representation uses. The same order can be represented as plain JSON, HAL JSON with `_links` and `_embedded` relations, or HAL-FORMS with templates describing actions. Understanding media types helps design clear API contracts and lets clients choose the appropriate format.

## 1. What does a media type describe?

A media type is an identifier for a content format and how that content should be interpreted. In HTTP, it commonly appears in the `Content-Type` or `Accept` header.

A media type has the general structure:

~~~text
type/subtype
~~~

For example:

| Media type | Typical content represented |
|---|---|
| `application/json` | JSON data |
| `application/xml` | XML data |
| `text/plain` | Plain text |
| `text/html` | HTML document |
| `image/png` | PNG image |
| `application/hal+json` | Hypermedia representation per HAL, using JSON syntax |
| `application/prs.hal-forms+json` | Representation per HAL-FORMS, using JSON syntax |

`type` groups broad categories of content such as `application`, `text`, `image`, `audio`, or `video`. `subtype` identifies the specific format within that group.

A media type is neither a filename nor a URL extension. A response can be returned from `/orders/42` with HAL JSON content; the URL does not need to end in `.json` or `.hal`.

## 2. Type, subtype, and structured syntax suffixes

In `application/hal+json`:

- `application` is the type.
- `hal+json` is the subtype.
- The `+json` part is a structured syntax suffix, indicating that the representation uses JSON syntax.

The suffix helps tools recognize the general syntactic structure. However, it does not erase the specific semantics of the subtype. `application/json` and `application/hal+json` can both be parsed as JSON, yet their contracts differ.

Plain JSON example:

~~~json
{
  "id": 42,
  "status": "PAID"
}
~~~

HAL JSON example:

~~~json
{
  "id": 42,
  "status": "PAID",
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

A JSON parser can read both payloads. But only by knowing the media type and HAL conventions does the client understand that `_links.self` is the link to the current resource and `_links.customer` is the relation to the customer resource.

Therefore, you should not arbitrarily use `application/json` as a substitute for a hypermedia media type simply because both use JSON syntax.

## 3. Media type parameters

Media types can be accompanied by parameters to provide additional information for the representation or how content is processed.

For example:

~~~http
Content-Type: application/json; charset=UTF-8
Accept: application/hal+json; profile="https://api.example.com/profiles/orders"
~~~

The part after the semicolon is the parameter:

- `charset` describes the character set of textual content in formats that use this parameter.
- `profile` can identify an additional profile for the representation, if the media type and API contract define how to use it.

A parameter does not create a completely new media type. `application/json; charset=UTF-8` is still `application/json` with an accompanying parameter.

When comparing media types, examine the type, subtype, and any parameters meaningful in the contract. Do not automatically assume every parameter can be ignored.

## 4. How do Content-Type and Accept differ?

These two headers are often confused:

- `Content-Type` describes the format of the body being sent.
- `Accept` lists the media types the sender can receive.

For example, a client creates an order using JSON while wanting a HAL representation in return:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": 7,
  "shippingAddress": "12 Nguyen Hue"
}
~~~

The server may return:

~~~http
HTTP/1.1 201 Created
Content-Type: application/hal+json
Location: /orders/42

{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

Here:

1. `Content-Type: application/json` states that the request body is plain JSON.
2. `Accept: application/hal+json` states that the client wants the response in HAL.
3. `Content-Type: application/hal+json` in the response confirms the server returned HAL JSON.

Request and response can use two different media types. This is a very common scenario in hypermedia-enabled APIs.

## 5. What is content negotiation?

**Content negotiation** is the process by which parties select a representation suited to each other's capabilities and requirements. In HTTP, the client typically sends `Accept`; the server selects a media type the endpoint can provide.

For example, a client accepts HAL first, then plain JSON:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/hal+json, application/json;q=0.8
~~~

The `q` parameter expresses relative preference:

- `q=1.0` is the highest default priority level.
- `q=0.8` has lower priority.
- `q=0` means the corresponding media type is not acceptable.

The client can also use wildcards:

~~~http
Accept: application/*, */*;q=0.5
~~~

`application/*` accepts subtypes in the application group; `*/*` accepts any media type unless excluded by a more specific rule.

A server can support multiple representations for the same resource. Content negotiation then selects the format requested by the client rather than forcing all clients to use a single response structure.

## 6. Media types and REST representations

A resource is the conceptual entity provided by an API, such as order number 42. A representation is how the server describes that resource in a given HTTP exchange.

The same resource can have multiple representations:

| Resource | Media type | Characteristics |
|---|---|---|
| Order 42 | `application/json` | JSON data fields |
| Order 42 | `application/hal+json` | Data along with `_links` and `_embedded` |
| Order 42 | `application/prs.hal-forms+json` | HAL data along with action templates |

The media type tells the client how to interpret the representation. It does not necessarily change the resource itself or the server-side business logic.

For example, the order status remains `PAID` whether the server returns plain JSON or HAL. What changes is how that status is packaged and what hypermedia capabilities are advertised alongside it.

## 7. Media types in Spring HATEOAS

Spring HATEOAS provides media types to represent resources according to different hypermedia conventions.

| Media type | Spring HATEOAS constant | Purpose |
|---|---|---|
| HAL JSON | `MediaTypes.HAL_JSON` | Links and embedded resources per HAL |
| HAL-FORMS JSON | `MediaTypes.HAL_FORMS_JSON` | HAL along with templates describing actions |
| Plain JSON | `MediaType.APPLICATION_JSON` | JSON data without default HAL semantics |

String constants used in annotations have a `_VALUE` suffix, such as `MediaTypes.HAL_JSON_VALUE` and `MediaTypes.HAL_FORMS_JSON_VALUE`.

HAL JSON uses special fields such as `_links` and `_embedded`. HAL-FORMS extends the representation to advertise templates in `_templates`, helping clients discover methods, targets, and input metadata.

Simply having a `_links` field in a response does not automatically make it HAL. The media type and representation contract must match the serialized structure.

## 8. Configuring hypermedia media types

In a Spring Boot application using the appropriate Spring HATEOAS starter, many hypermedia settings can be auto-configured. When configuring Spring HATEOAS manually, you can enable support for the desired media types using `@EnableHypermediaSupport`.

Example enabling HAL:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {}
~~~

If the API needs both HAL and HAL-FORMS, both can be registered:

~~~java
@Configuration
@EnableHypermediaSupport(type = {
    HypermediaType.HAL,
    HypermediaType.HAL_FORMS
})
class HypermediaConfiguration {}
~~~

Exact configuration depends on the Spring HATEOAS version and how the application initializes message converters. Avoid duplicate configuration registration if Spring Boot already auto-configures the necessary converters.

## 9. Declaring media types in controllers

Spring MVC allows restricting accepted or produced media types using `consumes` and `produces`.

- `consumes` restricts the media type of the request body.
- `produces` restricts the media type of the response.

Example of an endpoint accepting JSON and returning HAL:

~~~java
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
public class OrderController {

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaTypes.HAL_JSON_VALUE
    )
    public ResponseEntity<EntityModel<OrderDto>> create(
            @RequestBody CreateOrderRequest request) {

        Order order = orderService.create(request);

        EntityModel<OrderDto> model = orderAssembler.toModel(order);

        return ResponseEntity
            .created(model.getRequiredLink(IanaLinkRelations.SELF).toUri())
            .body(model);
    }
}
~~~

In the example:

- `consumes` specifies that the endpoint accepts a request body in `application/json`.
- `produces` specifies that the response is declared as `application/hal+json`.
- `EntityModel` carries the DTO content along with links.
- The appropriate message converter is responsible for serializing the representation according to the negotiated media type.

For GET endpoints without a request body, usually only `produces` needs to be declared:

~~~java
@GetMapping(
    value = "/{id}",
    produces = MediaTypes.HAL_JSON_VALUE
)
public EntityModel<OrderDto> one(@PathVariable Long id) {
    return orderAssembler.toModel(orderService.findById(id));
}
~~~

## 10. One endpoint supporting multiple media types

A resource can support multiple formats. For example, a GET endpoint can return HAL or HAL-FORMS depending on `Accept`.

~~~java
@GetMapping(
    value = "/{id}",
    produces = {
        MediaTypes.HAL_JSON_VALUE,
        MediaTypes.HAL_FORMS_JSON_VALUE
    }
)
public EntityModel<OrderDto> one(@PathVariable Long id) {
    return orderAssembler.toModel(orderService.findById(id));
}
~~~

The hypermedia configuration must support the declared media types. The client can choose:

~~~http
GET /orders/42
Accept: application/hal+json
~~~

or:

~~~http
GET /orders/42
Accept: application/prs.hal-forms+json
~~~

The same resource can be serialized in different formats. HAL-FORMS is only useful when the representation has appropriate affordances/templates; if the API exposes no actions, the response may not have meaningful `_templates`.

If an API only supports one media type, declare that exact media type. Do not declare multiple formats that the message converters or representation cannot actually produce.

## 11. consumes, produces, and common HTTP errors

When the media type of a request or response does not match the endpoint contract, Spring MVC may return the following HTTP errors:

| Situation | Status | Meaning |
|---|---|---|
| Request body sends a media type not in `consumes` | 415 Unsupported Media Type | The server does not accept the format of the body sent |
| `Accept` has no format the endpoint can return | 406 Not Acceptable | The server cannot produce a representation the client requests |
| Body has a valid media type, but invalid structure or unparseable content | Usually 400 Bad Request | Request data is invalid |
| Body parses, but violates validation | Usually 400 Bad Request | Data does not meet input requirements |

Example of an endpoint accepting only JSON:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
public ResponseEntity<Void> create(
        @RequestBody CreateOrderRequest request) {
    // Handle order creation.
    return ResponseEntity.accepted().build();
}
~~~

If the client sends `Content-Type: text/plain`, the request does not match `consumes` and may receive 415.

If the endpoint only has `produces = application/hal+json` yet the client exclusively requests `application/xml`, the server cannot satisfy Accept and may return 406.

Do not confuse 415 with 406: 415 relates to the format of the body sent; 406 relates to the response format the client wants to receive.

## 12. Media type, charset, and content encoding

A media type describes the kind of representation. Several other headers describe transport attributes:

| Header | Role |
|---|---|
| `Content-Type` | Content type of the body |
| `Accept` | Response types accepted by the client |
| `Content-Encoding` | How the body is encoded/compressed, e.g., gzip |
| `Accept-Encoding` | Content encodings accepted by the client |
| `Content-Language` | Language of the content |
| `Accept-Language` | Client's preferred language |

For example, a response can be HAL JSON compressed with gzip:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Content-Encoding: gzip
Vary: Accept, Accept-Encoding
~~~

Here the media type is still HAL JSON. gzip only changes how the body is encoded when transmitted over the network.

Do not use `Content-Type` to describe gzip, language, or API version. Each header has its own responsibility.

## 13. Media types and caching

If a server returns multiple representations depending on `Accept`, a cache needs to distinguish responses generated from different choices.

For example:

- Client A requests `application/hal+json`.
- Client B requests `application/prs.hal-forms+json`.

If a cache shares a HAL response for a HAL-FORMS request, the client may receive the wrong format. The `Vary: Accept` header tells caches that the response depends on the Accept value.

Similarly, if the response also depends on `Accept-Encoding`, `Vary: Accept-Encoding` may be needed.

Using `Vary` and cache policies must match how reverse proxies, CDNs, or intermediate caches are configured. Do not assume all caches understand representation choices if the server does not advertise them.

## 14. Media types do not replace versioning or relations

A media type can participate in an API versioning strategy, but by itself it does not solve all compatibility issues.

For example, an API may publish a profile or specialized media type when a representation has a significantly different contract. However, you should not create a new media type for every minor change if fields and relations can be extended in a compatible way.

Distinguish between:

- **Media type:** how the representation is interpreted.
- **Relation:** the meaning of a hypermedia link, such as `self`, `next`, or an extension relation.
- **URI:** the address locating a resource or action.
- **Version:** convention for managing contract changes over time.
- **Profile:** additional description of constraints or meanings of a representation in a specific context.

An API can keep `application/hal+json` and add new relations without needing a different media type. Change the media type only when the interpretation or contract structure needs to be clearly distinguished.

## 15. Testing media types with MockMvc

Tests need to verify both the response format and content negotiation behavior.

Testing a HAL response:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON
    ))
    .andExpect(jsonPath("$._links.self.href").exists());
~~~

Testing a HAL-FORMS response:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaTypes.HAL_FORMS_JSON)
    )
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_FORMS_JSON
    ));
~~~

Testing an endpoint rejecting an unsupported request media type:

~~~java
mockMvc.perform(
        post("/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("not-json")
    )
    .andExpect(status().isUnsupportedMediaType());
~~~

Testing an endpoint not supporting Accept:

~~~java
mockMvc.perform(
        get("/orders/42")
            .accept(MediaType.APPLICATION_XML)
    )
    .andExpect(status().isNotAcceptable());
~~~

Cases that should be in the test suite:

- Request with `Accept: application/hal+json` receives the proper HAL Content-Type.
- Request with `Accept: application/prs.hal-forms+json` receives the proper HAL-FORMS Content-Type.
- HAL response contains `_links` and `_embedded` per the contract.
- HAL-FORMS response contains templates when the representation exposes affordances.
- `consumes` rejects unsupported request bodies.
- `produces` rejects incompatible Accept headers.
- Appropriate `Vary` cache headers when responses depend on Accept or Accept-Encoding.

## 16. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Using `application/json` for a HAL representation | Client does not know to interpret `_links` per HAL | Declare `application/hal+json` |
| Confusing `Accept` with `Content-Type` | Selecting the wrong request or response format | `Content-Type` describes the sent body; `Accept` selects the response |
| Thinking `+json` makes all subtypes identical | Loss of hypermedia semantics | Distinguish JSON syntax from media type semantics |
| Declaring `produces` without a matching converter | Cannot serialize the representation | Enable media type support and check message converters |
| Declaring `consumes` that does not match the request | Client receives 415 | Send the right Content-Type or adjust the contract |
| Client requests an unsupported media type | Client receives 406 | Negotiate a media type supported by the endpoint |
| Treating HAL and HAL-FORMS as the same format | Client does not receive expected templates | Use the right media type and serializer |
| Cache does not distinguish Accept | May return the wrong representation | Configure `Vary: Accept` when needed |
| Using media types as relations or versions | Contract is hard to understand and evolve | Separate media type, relation, URI, profile, and version |

## 17. Workflow for choosing media types for a REST API

When designing an endpoint in Spring HATEOAS, follow this sequence:

1. Identify the representation the client needs to receive.
2. Choose a media type that accurately describes the format and representation semantics.
3. Use `Content-Type` to describe the request or response body.
4. Use `Accept` for the client to request the desired representation.
5. Declare `consumes` for the request body and `produces` for the response if strict limits are needed.
6. Configure hypermedia support and the corresponding message converters.
7. Handle 406 and 415 according to the actual incompatibility cause.
8. Consider `Vary` when caches hold multiple representations by header.
9. Test media types, HAL/HAL-FORMS structure, and content negotiation at the HTTP level.

A media type is part of the HTTP contract: it tells how a body is formatted and interpreted. In Spring HATEOAS, choosing the right media type helps clients recognize HAL or HAL-FORMS representations, discover links and actions according to convention, and enables the API to serve multiple types of clients while keeping resource representation consistent.
