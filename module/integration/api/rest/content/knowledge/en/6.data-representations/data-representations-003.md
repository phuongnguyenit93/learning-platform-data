# Content Negotiation with Accept and Content-Type

## 1. Objectives and context

In the **Data Representations** chapter of the `INTEGRATION_API_REST` module, this lesson explains how client and server agree on data formats over the wire. After this lesson, you will be able to read a request/response pair accurately, design a media type contract, distinguish `406` and `415` errors, and implement the corresponding rules in Java/Spring MVC.

Suppose a product management API exposes the resource `/products/42`. A storefront application needs JSON for processing, while an operations tool wants plain text for quick display. Both clients ask about the same product but need two representations. This choice does not change the resource identity, access permissions, or business meaning of the `GET` operation.

The lesson focuses on header-based format negotiation. Examples of caching, OpenAPI, and testing are used to turn format selection into an observable, verifiable contract.

## 2. Resource, representation, and media type

A **resource** is an object identified by the API, such as product `42`. A **representation** is data expressing the resource's state according to a specific format and contract.

Example JSON representation:

```json
{
  "id": "42",
  "name": "Keyboard",
  "price": 990000,
  "currency": "VND"
}
```

Example plain text representation:

```text
42 | Keyboard | 990000 VND
```

A **media type** describes the data type so the receiver can choose how to process it, typically structured as:

```text
type/subtype; parameter=value
```

| Media type | Typical usage |
| --- | --- |
| `application/json` | JSON document |
| `application/xml` | XML document |
| `text/plain; charset=UTF-8` | Plain text with declared character encoding |
| `text/csv` | Tabular data per CSV contract |
| `multipart/form-data; boundary=...` | Multi-part body, commonly used for forms or files |

A media type alone does not describe the full business schema. Two documents both labeled `application/json` can differ completely in field names, currency units, or data meaning. Therefore, format negotiation must be paired with an explicit data contract.

Adding `.json` to a URI also does not automatically turn a body into JSON. The actual format must match the API's metadata and contract.

## 3. Two headers answer two different questions

In a typical request:

- `Content-Type` answers: **What format is the body I am sending?**
- `Accept` answers: **Which response formats do I accept?**

In a response, `Content-Type` indicates the format the server actually sent. This distinction is based on the semantics of [Content-Type](https://www.rfc-editor.org/rfc/rfc9110.html#section-8.3) and [Accept](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1) in HTTP.

| Header and position | Example | Meaning in API exchange |
| --- | --- | --- |
| Request `Content-Type` | `application/json` | Server must read request body per JSON contract |
| Request `Accept` | `application/xml` | Client requests an XML response if supported by the server |
| Response `Content-Type` | `application/xml` | Response body is actually XML |

### 3.1. Input and output can differ

```http
POST /products HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"name":"Keyboard","price":990000,"currency":"VND"}
```

If the endpoint accepts JSON and can produce XML, a valid response under that contract is:

```http
HTTP/1.1 201 Created
Location: /products/42
Content-Type: application/xml
Vary: Accept

<product>
  <id>42</id>
  <name>Keyboard</name>
  <price>990000</price>
  <currency>VND</currency>
</product>
```

The example shows relevant headers; length and transfer headers are omitted.

There is no requirement that request and response share the same media type. Reading JSON and writing XML are two independent server capabilities. The Spring implementation below only provides JSON and plain text for `GET`; this XML example illustrates a different contract.

### 3.2. GET without a body can still use Accept

```http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

This request sends no body, so there is no need to set `Content-Type` just to request JSON. The response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":"42","name":"Keyboard","price":990000,"currency":"VND"}
```

If the request is changed to `Content-Type: application/json` while omitting `Accept`, the client has not expressed a requirement for the response format. Some APIs still return JSON due to a default policy, but that is not an effect of the request `Content-Type`.

## 4. Reading Accept: lists, wildcards, and q-weights

### 4.1. List of accepted formats

```http
Accept: application/json, application/xml
```

The client accepts both. When choosing among equally ranked options, the API should have a published server-side preference, such as defaulting to JSON. A client wanting a specific format should explicitly request that format.

### 4.2. Wildcards broaden the acceptance scope

| Value | Scope |
| --- | --- |
| `application/json` | Specific JSON media type |
| `application/*` | Subtypes under the `application` type |
| `*/*` | Any media type |

If `Accept` is omitted, the server receives no media type restriction from this header. The API may choose a documented default format. Distinguish **not sending the header** from creating an empty header yourself; when expressing acceptance of any format, use `*/*` or omit the header per the contract.

`Accept: application/*` does not mean the server must support every format in the `application` group. The server only selects from representations the endpoint actually provides.

### 4.3. q is a relative preference weight

```http
Accept: application/json;q=1, application/xml;q=0.7, text/plain;q=0.2
```

Rules to remember:

- `q` ranges from `0` to `1`, with up to three decimal places.
- Omitting `q` defaults to `1`.
- `q=0` indicates that the media range is not acceptable.
- `q` does not describe data quality, compression level, or business accuracy.

Weighting and media range specificity rules are described in [RFC 9110, Accept](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1).

In the example above, if the API only provides XML and plain text, XML is the client's higher-priority option. Giving JSON the highest weight does not enable a server that does not support JSON to produce JSON.

### 4.4. Match the most specific range before comparing weights

A common mistake is finding all matching ranges and taking the highest `q` for each representation. Consider:

```http
Accept: application/json;q=0.4, application/*;q=0.9
```

If the server provides both JSON and XML:

| Candidate representation | Most specific matching range | Effective weight |
| --- | --- | --- |
| `application/json` | `application/json;q=0.4` | `0.4` |
| `application/xml` | `application/*;q=0.9` | `0.9` |

Under the example's policy of selecting candidates by client preference, XML is preferred. JSON does not inherit `0.9` from the wildcard because a more specific range matched.

Another example:

```http
Accept: application/json;q=0, */*;q=1
```

JSON is still excluded by the specific declaration `q=0`. If the server only has JSON, this lesson's `Accept`-respecting contract returns `406`, rather than using the wildcard to bring JSON back into consideration.

When media type parameters exist, a range matching parameters can be more specific than one matching only type/subtype. Do not hand-roll a parser with simple string `split` calls and assume every edge case is handled. When a framework performs selection, verify the boundary cases required by the API contract.

## 5. Negotiation policy must be published

To make the examples deterministic, consider the contract for `GET /products/{id}` as follows:

| Situation | Example API decision |
| --- | --- |
| Client requests JSON | Return JSON |
| Client requests plain text | Return plain text |
| `Accept` omitted, or `*/*` sent | Default to JSON |
| Multiple formats have equal preference | Prefer JSON |
| No acceptable representation exists | Return `406 Not Acceptable` |

This is a design policy of the example API. HTTP allows servers to ignore negotiation preferences in certain situations; do not turn this lesson's choice of returning `406` into a claim that every server is required to do so. [RFC 9110, Absence](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.4.1) describes that flexibility.

For APIs integrated by multiple applications, a clear policy helps clients detect contract incompatibility early. Always returning JSON even when a client only accepts XML can delay errors until the response decoding step.

A practical design flow is:

1. Identify the representations the endpoint actually provides.
2. Read `Accept`, or apply the rule for an absent header.
3. Determine acceptability and weight for each representation.
4. Select a representation according to published rules.
5. If no choice exists, return an error or use a contract-permitted fallback.
6. Set `Content-Type` to match the final body.

This flow describes representation decisions; it does not prescribe middleware, authentication, or authorization execution order across all frameworks.

## 6. Content-Type and reading request bodies

Consider a product creation endpoint that accepts only JSON:

```http
POST /products HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"name":"Keyboard","price":990000,"currency":"VND"}
```

The server must handle distinct layers:

1. Check whether the input content type is supported by the endpoint.
2. Decode the body according to the declared type.
3. Map data into the request structure.
4. Validate data constraints and business rules.

### 6.1. A right label does not guarantee valid content

```http
Content-Type: application/json

<product><name>Keyboard</name></product>
```

The endpoint supports JSON, but the body above is not valid JSON. When the failure is in syntax decoding, APIs typically return `400 Bad Request`; this is not the typical case for returning `415` just because the content was mislabeled.

Conversely:

```http
Content-Type: application/xml

<product><name>Keyboard</name></product>
```

If the endpoint only accepts JSON, valid XML still falls outside supported input types and can result in `415 Unsupported Media Type`.

### 6.2. Missing Content-Type does not mean default JSON

If a request has a body but lacks `Content-Type`, behavior depends on the contract and reader configuration. For endpoints requiring an explicit content type, the example API rejects it with `415`.

Do not rely on "the body looks like JSON" to infer that every server must accept it. Clients should declare the proper media type when sending content.

### 6.3. Media type parameters must have concrete semantics

For `multipart/form-data`, `boundary` separates the parts of the body. When using a tool to construct multipart payloads, let the tool generate both the boundary and the corresponding body. Manually setting a header without a boundary can prevent the server from reading the content even though it is nominally multipart.

For plain text, `charset` can indicate the character encoding. Do not blindly add the same parameter to every media type without checking that type's contract. Most importantly, actual bytes, metadata, and decoder must agree.

## 7. Distinguishing 406, 415, and neighboring errors

| Status code | Diagnostic question | Example in the product API |
| --- | --- | --- |
| `406 Not Acceptable` | Can the server produce a response representation accepted by the client? | Client accepts only XML; endpoint outputs only JSON and plain text |
| `415 Unsupported Media Type` | Is the request's content type or encoding supported? | Sending XML to an endpoint accepting only JSON |
| `400 Bad Request` | Does the request have syntax errors or fail decoding per contract? | Body declares JSON but is missing a closing brace |
| `422 Unprocessable Content` | Was the content understood, yet instructions inside cannot be processed per API rules? | Negative price in an API specifying `422` for such data errors |

Choosing `400` or `422` for data validation errors must align with the API contract; not every validation error automatically carries `422`.

### 7.1. Example of 406

```http
GET /products/42 HTTP/1.1
Host: api.example.test
Accept: application/pdf
```

If the endpoint only provides JSON and plain text, a minimal response can be:

```http
HTTP/1.1 406 Not Acceptable
Vary: Accept
Content-Length: 0
```

A bodyless response is a useful option when no mutually agreed error format exists. The API can also provide diagnostic details according to its documented error policy.

### 7.2. Example of 415

```http
POST /products HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<product><name>Keyboard</name></product>
```

For an endpoint accepting only JSON, a response following a JSON error contract might be:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/json

{
  "code": "UNSUPPORTED_REQUEST_MEDIA_TYPE",
  "message": "Endpoint only accepts application/json",
  "supportedMediaTypes": ["application/json"]
}
```

`Accept: application/json` only helps select the response format in this example; it does not make the input XML valid.

If a request simultaneously has an unsupported input type and an unsupported output requirement, do not assume a universal error precedence across all frameworks. When testing, first separate the two faults into two requests to verify each behavior individually.

### 7.3. Error responses also need a contract

If choosing `application/problem+json` for errors, publish that media type and instruct clients to accept it. Do not assume `Accept: application/json` covers every type with a `+json` suffix.

Types like `application/vnd.example.product+json` and `application/problem+json` indicate JSON structure but remain distinct media types. Framework support for extension patterns like `application/*+json` is an implementation capability to verify; do not treat it as a standard wildcard media range handled identically by all HTTP servers.

A negotiation error should not cause a loop: a `406` handler attempting to write the very format that was rejected, triggering another negotiation failure.

## 8. Caches must distinguish representations

Suppose two requests both access `/products/42`:

```http
Accept: application/json
```

and:

```http
Accept: text/plain
```

If a cache reuses responses based solely on URI while ignoring the representation selector, a client can receive data in a different format than requested. When selection depends on `Accept`, responses must indicate this factor via `Vary: Accept` per [HTTP Vary semantics](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.5).

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60
ETag: "product-42-json-r7"

{"id":"42","name":"Keyboard","price":990000,"currency":"VND"}
```

The `public` header in this example is only for a public product catalog. Caching policies for per-user data must be designed around access permissions and data privacy.

Implementation details to keep consistent:

- Include `Vary: Accept` for variants selected using this header.
- When `Vary` already exists for another header, merge values rather than overwriting the existing one.
- If adding language or compression negotiation, account for those selection dimensions in cache configuration.
- Design validators per representation. In the example, JSON and plain text use different ETags when their content bytes differ.

`Vary` does not automatically make a response cacheable, grant a lifetime, or replace `Cache-Control`. It informs caches which requests may reuse a stored response.

## 9. Mapping to Spring MVC

In Spring MVC:

- `consumes` restricts mapping by request `Content-Type`.
- `produces` restricts mapping by request `Accept` and declared output types.

This is the role described in [Spring's Mapping Requests documentation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html#mapping-consumes).

HTTP message converters read and write the body. Declaring an output type does not automatically provide a serializer for that type. For instance, adding `application/xml` to an annotation without an appropriate XML converter does not constitute a complete XML implementation.

### 9.1. Same URI, two representations

The following example is an illustrative controller for a Spring MVC application that already has JSON and plain-text converters. Data is hardcoded to focus on negotiation; this class is not a complete Spring application.

```java
package example.api;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/products")
public class ProductController {

    @GetMapping(path = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<ProductView> getJson(@PathVariable("id") String id) {
        ProductView product = findProduct(id);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_JSON)
                .varyBy("Accept")
                .body(product);
    }

    @GetMapping(path = "/{id}", produces = MediaType.TEXT_PLAIN_VALUE)
    public ResponseEntity<String> getText(@PathVariable("id") String id) {
        ProductView product = findProduct(id);
        String body = product.id() + " | " + product.name() + " | "
                + product.price().toPlainString() + " " + product.currency();

        return ResponseEntity.ok()
                .contentType(new MediaType("text", "plain", StandardCharsets.UTF_8))
                .varyBy("Accept")
                .body(body);
    }

    private ProductView findProduct(String id) {
        if (!"42".equals(id)) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }
        return new ProductView(
                "42", "Keyboard", new BigDecimal("990000"), "VND");
    }

    public record ProductView(
            String id, String name, BigDecimal price, String currency) {
    }
}
```

Both methods read the same resource through the same retrieval logic. They differ in declared format and body construction. `produces` lets the framework participate in handler selection; `contentType(...)` writes metadata matching the body that handler produces.

Do not use request `Content-Type` to select between these two `GET` methods. A bodyless `GET` request does not need `consumes` just to request JSON.

The controller above handles explicit `Accept` requests. Defaulting to JSON when `Accept` is absent, tie-breaking, `q=0` handling, `Vary` headers on error responses, and error bodies must be configured and verified in a real application. Do not rely on Java method declaration order to guarantee default behavior.

### 9.2. Endpoint accepting JSON and returning JSON

For a product creation method in an existing controller, the mapping declaration can be written as:

```java
@PostMapping(
        path = "/products",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
)
```

This is an annotation snippet to place on the handler method, not a full program. The method uses `@RequestBody` to receive a DTO; the service creating the data and returning `201 Created` with `Location` belong to the endpoint's logic.

Both constraints must be satisfied independently:

| Request Content-Type | Request Accept | Expectation under JSON-only contract |
| --- | --- | --- |
| `application/json` | `application/json` | Can proceed to body and business processing |
| `application/xml` | `application/json` | Reject input with `415` |
| `application/json` | `application/xml` | Reject output requirement with `406` |

Media type mapping does not replace data parsing, DTO validation, authentication, or authorization.

### 9.3. Error-prone implementation patterns

- **Using `contains("json")` to parse Accept:** ignores weights, wildcards, and media types with different contracts.
- **Returning a JSON string labeled `text/plain`:** clients process according to the published label and may not invoke a JSON reader.
- **Turning every error into `500`:** loses the ability to distinguish negotiation errors from server errors.
- **Requiring headers to equal the exact string `application/json`:** can reject valid parameter variants that a media type parser handles properly.
- **Declaring XML just to make documentation look complete:** contracts unsupported by serializers and tests will fail when clients use them.

## 10. Practice with curl

The commands below run individually in a terminal. They assume the application is on `localhost:8080` and product `42` exists. The `GET` commands can be used with the illustrative controller after placing it in a suitable Spring MVC application.

Request JSON:

```text
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json"
```

Request plain text:

```text
curl.exe -i "http://localhost:8080/products/42" -H "Accept: text/plain"
```

Request a format not provided by the endpoint:

```text
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/pdf"
```

Try preferring plain text over JSON:

```text
curl.exe -i "http://localhost:8080/products/42" -H "Accept: text/plain;q=1, application/json;q=0.5"
```

Try excluding JSON via a specific range:

```text
curl.exe -i "http://localhost:8080/products/42" -H "Accept: application/json;q=0, */*;q=1"
```

When verifying default policy, note that curl normally sends `Accept: */*`. To omit this header completely in a test request:

```text
curl.exe -i "http://localhost:8080/products/42" -H "Accept:"
```

In curl syntax, this option strips the `Accept` header from the request; the goal here is to test the case where no header is sent.

To test `415` on a JSON-only `POST /products` endpoint once implemented in the application:

```text
curl.exe -i "http://localhost:8080/products" -H "Content-Type: application/xml" -H "Accept: application/json" --data-raw "<product/>"
```

Inspect status, `Content-Type`, `Vary`, and body together. Seeing `200` alone does not prove the returned format matches the contract. These commands are practice exercises for learners, not an assertion that the examples were run against the current repository.

## 11. Describing the contract in OpenAPI

In OpenAPI, declare request body media types in `requestBody.content`; declare response media types in `responses[status].content`. Do not model `Accept` and `Content-Type` as two ordinary header parameters to replace these structures. Body description is specified in [OpenAPI Specification, Media Type Object](https://spec.openapis.org/oas/v3.1.0#media-type-object).

The snippet below is part of an OpenAPI document, to be combined with an appropriate info section and version:

```yaml
paths:
  /products/{id}:
    get:
      parameters:
        - in: path
          name: id
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Product representation per Accept
          headers:
            Vary:
              description: Response selected based on Accept
              schema:
                type: string
              example: Accept
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
            text/plain:
              schema:
                type: string
              example: '42 | Keyboard | 990000 VND'
        '406':
          description: No representation matches Accept
  /products:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateProduct'
      responses:
        '201':
          description: Product created
          headers:
            Location:
              description: URI of the newly created product
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Product'
        '406':
          description: Endpoint does not provide the requested output media type
        '415':
          description: Endpoint does not support the input media type
components:
  schemas:
    CreateProduct:
      type: object
      required: [name, price, currency]
      properties:
        name:
          type: string
        price:
          type: number
          minimum: 0
        currency:
          type: string
          enum: [VND]
    Product:
      allOf:
        - $ref: '#/components/schemas/CreateProduct'
        - type: object
          required: [id]
          properties:
            id:
              type: string
```

In API documentation, supplement in prose the default policy, precedence rules, and error formats if any. Listing multiple media types in OpenAPI neither configures the server nor guarantees that variants contain equivalent data.

If plain text is strictly for human reading, state how stable the format is. If clients will parse plain text, field order, delimiters, and escaping must become part of the contract.

## 12. Contract test matrix

The following matrix lists scenarios to verify when fully implementing the example API's policy. It is not a report of tests already executed.

| Case | Request or condition | Expectation |
| --- | --- | --- |
| 1 | `GET`, `Accept: application/json` | `200`, JSON body, `Content-Type: application/json` |
| 2 | `GET`, `Accept: text/plain` | `200`, plain-text body, `Content-Type` compatible with `text/plain` |
| 3 | `GET`, `Accept: application/pdf` | `406` |
| 4 | `GET`, no `Accept` | Default JSON per configured contract |
| 5 | `GET`, `Accept: */*` | Default JSON per configured contract |
| 6 | `GET`, plain text has higher `q` than JSON | Return plain text |
| 7 | `GET`, JSON has `q=0`, wildcard has `q=1` | Do not return JSON; select plain text if available |
| 8 | `POST`, XML input, accepts JSON | `415` on JSON-only endpoint |
| 9 | `POST`, syntactically invalid JSON input | `400` when reader processes the body |
| 10 | JSON and plain text for the same product | Same business data and same authorization rules |
| 11 | Cache receives two different `Accept` values sequentially | Does not reuse the wrong representation |

Beyond status codes, verify:

- `Content-Type` header matches the decoded body.
- `Vary` includes the `Accept` dimension when representation selection depends on that header.
- Data fields and units in JSON match the contract.
- Plain-text body displays only authorized data.
- Error responses do not leak internal details or turn client errors into unexpected server errors.

With `text/plain; charset=UTF-8`, an exact string comparison against `text/plain` can fail tests even though the media type is compatible. Choose media type compatibility checks when verifying type/subtype; check parameters separately when charset is also a contract requirement.

When using Spring MVC Test or equivalent tools, include `Accept` and `Content-Type` independently in test requests. A test that merely invokes the endpoint and checks a DTO skips the negotiation occurring at the HTTP layer.

## 13. Boundaries to distinguish

| Mechanism | What it decides |
| --- | --- |
| `Accept` / `Content-Type` | Representation type and how content is interpreted |
| `Accept-Encoding` / `Content-Encoding` | Content coding such as gzip compression |
| `Accept-Language` / `Content-Language` | Natural language of the content |
| Authentication and authorization | Who the caller is and which data they may read or modify |
| Schema and validation | Structure, field types, constraints, and data validity |

JSON can be gzip-compressed; in that case `Content-Type` still describes JSON, while encoding headers describe the compression layer. Changing `Accept` also does not grant permission to read extra fields and does not turn a write operation into a safe one for automatic retries.

If a custom media type is used to distinguish contract versions, such as `application/vnd.example.product.v2+json`, explicitly document version meaning, transition support, and client readability. The `+json` suffix only helps recognize JSON syntax; it does not guarantee that all schemas or versions are compatible with one another.

## 14. Self-check for understanding

Explain with a concrete request/response for each scenario:

1. A client sends JSON but wants XML back. Which header describes each direction?
2. An endpoint accepts JSON and returns `415` when a client sends valid XML. Why does putting JSON in `Accept` not resolve the error?
3. With `Accept: application/json;q=0, */*;q=1`, why must JSON not be selected under a contract that honors `Accept`?
4. Two requests to the same URI receive JSON and plain text. Which header helps caches distinguish the responses?
5. Why is adding `produces = "application/xml"` not enough to guarantee an endpoint supports XML?
6. When a request omits `Accept`, which decision must be published and verified so clients receive predictable results?

When designing an endpoint, start with four concrete decisions: which media types are accepted, which media types are returned, how selection works when the client specifies no preference, and how to respond when no compatible choice exists. Then keep those decisions consistent across code, OpenAPI, and HTTP tests.
