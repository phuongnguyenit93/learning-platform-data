# Testing media types

## Objectives

After this lesson, you will be able to distinguish the media types of an HTTP response, a request body, and a link target; test that Spring HATEOAS returns the right HAL or HAL-FORMS format based on the `Accept` header; verify that the server rejects unsupported media types with the proper status code; and assert a link's `type` attribute in HAL using MockMvc.

## 1. Why test media types?

A hypermedia response can contain data, links, and metadata. Clients need to know the representation format to parse the structure properly and locate elements such as `_links`, `_embedded`, or `_templates`.

For example, the same order resource can be returned as HAL:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
```

Or as HAL-FORMS if the endpoint and converters support that format:

```http
HTTP/1.1 200 OK
Content-Type: application/prs.hal-forms+json
```

Both responses can describe the same order, yet their hypermedia structures and form-discovery capabilities differ. If a client requests HAL and the server returns an incompatible media type, the client may fail to decode the representation.

Testing media types helps confirm:

- The server returns the format requested by the client and supported by the endpoint.
- The `Content-Type` header reflects the actual representation.
- Request bodies are accepted only when their media type matches the contract.
- Links can advertise the expected media type of their targets.
- Unsupported requests receive clear HTTP statuses such as 406 or 415.

In Spring HATEOAS, testing does not stop at status 200. You must verify both the media type and the serialized hypermedia structure.

## 2. Distinguishing Accept, Content-Type, and link type

Three values often appear in the same API yet carry different meanings:

| Value | Where it appears | Meaning |
|---|---|---|
| `Accept` | Request header | Client declares the response media types it can receive |
| `Content-Type` | Request or response header | Media type of the body currently being transmitted |
| `type` | Link metadata in a representation | Hints the media type of the target resource |

Example of a client requesting HAL:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

Server returning a HAL representation:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
```

Inside the representation, a link can indicate that its target is a PDF:

```json
{
  "_links": {
    "invoice": {
      "href": "/orders/42/invoice",
      "type": "application/pdf"
    }
  }
}
```

In this example:

- `Accept: application/hal+json` requests the format of the current response.
- `Content-Type: application/hal+json` describes the current response body.
- `type: application/pdf` describes the expected media type of the `invoice` link target.

A link's `type` attribute is advisory metadata for clients. It does not replace checking `Content-Type` when the client actually calls the target, and it does not turn the current response into a PDF.

## 3. Hypermedia media types in Spring HATEOAS

Spring HATEOAS provides media type constants to avoid typing raw strings:

| Format | Constant | Media type |
|---|---|---|
| HAL JSON | `MediaTypes.HAL_JSON` | `application/hal+json` |
| HAL-FORMS JSON | `MediaTypes.HAL_FORMS_JSON` | `application/prs.hal-forms+json` |

Example declaring an endpoint that returns only HAL:

```java
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping(
        value = "/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public OrderModel getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

The `produces` attribute participates in handler method selection based on the `Accept` header. When a client requests `application/hal+json`, Spring MVC can select this mapping and use the corresponding message converter to serialize the representation.

If an application publishes only HAL, state that clearly in the contract and test requests with incompatible `Accept` headers.

## 4. Configuring multiple response formats

An endpoint can support multiple media types if the application registers the corresponding converters and the representation can be converted into each format.

Example mapping accepting HAL and HAL-FORMS:

```java
@GetMapping(
        value = "/orders/{id}",
        produces = {
                MediaTypes.HAL_JSON_VALUE,
                MediaTypes.HAL_FORMS_JSON_VALUE
        }
)
public OrderModel getOrder(@PathVariable UUID id) {
    return assembler.toModel(orderService.getRequired(id));
}
```

Clients can choose the format via `Accept`:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

Or:

```http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json
```

With appropriate Spring HATEOAS configuration, you can register support for hypermedia types via `@EnableHypermediaSupport`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.hateoas.config.EnableHypermediaSupport;
import org.springframework.hateoas.config.EnableHypermediaSupport.HypermediaType;

@Configuration
@EnableHypermediaSupport(type = {
        HypermediaType.HAL,
        HypermediaType.HAL_FORMS
})
public class HypermediaConfiguration {
}
```

In a Spring Boot application, part of the converter setup may already be auto-configured. Check the existing configuration before adding duplicate configuration. The essential requirement is that both the endpoint mapping and a message converter support the media type requested by tests.

Do not declare `produces` for a media type when the application has no converter to write the body. The mapping may match, yet the response will still fail to serialize as expected.

## 5. Testing a HAL response with MockMvc

MockMvc lets you send requests with an `Accept` header and verify both `Content-Type` and the body without opening a real HTTP port.

Example test for an endpoint returning HAL:

```java
import static org.hamcrest.Matchers.endsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderControllerMediaTypeTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsHalWhenClientAcceptsHal() throws Exception {
        mockMvc.perform(get("/orders/{id}", "42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(
                        MediaTypes.HAL_JSON))
                .andExpect(jsonPath("$._links.self.href")
                        .value(endsWith("/orders/42")));
    }
}
```

`contentTypeCompatibleWith(...)` checks for a compatible media type without requiring a character-for-character match on the header. This works well when responses include parameters such as charset.

With `@WebMvcTest`, mock services and import assemblers or configuration beans used by the controller. The snippet above focuses on assertions; fixtures and `@MockBean` declarations depend on your application structure.

Verify the HAL body as well. A response with the right `Content-Type` that lacks `_links` or serializes the representation as plain JSON still violates the hypermedia contract.

## 6. Testing HAL-FORMS

If an endpoint supports HAL-FORMS, tests must send the right media type in `Accept` and verify the matching `Content-Type`:

```java
@Test
void returnsHalFormsWhenClientRequestsHalForms() throws Exception {
    mockMvc.perform(get("/orders/{id}", "42")
                    .accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_FORMS_JSON));
}
```

If the representation has affordances producing templates, you can assert `_templates`:

```java
.andExpect(jsonPath("$._templates").exists());
```

Not every HAL-FORMS representation is required to have templates. Only add the `_templates` assertion when the endpoint actually publishes affordances or forms per the contract.

If a client requests HAL-FORMS while the endpoint supports only HAL, tests should not assume the server converts formats automatically across all configurations. Behavior depends on mappings, converters, and hypermedia configuration. Clearly define which media types an endpoint supports and test against that configuration.

## 7. Testing unsupported Accept headers

When an endpoint supports only HAL and a client requests XML, Spring MVC typically returns `406 Not Acceptable` because no representation satisfies `Accept`.

```java
@Test
void rejectsUnsupportedAcceptHeader() throws Exception {
    mockMvc.perform(get("/orders/{id}", "42")
                    .accept(MediaType.APPLICATION_XML))
            .andExpect(status().isNotAcceptable());
}
```

This test assumes the mapping has `produces = MediaTypes.HAL_JSON_VALUE` and the application does not register an XML representation for the endpoint. If the application includes an XML converter or another mapping supporting XML, adjust the fixture to test the actual contract.

Do not confuse 406 with 415:

- 406: the client requested a response media type that the server cannot produce.
- 415: the server does not accept the media type of the request body.

These are two errors on opposite sides of content negotiation.

## 8. Testing request body Content-Type

For endpoints accepting JSON, declare `consumes` to specify the request body format:

```java
import java.net.URI;

import jakarta.validation.Valid;

import org.springframework.hateoas.IanaLinkRelations;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;

@PostMapping(
        value = "/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<OrderModel> createOrder(
        @Valid @RequestBody CreateOrderRequest request) {
    Order created = orderService.create(request);
    OrderModel model = assembler.toModel(created);
    URI location = URI.create(
            model.getRequiredLink(IanaLinkRelations.SELF).getHref()
    );

    return ResponseEntity.created(location).body(model);
}
```

Valid request sending JSON:

```java
@Test
void acceptsJsonRequestBody() throws Exception {
    mockMvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaTypes.HAL_JSON)
                    .content("""
                            {
                              "customerId": "customer-7",
                              "note": "Deliver after 5 PM"
                            }
                            """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(header().exists(HttpHeaders.LOCATION));
}
```

Request sending an unsupported media type:

```java
@Test
void rejectsUnsupportedRequestContentType() throws Exception {
    mockMvc.perform(post("/orders")
                    .contentType(MediaType.TEXT_PLAIN)
                    .accept(MediaTypes.HAL_JSON)
                    .content("customer-7"))
            .andExpect(status().isUnsupportedMediaType());
}
```

When `consumes` accepts only JSON, a `text/plain` request does not match the mapping and is typically rejected with 415. This test verifies the request contract independently of the response format requested via `Accept`.

## 9. Testing a link's type attribute

In Spring HATEOAS, a `Link` can advertise the expected media type of the target resource using `withType(...)`.

Example of an order with a link to a PDF invoice:

```java
import org.springframework.hateoas.Link;
import org.springframework.http.MediaType;

Link invoiceLink = Link.of("/orders/42/invoice")
        .withRel("invoice")
        .withType(MediaType.APPLICATION_PDF_VALUE);
```

The HAL representation can serialize that metadata:

```json
{
  "_links": {
    "invoice": {
      "href": "/orders/42/invoice",
      "type": "application/pdf"
    }
  }
}
```

Test verifying that the link has the right relation, href, and type:

```java
@Test
void exposesTargetMediaTypeOnInvoiceLink() throws Exception {
    mockMvc.perform(get("/orders/{id}", "42")
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.invoice.href")
                    .value(endsWith("/orders/42/invoice")))
            .andExpect(jsonPath("$._links.invoice.type")
                    .value(MediaType.APPLICATION_PDF_VALUE));
}
```

This assertion checks link metadata inside the HAL representation. It does not prove that the invoice endpoint actually returns a PDF. To test the target, call that href in a separate test and verify the response `Content-Type: application/pdf`.

Example testing the target endpoint:

```java
mockMvc.perform(get("/orders/{id}/invoice", "42")
                .accept(MediaType.APPLICATION_PDF))
        .andExpect(status().isOk())
        .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PDF));
```

If the target supports multiple formats, test target negotiation separately. The `type` value on a link is a hint helping clients choose how to handle it; the actual response remains the final source of truth.

## 10. Testing media types with multiple links

A representation can include multiple links to different kinds of resources:

```json
{
  "_links": {
    "self": {
      "href": "/orders/42",
      "type": "application/hal+json"
    },
    "invoice": {
      "href": "/orders/42/invoice",
      "type": "application/pdf"
    },
    "events": {
      "href": "/orders/42/events",
      "type": "application/stream+json"
    }
  }
}
```

Clients can inspect `type` to select an appropriate handler before following a link. However, do not assume every link must include `type`. Many links point to hypermedia resources of the same media type or do not need to publish a hint.

In tests, assert `type` on links where the contract requires it:

```java
.andExpect(jsonPath("$._links.invoice.type")
        .value(MediaType.APPLICATION_PDF_VALUE))
.andExpect(jsonPath("$._links.events.type")
        .value("application/stream+json"));
```

Do not assert the order of links in JSON. Access them by relation because serialization order is not part of hypermedia semantics.

## 11. Testing media types with parameters

Some responses include extra parameters in `Content-Type`, such as charset. Strict string comparison can cause tests to fail even when the primary media type is compatible.

Prefer:

```java
.andExpect(content().contentTypeCompatibleWith(
        MediaTypes.HAL_JSON));
```

Over hardcoding a strict header string check:

```java
.andExpect(header().string(
        HttpHeaders.CONTENT_TYPE,
        "application/hal+json"
));
```

If the contract requires a specific parameter, assert that parameter separately. Otherwise, when you only need to guarantee that clients receive HAL, a media-type compatibility assertion expresses intent more clearly.

You can use `header().string(...)` when you need to check an exact header value, but avoid coupling tests to how the framework formats parameters unrelated to the contract.

## 12. Testing fallback and wildcard Accept

Clients may send `Accept: */*` when they do not restrict the response format. If an endpoint supports only HAL, the server can select HAL as the matching representation.

```java
@Test
void returnsDefaultSupportedRepresentationForWildcardAccept()
        throws Exception {

    mockMvc.perform(get("/orders/{id}", "42")
                    .accept(MediaType.ALL))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON));
}
```

The default outcome depends on the application's mappings, converters, and content negotiation configuration. If an application supports multiple formats without an explicit precedence order, configure or test the default selection rather than relying on converter registration order.

When a client sends multiple `Accept` values with quality factors, the server selects a representation according to negotiation rules and supported formats. Do not write tests assuming header order always determines the winner.

## 13. A complete media type test suite

For a Spring HATEOAS API, split tests by independent contracts:

| Case | Request | Key assertion |
|---|---|---|
| HAL response | `Accept: application/hal+json` | 200, HAL Content-Type, `_links` present |
| HAL-FORMS response | `Accept: application/prs.hal-forms+json` | 200, HAL-FORMS Content-Type |
| Unsupported Accept | `Accept: application/xml` | 406 when endpoint does not support XML |
| JSON request | `Content-Type: application/json` | Request is bound and processed |
| Unsupported request body | `Content-Type: text/plain` | 415 when endpoint accepts only JSON |
| Link target hint | Link with `type=application/pdf` | HAL JSON contains the right `type` |
| Target response | Call PDF link | Target Content-Type is PDF |
| Wildcard Accept | `Accept: */*` | Default representation per configuration |

A test suite can be organized into classes per controller or media type group. Each test should verify one primary behavior so failures point clearly to the root cause.

## 14. Common pitfalls

**Checking only status 200.** The response might return plain JSON instead of HAL. Assert `Content-Type` and `_links` structure.

**Confusing `Accept` with `Content-Type`.** One header specifies the response format the client accepts; the other describes the body being sent. Test both directions separately.

**Mistaking a link's `type` for the current response's Content-Type.** `type` describes the link target. Test the target response in a separate request.

**Declaring `produces` without a converter.** The mapping can accept requests while failing to serialize representations properly. Verify hypermedia and message converter configuration.

**Expecting 415 for an incompatible `Accept`.** That case is usually 406. 415 applies when the request body's media type is not accepted by the endpoint.

**Expecting 406 for an invalid request body format.** If `Content-Type` does not match `consumes`, the server typically returns 415.

**Comparing Content-Type with a rigid string.** Charset parameters can cause unnecessary test failures. Use `contentTypeCompatibleWith` when only comparing media types.

**Assuming HAL-FORMS always includes `_templates`.** Templates only appear when the representation publishes matching affordances. Only assert them when the endpoint actually provides forms.

**Assuming `type` on a link guarantees the target returns that format.** It is advisory metadata. Call the target and verify its actual response.

## 15. Design guidelines

- Use Spring HATEOAS's `MediaTypes` constants instead of typing hypermedia media type strings manually.
- Clearly specify `produces` for responses and `consumes` for request bodies.
- Assert both `Accept` and response `Content-Type` in MockMvc.
- Verify the HAL or HAL-FORMS structure in addition to the status code.
- Use 406 for unsupported response media types and 415 for unaccepted request body media types.
- Use `contentTypeCompatibleWith` when exact header parameter comparison is unnecessary.
- Test `Link.type` separately from the target's `Content-Type`.
- Call target links in separate tests when you need to confirm the actual media type returned.
- Assert `_templates` only when the API genuinely publishes affordances.
- Test wildcard or multi-value `Accept` headers according to your application's negotiation configuration.

## Conclusion

Testing media types protects representation exchange between clients and servers. With Spring HATEOAS, verify response media types such as HAL or HAL-FORMS, request body media types via `Content-Type`, and target media type hints via the `type` attribute on links. MockMvc can verify content negotiation, hypermedia structure, and 406/415 errors. When you need to prove that a target genuinely returns its advertised format, call the target and assert that response's `Content-Type` separately.

## References

- [Spring HATEOAS Reference – Hypermedia formats](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring HATEOAS API – MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [Spring HATEOAS API – Link](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/Link.html)
- [Spring Framework Reference – Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework Reference – MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [RFC 9110 – HTTP Semantics, Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12)
