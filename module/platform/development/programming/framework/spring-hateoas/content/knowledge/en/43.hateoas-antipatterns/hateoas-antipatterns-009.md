# Ignoring content negotiation

## Objectives

After this lesson, you will be able to recognize the mistake of ignoring content negotiation in a Spring HATEOAS REST API, distinguish the roles of `Accept` and `Content-Type`, declare supported representations with `produces` and `consumes`, handle HAL, HAL-FORMS, and Problem Details with their proper media types, understand 406/415 responses, configure cache variation, and write MockMvc tests to protect the media type contract.

## 1. What is content negotiation?

Content negotiation is the process by which a client and server agree on the representation exchanged for an HTTP request. The same resource can be represented in multiple formats. For example, an order endpoint can provide HAL JSON for clients needing hypermedia and HAL-FORMS for clients needing form template discovery.

The client indicates the response formats it can process using the `Accept` request header:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

The server selects a representation supported by the endpoint and message converters, then announces the actual format in the `Content-Type` response header:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json

{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    }
  }
}
```

Content negotiation lets the client know how to interpret the body before processing fields and links. It is part of the API contract, not an optional presentation detail.

In Spring HATEOAS, ignoring negotiation can lead to problems such as:

- The client requests HAL but receives a plain JSON DTO without `_links`.
- The client requests HAL-FORMS but the server returns HAL JSON.
- The client sends a request body in a media type not accepted by the endpoint.
- Caches serve the wrong representation across requests with different `Accept` headers.
- API documentation advertises one media type while runtime returns a different format.

## 2. Distinguishing Accept and Content-Type

These two headers describe two different directions of an HTTP exchange:

| Header | Where does it appear? | Meaning |
|---|---|---|
| `Accept` | Request | Client declares which response media types it can handle |
| `Content-Type` | Request or response | Media type of the body being sent |

Example of a client sending JSON to create an order and wanting HAL in response:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/hal+json

{
  "customerId": "customer-7",
  "note": "Deliver after 17:00"
}
```

The server receives an `application/json` body, processes the data, and returns an `application/hal+json` response. There is no requirement that the two headers have the same value.

A common anti-pattern is inspecting only the request `Content-Type` and using it to determine the response format. Doing so ignores `Accept`, preventing the client from requesting the representation it supports.

Another mistake is using `Accept` to describe the uploaded body format. If the client sends JSON, the header describing that body must be `Content-Type: application/json`.

## 3. Media types are part of the hypermedia contract

JSON describes only data syntax. A media type specifies how to interpret the representation and which conventions apply.

Common media types in Spring HATEOAS include:

| Media type | Purpose | Characteristics |
|---|---|---|
| `application/hal+json` | HAL JSON | Links in `_links`, embedded resources in `_embedded` |
| `application/prs.hal-forms+json` | HAL-FORMS | HAL links and form templates in `_templates` |
| `application/json` | Plain JSON | Data properties per application schema |
| `application/problem+json` | Problem Details | Error description per RFC 9457 |
| `application/vnd.acme.order-v2+json` | Vendor-specific representation | Custom contract defined by the API |

Consider two bodies that are both JSON yet follow different contracts:

**Plain JSON**

```json
{
  "id": "order-42",
  "status": "PENDING"
}
```

**HAL JSON**

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/42"
    },
    "cancel": {
      "href": "/orders/42/cancel"
    }
  }
}
```

If an endpoint is documented as HAL, clients have the right to expect HAL structure when the server returns `application/hal+json`. Returning plain JSON labeled as HAL violates the contract; returning HAL labeled as `application/json` prevents clients and intermediaries from relying on accurate metadata.

Do not check only that the body parses as JSON. Verify both `Content-Type` and hypermedia structure together.

## 4. Anti-pattern: always returning one media type regardless of Accept

A controller might hard-force the response to `application/hal+json`:

```java
@GetMapping("/orders/{id}")
public ResponseEntity<OrderModel> getOrder(@PathVariable UUID id) {
    OrderModel model = assembler.toModel(orderService.getRequired(id));

    return ResponseEntity.ok()
            .contentType(MediaTypes.HAL_JSON)
            .body(model);
}
```

This ignores `Accept`. If a client accepts only `application/problem+json`, XML, or another representation not provided by the endpoint, the server still forces HAL. The client may fail to parse the body even though the request clearly declared what it supports.

When an endpoint supports only one media type, declare it with `produces` and let Spring MVC route based on `Accept`. When an endpoint supports multiple media types, declare only formats that registered converters can actually serialize.

Do not manually force `Content-Type` to mask the fact that no converter supports that media type.

## 5. Declaring response media types with produces

`produces` specifies the response media types supported by a handler. Spring MVC uses this condition when matching a handler against `Accept`.

Example of an endpoint returning only HAL JSON:

```java
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderService orderService;
    private final OrderModelAssembler assembler;

    public OrderController(
            OrderService orderService,
            OrderModelAssembler assembler) {
        this.orderService = orderService;
        this.assembler = assembler;
    }

    @GetMapping(
            value = "/orders/{id}",
            produces = MediaTypes.HAL_JSON_VALUE
    )
    public OrderModel getOrder(@PathVariable UUID id) {
        return assembler.toModel(orderService.getRequired(id));
    }
}
```

A client requesting `application/hal+json` is handled by the matching handler. If a client requests `application/xml` while the endpoint supports only HAL, Spring MVC typically returns 406 Not Acceptable.

`produces` makes the contract explicit right on the mapping, making it easy to read and test. Still, the annotation does not register converters on its own. The application must also configure Spring HATEOAS and the corresponding message converters.

If an endpoint genuinely supports both HAL and HAL-FORMS, it can declare:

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

This works only when the application has registered hypermedia support and converters can serialize the model into each advertised format. Verify each supported `Accept` header with integration tests. Do not add media types to `produces` merely to make documentation look richer.

## 6. Declaring request media types with consumes

`consumes` specifies the request body media types accepted by a handler. Example of an endpoint accepting JSON and returning HAL:

```java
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

    return ResponseEntity
            .created(model.getRequiredLink(IanaLinkRelations.SELF).toUri())
            .body(model);
}
```

This example assumes `Order`, `OrderModel`, `OrderModelAssembler`, `OrderService`, and `CreateOrderRequest` are defined. `consumes` restricts the input body format; `produces` restricts the output body format.

If a client sends `Content-Type: text/plain`, the handler does not accept that body and Spring MVC typically returns 415 Unsupported Media Type.

Do not omit `consumes` when an endpoint has an explicit request body contract and needs to reject unexpected media types. Conversely, do not make it overly narrow if the API genuinely supports multiple input formats, such as plain JSON and a vendor JSON media type.

## 7. Reading quality factors in Accept

Clients can send multiple media types with quality factors `q` to indicate preference order:

```http
GET /orders/42 HTTP/1.1
Accept: application/prs.hal-forms+json;q=1.0, application/hal+json;q=0.8
```

The `q` value ranges from 0 to 1. Higher values indicate higher preference. `q=0` means the client does not accept that media type.

Example:

```http
Accept: application/hal+json;q=0.9, application/json;q=0.5
```

The client prefers HAL JSON over plain JSON. If the server supports both, negotiation can pick HAL according to that preference, provided mappings and converters support it.

Common wildcard forms:

| Value | Meaning |
|---|---|
| `*/*` | Accepts any media type |
| `application/*` | Accepts any subtype under application |
| `application/hal+json` | Explicitly specifies HAL JSON |
| `application/hal+json;q=0` | Rejects HAL JSON |

When `Accept` is omitted, HTTP treats the client as placing no specific format constraint; in many cases, the request effectively accepts any media type. The server chooses a default representation according to its mappings and configuration. If a client requires a specific format, it should send an explicit `Accept` header.

Do not parse the `Accept` string yourself using `contains("hal")` or manual string comparisons. The header can contain multiple media types, wildcards, parameters, and quality factors. Let Spring MVC and `ContentNegotiationManager` enforce HTTP rules.

## 8. Configuring genuinely supported hypermedia formats

Spring HATEOAS provides configuration for hypermedia formats. Example registering HAL and HAL-FORMS:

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

In a Spring Boot application, some HAL configuration may already be registered by auto-configuration. Inspect your actual configuration and Spring HATEOAS version before adding explicit configuration to avoid registering duplicate converters.

Key principles:

- `produces` advertises the media types supported by the handler.
- Hypermedia configuration registers the required formats and converters.
- Representation models must include the metadata expected by the chosen format.
- Response `Content-Type` must match the format actually serialized.

An endpoint that does not truly support HAL-FORMS should not advertise `application/prs.hal-forms+json`. If the model lacks affordances or templates, the response will fail to provide the capabilities HAL-FORMS clients expect.

## 9. Distinguishing 406 and 415

Two negotiation errors are commonly confused:

| Status | Cause | Header to inspect |
|---|---|---|
| 406 Not Acceptable | Server cannot produce a response representation matching `Accept` | `Accept` |
| 415 Unsupported Media Type | Server does not accept the media type of the request body | `Content-Type` |

Example 406:

```http
GET /orders/42 HTTP/1.1
Accept: application/xml
```

If the endpoint only serves HAL JSON, Spring MVC normally finds no matching handler/converter and returns 406.

Example 415:

```http
POST /orders HTTP/1.1
Content-Type: text/plain
Accept: application/hal+json

order-42
```

The endpoint accepts only `application/json`, so a `text/plain` request body is unacceptable.

Do not return 400 for every negotiation failure. 400 describes a malformed request in general; 406 and 415 specifically pinpoint representation selection or body media type issues.

Final error behavior also depends on exception handling, message converters, and security filters. If the API standardizes errors with Problem Details, test both the status code and the actual error body.

## 10. Problem Details also requires clear content negotiation

HATEOAS APIs commonly return HAL for success and Problem Details for errors. These are two distinct representation types:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order does not exist."
}
```

Do not label Problem Details as `application/hal+json` merely because the rest of the API uses Spring HATEOAS. `application/problem+json` is its own media type with its own schema.

Decide and document how the API returns errors when a request sends `Accept: application/hal+json` while errors are represented as `application/problem+json`. Depending on configuration, the application may intentionally emit Problem Details as its defined error format, or negotiation might prevent the error body from rendering as expected. Do not assume `@RestControllerAdvice` handles every case automatically, especially errors coming from the Spring Security filter chain.

Tests should verify:

- Correct HTTP status.
- Error response `Content-Type` matches the contract.
- Body includes required `type`, `title`, `status`, and `detail`.
- `status` in the body matches the HTTP status.
- Error handlers do not drop important HTTP headers such as `WWW-Authenticate` on 401.

## 11. Do not use query parameters to replace Accept

Some APIs use query parameters such as `?format=hal` or `?format=json` to select a response format. This may exist in legacy systems, but using it as the primary mechanism bypasses standard HTTP content negotiation.

Example that easily creates two conflicting sources of truth:

```http
GET /orders/42?format=hal
Accept: application/json
```

The client sends `Accept: application/json` while the query parameter asks for HAL. The server may be ambiguous about whether header or query parameter takes precedence. Caches must also include the query string and configure cache keys accurately.

If the API must support a query parameter for compatibility, clearly define precedence, defaults, error statuses, and cache implications. For new APIs, prefer `Accept` to negotiate response media types.

Similarly, avoid `.json` or `.hal` URI extensions as the sole format selector when header negotiation is available. URIs should identify resources; `Accept` selects the representation of that resource.

## 12. Do not confuse versioning with content negotiation

A media type may carry a vendor-specific version:

```http
Accept: application/vnd.acme.order-v2+json
```

This is a versioning strategy via media type. However, not every media type implies a version. `application/hal+json` identifies the HAL format; it does not mean the API is at version 1.

If the API versions via URI (`/v1/orders`) while using HAL format, a request looks like:

```http
GET /v1/orders/42 HTTP/1.1
Accept: application/hal+json
```

Version lives in the URI, while representation format lives in `Accept`. Documentation must explain both concepts clearly so clients do not infer versions from media types.

If responses vary by vendor media type sent in `Accept`, caches must separate variants via `Vary: Accept`.

## 13. Vary: Accept and caching

When the same URI can return either HAL or HAL-FORMS depending on `Accept`, the response must advertise `Vary: Accept` so caches know the response depends on that request header.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Vary: Accept
```

Without `Vary: Accept`, a shared cache could store a HAL response and serve it to another request asking for HAL-FORMS, or vice versa.

In Spring MVC, you can add the header via `ResponseEntity`:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

return ResponseEntity.ok()
        .varyBy(HttpHeaders.ACCEPT)
        .body(model);
```

Include only headers that genuinely influence representation selection. If the response also depends on `Accept-Language` or a version header, include those headers in `Vary` according to your design.

`Vary` does not replace cache security policies. User-specific representations still require `Cache-Control: private` or `no-store` per security requirements. Never rely on `Vary: Authorization` alone to protect private data.

## 14. Content negotiation in MockMvc tests

Tests should verify request headers, status codes, response `Content-Type`, and body structure. Example testing a HAL endpoint:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;

@Test
void returnsHalWhenClientAcceptsHal() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_JSON))
            .andExpect(jsonPath("$._links.self.href").exists());
}
```

Test client requesting XML:

```java
import org.springframework.http.MediaType;

@Test
void rejectsUnsupportedAcceptHeader() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaType.APPLICATION_XML))
            .andExpect(status().isNotAcceptable());
}
```

Test request body with the wrong media type:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void rejectsUnsupportedRequestContentType() throws Exception {
    mockMvc.perform(post("/orders")
                    .contentType(MediaType.TEXT_PLAIN)
                    .accept(MediaTypes.HAL_JSON)
                    .content("order-42"))
            .andExpect(status().isUnsupportedMediaType());
}
```

These examples assume the controller declares `produces`/`consumes`, converters are configured, and the test context provides the required service/assembler. If exception advice converts 406 or 415 into Problem Details, tests should also assert `Content-Type` and Problem Details members.

## 15. Testing multiple media types and quality factors

If an endpoint advertises HAL and HAL-FORMS, test each accepted representation:

```java
@Test
void returnsHalFormsWhenClientRequestsHalForms() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .accept(MediaTypes.HAL_FORMS_JSON))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_FORMS_JSON));
}
```

You can test quality-factor selection by sending multiple media types:

```java
import org.springframework.http.HttpHeaders;

@Test
void honorsClientMediaTypePreference() throws Exception {
    mockMvc.perform(get("/orders/{id}", orderId)
                    .header(
                            HttpHeaders.ACCEPT,
                            "application/prs.hal-forms+json;q=1.0, "
                                    + "application/hal+json;q=0.5"
                    ))
            .andExpect(status().isOk())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaTypes.HAL_FORMS_JSON));
}
```

Quality-factor tests are meaningful only when both formats are truly supported, converters and mappings are configured, and no other server-side preference overrides the outcome. Treat the actual response as evidence rather than inferring from annotations.

If an endpoint supports only HAL, an `Accept` header listing HAL-FORMS with `q=1.0` and HAL with `q=0.5` may select HAL because it is the supported option with an acceptable quality. If every supported media type is excluded with `q=0`, the request has no acceptable representation.

## 16. Testing response headers and structural consistency

A strong contract test checks more than HTTP 200. Verify:

- `Content-Type` matches the requested or negotiated media type.
- The body conforms to that media type's structure.
- HAL responses include `_links` per contract.
- HAL-FORMS responses include `_templates` when the API publishes corresponding affordances.
- `Vary: Accept` is present when the representation varies by `Accept`.
- 406/415 errors return statuses and error representations consistent with API policy.

Example:

```java
import org.springframework.http.HttpHeaders;

mockMvc.perform(get("/orders/{id}", orderId)
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(header().string(
            HttpHeaders.VARY,
            org.hamcrest.Matchers.containsString("Accept")
    ))
    .andExpect(content().contentTypeCompatibleWith(
            MediaTypes.HAL_JSON))
    .andExpect(jsonPath("$._links.self.href").exists());
```

If responses include permission-dependent links, also test with different principals and verify each link appears only in the proper context. Content negotiation and authorization are two independent parts of the contract.

## 17. Common mistakes when ignoring negotiation

**Always returning `application/hal+json`.** The server ignores `Accept`. Use `produces` and advertise only genuinely supported formats.

**Using `Accept` to describe the request body.** The server fails to validate the incoming media type properly. Use `Content-Type` and `consumes`.

**Labeling plain JSON as HAL.** Clients look for `_links` and find none. Verify both `Content-Type` and body structure.

**Advertising HAL-FORMS without a converter.** Runtime fails to serialize the promised format. Test converters in a real application context.

**Parsing `Accept` via substring matching.** Misses wildcards, quality factors, and parameters. Rely on Spring MVC content negotiation.

**Returning 400 for both 406 and 415.** Clients lose diagnostic information about the failure cause. Return status codes specific to the negotiation failure.

**Checking only that the response body parses as JSON.** Valid JSON can still carry the wrong media type or lack hypermedia semantics. Assert headers and structure.

**Omitting `Vary: Accept`.** Caches may serve HAL to HAL-FORMS requests or vice versa. Mark headers that alter response variants.

**Using query parameters for format selection without precedence rules.** Headers and query parameters can conflict. Prefer HTTP header negotiation or clearly document legacy behavior.

**Confusing format with version.** Clients send the wrong media type when API versioning lives in the URI. Document version and representation format separately.

**Assuming every error passes through `@RestControllerAdvice`.** Security filters or negotiation failures can occur outside controllers. Test the full filter chain and exception handling.

## 18. Design principles

- Use `Accept` to negotiate response representations.
- Use `Content-Type` to describe the request body being sent.
- Use `produces` and `consumes` to declare handler media types.
- Declare HAL, HAL-FORMS, or vendor media types only when converters actually support them.
- Honor wildcards and quality factors; never parse `Accept` manually with substrings.
- Distinguish 406 from 415.
- Return accurate `Content-Type` values for HAL, HAL-FORMS, and Problem Details.
- Define an error representation policy for negotiation failures.
- Include `Vary: Accept` when the same URI serves multiple representations by `Accept`.
- Do not confuse API version with media type.
- Test status codes, response headers, body structure, and cache variation with MockMvc/integration tests.
- Keep OpenAPI documentation synchronized with runtime behavior.

## Conclusion

Ignoring content negotiation prevents clients from trusting media types to interpret representations and can return the wrong format even when the request explicitly declared what it supports. In Spring HATEOAS, distinguish `Accept` from `Content-Type`, use `produces` and `consumes`, configure converters for HAL or HAL-FORMS, return 406/415 accurately, and emit `Vary: Accept` when applicable. MockMvc contract tests should verify both response headers and hypermedia structure so documentation and runtime behavior always agree.

## References

- [Spring Framework Reference – Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html)
- [Spring Framework Reference – Message Converters](https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html)
- [Spring HATEOAS Reference – Hypermedia formats](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#mediatypes)
- [Spring HATEOAS API – MediaTypes](https://docs.spring.io/spring-hateoas/docs/current/api/org/springframework/hateoas/MediaTypes.html)
- [RFC 9110 – HTTP Semantics, Content Negotiation](https://www.rfc-editor.org/rfc/rfc9110.html#section-12)
- [RFC 9110 – 406 Not Acceptable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.7)
- [RFC 9110 – 415 Unsupported Media Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.16)
- [RFC 9111 – HTTP Caching, Vary](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.1)
