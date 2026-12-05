# Content-Type header

In HTTP, **Content-Type** indicates the format of the message body carried by a request or response. The server uses the request's Content-Type to select how to read the payload; the client uses the response's Content-Type to know how to parse the received representation.

In REST APIs using Spring HATEOAS, Content-Type is especially important because a resource can be represented using multiple media types. For example, an order collection can be returned as HAL JSON with the `application/hal+json` media type, while the request body for creating an order can still use `application/json`. If the API supports HAL-FORMS, the response may use `application/prs.hal-forms+json`, and the form template describes the media type the client must send when executing the operation.

Content-Type must be understood alongside `Accept`, `consumes`, and `produces`. Content-Type describes the present body; Accept indicates which format the client wants to receive; consumes limits the request formats an endpoint accepts; produces limits the response formats an endpoint can generate. Confusing these concepts often leads to 400, 406, or 415 errors.

After this lesson, you can:

- Explain the syntax and meaning of HTTP Content-Type.
- Distinguish Content-Type from Accept, Content-Encoding, and per-property media types.
- Understand how Spring MVC uses HttpMessageConverter.
- Declare consumes and produces for Spring HATEOAS endpoints.
- Choose appropriate media types for HAL, HAL-FORMS, JSON Merge Patch, and JSON Patch.
- Understand how Content-Type in a HAL-FORMS template differs from the response's Content-Type.
- Diagnose 406 Not Acceptable and 415 Unsupported Media Type errors.
- Test request/response media types with MockMvc.

## What is Content-Type?

Content-Type is an HTTP representation header describing the format of the message body. Its value typically takes the form:

~~~http
Content-Type: type/subtype
~~~

Example:

~~~http
Content-Type: application/json
~~~

The value `application/json` indicates the body is JSON. A media type can include parameters:

~~~http
Content-Type: text/html; charset=UTF-8
Content-Type: multipart/form-data; boundary=----FormBoundary7MA4YWxkTrZu0gW
Content-Type: application/merge-patch+json
~~~

A media type consists of a type and a subtype. Parameters after the semicolon provide additional information needed to interpret the content. For example, `multipart/form-data` requires a boundary to separate parts in the body.

Content-Type describes the format of the specific body in the message. It does not describe the resource itself, determine the HTTP method, or indicate which operations the server supports.

### Request Content-Type

When a client sends a request with a body, Content-Type tells the server which format the body is encoded in:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "productId": 900,
  "quantity": 2
}
~~~

In the example:

- Content-Type `application/json` describes the body the client is sending.
- Accept `application/hal+json` asks the server to return the response in HAL JSON.
- POST is the method identifying the operation on the collection.

The server needs a reader compatible with the request's media type. If the endpoint only accepts JSON and the client sends `text/plain`, the server may reject the request with 415 Unsupported Media Type.

### Response Content-Type

A response also carries Content-Type so the client knows the body format:

~~~http
HTTP/1.1 201 Created
Content-Type: application/hal+json
Location: /orders/42

{
  "id": 42,
  "status": "CREATED",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
~~~

The response above is HAL JSON. The client needs a HAL-capable parser or must at least understand HAL structure to read `_links`.

If a response has no body, such as `204 No Content`, Content-Type is usually unnecessary because there is no representation to describe.

## Distinguishing Content-Type and Accept

This is the pair of headers most easily confused when building REST APIs:

| Header | Direction | Question answered | Example |
| --- | --- | --- | --- |
| Content-Type | Current body of request or response | What format is this body encoded in? | application/json |
| Accept | Client's request | What format does the client want to receive for the response? | application/hal+json |

Example of a client sending JSON while wanting HAL:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "productId": 900,
  "quantity": 2
}
~~~

There is no conflict between the two headers. The request body is input JSON; the response is the HAL representation of the newly created order.

Conversely, if the client sends `Content-Type: application/hal+json`, it means the client is sending a body formatted as HAL JSON. The server only accepts it if the endpoint supports that media type. Asking for HAL in `Accept` does not mean the request body must also be HAL.

### Content-Type differs from Content-Encoding

Content-Type describes the data format after decoding content coding. Content-Encoding describes how the body is encoded or compressed during transmission:

~~~http
Content-Type: application/json
Content-Encoding: gzip
~~~

The body in the example is still JSON, but gzip-compressed. Do not use `Content-Type: application/gzip` instead of `Content-Encoding` when the decompressed content is JSON.

### Content-Type differs from charset

Charset is a parameter describing the character set of certain textual media types. For example:

~~~http
Content-Type: text/plain; charset=UTF-8
~~~

For JSON exchanged between systems, UTF-8 is the encoding to use. Many modern frameworks emit `application/json` without adding a charset parameter. Clients should not require a separate charset parameter to infer JSON structure.

## Media types in Spring MVC

Spring MVC uses `HttpMessageConverter` to read request bodies and write response bodies. A converter is chosen based on:

- The Java type of the parameter or return value.
- The request's Content-Type when reading the body.
- The request's Accept and the media types the endpoint can `produces` when writing the response.
- The converters and configuration registered in the application context.

For example, the Jackson converter reads JSON into a DTO and writes a DTO to JSON. When Spring HATEOAS is enabled with appropriate HAL configuration, the hypermedia converter can serialize `RepresentationModel`, `EntityModel`, and `CollectionModel` into HAL JSON.

### consumes: media types accepted by an endpoint

`consumes` declares the media types an endpoint accepts for the request body:

~~~java
@PostMapping(
    path = "/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
EntityModel<OrderResponse> create(
        @RequestBody CreateOrderRequest request) {
    // ...
}
~~~

Spring matches the request's Content-Type against `consumes`. If no mapping accepts the sent media type, the request is typically rejected with 415 Unsupported Media Type.

### produces: media types an endpoint can return

`produces` declares the media types of the response representation:

~~~java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
CollectionModel<EntityModel<OrderResponse>> all() {
    // ...
}
~~~

Spring uses `produces` along with the client's Accept to choose the matching handler and converter. If the client only accepts `application/xml` while the endpoint only `produces` HAL JSON, the server typically returns 406 Not Acceptable.

### Combining consumes and produces

An endpoint can constrain both directions at the same time:

~~~java
@PostMapping(
    path = "/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaTypes.HAL_JSON_VALUE
)
ResponseEntity<EntityModel<OrderResponse>> create(
        @Valid @RequestBody CreateOrderRequest request) {

    Order created = orderService.create(request);
    EntityModel<OrderResponse> body = assembler.toModel(created);

    return ResponseEntity
        .created(URI.create(body.getRequiredLink("self").getHref()))
        .contentType(MediaTypes.HAL_JSON)
        .body(body);
}
~~~

The example assumes `OrderService` and the assembler are injected, `CreateOrderRequest` is the input DTO, and the assembler creates the self link. `consumes` constrains the JSON request body; `produces` and the `ResponseEntity`'s Content-Type describe the HAL response.

Normally Spring can automatically choose the response Content-Type from the converter and negotiation. Calling `contentType(...)` explicitly is helpful when the API needs to fix the response representation. There is no need to set the header manually if the converter already produces the right media type.

## Content-Type in Spring HATEOAS and HAL

HAL JSON uses the `application/hal+json` media type. In Spring HATEOAS, use constants to avoid typos:

~~~java
import org.springframework.hateoas.MediaTypes;

MediaTypes.HAL_JSON
MediaTypes.HAL_JSON_VALUE
~~~

An endpoint can expose HAL:

~~~java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
CollectionModel<OrderModel> all() {
    return assembler.toCollectionModel(orderService.findAll());
}
~~~

Client request:

~~~http
GET /orders HTTP/1.1
Accept: application/hal+json
~~~

Server response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/hal+json
~~~

HAL JSON is a specific JSON-based media type. It tells receivers that the body is not just arbitrary JSON, but adheres to the HAL hypermedia structure including properties such as `_links` and `_embedded`.

### application/json and application/hal+json are not synonymous

Both use JSON syntax, yet their semantics differ:

- `application/json` denotes generic JSON.
- `application/hal+json` denotes JSON following the HAL structure.

A plain JSON parser can read HAL syntax, but may not know how to navigate relations or interpret embedded resources. HATEOAS APIs should declare the proper media type so clients know the representation carries hypermedia semantics.

Do not set `Content-Type: application/json` for a HAL body just because the body uses JSON syntax. Return the media type matching the actual representation format.

### Configuring HAL support

In a Spring Boot application, use the appropriate Spring HATEOAS dependency, usually `spring-boot-starter-hateoas`. Boot's auto-configuration can register hypermedia components automatically. With manual Spring MVC configuration, enable HAL support via Spring HATEOAS configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = HypermediaType.HAL)
class HypermediaConfiguration {
}
~~~

Simply adding `produces = application/hal+json` does not automatically turn an arbitrary object into HAL. The controller must return an appropriate representation model and the application must have the matching hypermedia converter.

## Content-Type in HAL-FORMS

HAL-FORMS is a hypermedia media type extending HAL to describe templates and affordances. HAL-FORMS responses use `application/prs.hal-forms+json`.

Client requesting the representation:

~~~http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
~~~

In HAL-FORMS, a template can contain a `contentType` property:

~~~json
{
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  },
  "_templates": {
    "update": {
      "method": "PATCH",
      "contentType": "application/merge-patch+json",
      "properties": [
        {
          "name": "deliveryNote",
          "type": "text"
        }
      ]
    }
  }
}
~~~

Two places must be distinguished:

- The HTTP header `Content-Type: application/prs.hal-forms+json` describes the template response the server just returned.
- The template property `contentType: application/merge-patch+json` describes the media type the client must use when sending a payload to execute the PATCH affordance.

When the client executes the update template, the request may look like:

~~~http
PATCH /orders/42 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/hal+json

{
  "deliveryNote": "Deliver at the reception desk"
}
~~~

A HAL-FORMS response does not force the client to send its body back in HAL-FORMS. The client must follow the method, target, and `contentType` described in the template.

### Property type is not Content-Type

In HAL-FORMS, each property can have a `type` such as `text`, `email`, `date`, or `number`. This is a hint for input control types, not the HTTP body's media type.

Example:

~~~json
{
  "method": "POST",
  "contentType": "application/json",
  "properties": [
    {
      "name": "email",
      "type": "email"
    },
    {
      "name": "birthDate",
      "type": "date"
    }
  ]
}
~~~

Here `contentType` is `application/json`, while the `type` of `email` and `birthDate` specifies how the client can render the inputs. The client will send JSON containing the `email` and `birthDate` keys.

## Content-Type for PATCH formats

PATCH does not have a single body format. The patch document's media type determines the semantics the server must apply.

### JSON Merge Patch

JSON Merge Patch uses `application/merge-patch+json`. Example:

~~~http
PATCH /orders/42 HTTP/1.1
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Deliver at the reception desk"
}
~~~

Absent properties remain unchanged per Merge Patch semantics; properties with a `null` value indicate a request to remove the corresponding property. Objects are merged recursively and arrays are replaced as a single value.

A controller can declare:

~~~java
@PatchMapping(
    path = "/{id}",
    consumes = "application/merge-patch+json",
    produces = MediaTypes.HAL_JSON_VALUE
)
EntityModel<OrderResponse> mergePatch(
        @PathVariable Long id,
        @RequestBody JsonNode patchDocument) {
    Order updated = orderService.applyMergePatch(id, patchDocument);
    return assembler.toModel(updated);
}
~~~

`JsonNode` allows the service to distinguish omitted properties from properties with `null` values. The service must still validate updatable fields, data types, and business rules.

### JSON Patch

JSON Patch uses `application/json-patch+json`. The body is an array of operations:

~~~http
PATCH /orders/42 HTTP/1.1
Content-Type: application/json-patch+json

[
  {
    "op": "replace",
    "path": "/deliveryNote",
    "value": "Deliver at the reception desk"
  }
]
~~~

JSON Patch defines operations such as `add`, `remove`, `replace`, `move`, `copy`, and `test`. The server must restrict allowed paths and operations; do not let clients arbitrarily modify internal fields or fields that may only change through business workflows.

### Custom API formats

An API can use `application/json` for a custom partial-update DTO, provided semantics are clearly defined. If omitted properties and properties with `null` values both deserialize to `null`, a simple DTO may be insufficient to distinguish keeping a value from deleting it.

Do not attach Merge Patch or JSON Patch media types to a body whose semantics differ from their corresponding RFCs. A media type is a contract for interpreting content, not merely a decorative label.

## Parameterized media types and custom media types

Media types can include parameters to clarify interpretation:

~~~http
Content-Type: application/json; charset=UTF-8
Content-Type: multipart/form-data; boundary=----abc123
Content-Type: application/vnd.example.order+json
~~~

`application/vnd.example.order+json` is an example of a vendor media type. The `+json` suffix indicates JSON-based syntax, while the semantics of the media type remain defined by the vendor contract.

In Java, a media type can be parsed:

~~~java
MediaType vendorOrder = MediaType.parseMediaType(
    "application/vnd.example.order+json");
~~~

If an API uses a custom media type, register a converter or configure existing converters to read/write the appropriate data types. Do not assume the `+json` suffix automatically causes every custom converter to work properly in every configuration.

### Media types and versioning

Some APIs place versions into media types, for example:

~~~http
Accept: application/vnd.example.order-v2+json
~~~

This is a usable versioning strategy, though caching, documentation, and negotiation complexity must be considered. Do not change the media type simply because a compatible field was added to the representation. Choose a consistent versioning strategy and keep media type semantics stable.

## Common errors related to Content-Type

### 415 Unsupported Media Type

415 usually occurs when the server does not accept the request body's format or has no matching converter.

Example of a JSON-only endpoint:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
void create(@RequestBody CreateOrderRequest request) {
    // ...
}
~~~

The following request does not match:

~~~http
POST /orders
Content-Type: text/plain

{"productId":900}
~~~

Check:

- Did the client set Content-Type accurately for the body?
- Does the endpoint have `consumes` restricting the media type?
- Does the application have an `HttpMessageConverter` that reads that media type?
- Is the body actually encoded in the declared media type?

### 406 Not Acceptable

406 usually occurs when the server cannot generate a representation matching the client's Accept.

Example of a HAL-only endpoint:

~~~java
@GetMapping(produces = MediaTypes.HAL_JSON_VALUE)
CollectionModel<OrderModel> all() {
    // ...
}
~~~

Client requests:

~~~http
GET /orders
Accept: application/xml
~~~

If no converter or endpoint returns XML, the server may return 406. The client should send a media type the API declares it supports, such as `application/hal+json`.

### 400 Bad Request is not 415

If Content-Type is supported but the body has invalid syntax or cannot be deserialized into the DTO, the server typically returns 400 Bad Request. For example, declaring `application/json` when the body is missing a brace or sends a string for a numeric field.

Quick distinction:

| Status | Typical issue |
| --- | --- |
| 400 Bad Request | Body is invalid or cannot be read/validated per contract |
| 406 Not Acceptable | Server cannot produce a response matching Accept |
| 415 Unsupported Media Type | Server does not accept the request body's Content-Type |

The final status depends on exception handlers and application configuration; keep error mapping consistent.

## Testing Content-Type with MockMvc

Tests should verify both the request Content-Type sent and the response Content-Type returned.

Example of POST JSON and receiving HAL:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMediaTypeTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void acceptsJsonAndReturnsHal() throws Exception {
        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaTypes.HAL_JSON)
                .content("""
                    {
                      "productId": 900,
                      "quantity": 2
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(MediaTypes.HAL_JSON))
            .andExpect(header().exists("Location"));
    }
}
~~~

The test assumes valid input data, successful order creation by the service, and the endpoint returning 201 Created along with a HAL representation.

Testing 415 when the request sends an unsupported Content-Type:

~~~java
@Test
void rejectsUnsupportedRequestContentType() throws Exception {
    mockMvc.perform(post("/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .accept(MediaTypes.HAL_JSON)
            .content("productId=900"))
        .andExpect(status().isUnsupportedMediaType());
}
~~~

Testing 406 when the client requests an unsupported response format:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@Test
void rejectsUnsupportedAcceptType() throws Exception {
    mockMvc.perform(get("/orders")
            .accept(MediaType.APPLICATION_XML))
        .andExpect(status().isNotAcceptable());
}
~~~

The 406 test assumes the endpoint only `produces` HAL JSON and the application does not register an XML converter for that endpoint.

Cases to test:

1. Valid JSON requests are read into DTOs.
2. Requests with unsupported Content-Type receive 415.
3. Malformed JSON requests receive a 400 error.
4. Accept HAL JSON returns Content-Type HAL JSON.
5. Unsupported Accept media types receive 406.
6. HAL-FORMS responses return exact `application/prs.hal-forms+json`.
7. HAL-FORMS templates declare `contentType` appropriate for the affordance request.
8. JSON Merge Patch and JSON Patch are only accepted on endpoints with matching `consumes`.
9. 204 responses have no body and do not rely on Content-Type.
10. Custom media types are read/written by configured converters.

## Common mistakes

**Using Content-Type instead of Accept.** Content-Type describes the body being sent; Accept describes the response the client wants to receive.

**Assuming request and response must share the same media type.** A client can send `application/json` and receive `application/hal+json` in the same request.

**Setting application/json for HAL responses.** The JSON syntax is the same, but hypermedia semantics differ. Declare `application/hal+json` when the body is HAL.

**Thinking produces validates the request body.** `produces` constrains the response; `consumes` constrains the request's Content-Type.

**Thinking Content-Type in a HAL-FORMS template is a response header.** The template's `contentType` property describes the payload the client will send when executing the affordance.

**Using a property's type instead of a media type.** `type: email` is input control metadata; it does not replace `contentType: application/json`.

**Using PATCH media types with the wrong semantics.** Only declare `application/merge-patch+json` if the server actually applies JSON Merge Patch rules.

**Assuming the +json suffix suffices for converter support.** Custom media types still require proper converters and negotiation.

**Checking only the status code.** Verify the request Content-Type, response Content-Type, and representation structure as well.

## Conclusion

Content-Type describes the body format of an HTTP message. In Spring MVC, it participates in selecting `HttpMessageConverter` and is constrained at endpoints via `consumes`; `Accept` together with `produces` determines the response representation. With Spring HATEOAS, HAL JSON uses `application/hal+json`, HAL-FORMS uses `application/prs.hal-forms+json`, and each affordance payload can use `application/json`, JSON Merge Patch, or JSON Patch depending on the contract.

Choose media types matching the body's actual semantics, distinguish response headers from `contentType` inside HAL-FORMS templates, and avoid confusing input property types with HTTP media types. Test 400, 406, and 415 along with actual Content-Type headers to ensure client and server agree on how representations are exchanged.

References:

- RFC 9110 — HTTP Semantics, Content-Type: https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3
- RFC 9110 — Accept: https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1
- Spring Framework Reference — HTTP Message Conversion: https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- Spring HATEOAS Reference — HAL and HAL-FORMS: https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes
