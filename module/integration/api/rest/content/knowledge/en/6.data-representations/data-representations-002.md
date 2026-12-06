# Media Types, Structured Syntax Suffixes, and Custom Media Types

In the **Data Representations** chapter of the **INTEGRATION_API_REST** module, a key challenge is ensuring sender and receiver interpret the same document identically. The URI identifies the resource, the HTTP method describes the operation, and the media type determines how the transferred content is interpreted. Choosing the right media type clarifies the REST API contract, from success responses to error documents and data update requests.

This lesson focuses on media type structure, the meaning of suffixes such as `+json`, and how to design custom media types. Examples use HTTP, OpenAPI, and Java/Spring; the design principles apply equally to equivalent technologies.

After this lesson, learners will be able to:

- Parse type, subtype, parameters, and structured syntax suffixes.
- Distinguish syntactic parsing capability from business-semantic understanding.
- Choose between standard and custom media types.
- Declare contracts and configure Spring to avoid confusing `Content-Type`, `Accept`, `consumes`, and `produces`.

## 1. A resource can have multiple representations

Suppose `/orders/42` identifies an order. One representation of the order might be:

```json
{
  "id": "42",
  "status": "PAID",
  "total": {
    "amount": "125000",
    "currency": "VND"
  }
}
```

The JSON bytes alone do not explain the full meaning of the data. The receiver still needs to know what unit `amount` uses, what values `status` can take, and whether this document is a full order representation or only a partial change.

The same resource can be represented as JSON for an application, HTML for a user, or PDF for printing. Changing the representation does not necessarily change the resource or its URI.

Three layers must be distinguished:

| Layer | Example | Question answered |
| --- | --- | --- |
| Resource | `/orders/42` | Which object are we referring to? |
| Data syntax | JSON | What structure are the bytes parsed into? |
| Representation semantics | Order document version 1 | What do the fields mean and what processing rules apply? |

The media type helps the receiver choose how to process the payload. Accompanying schemas and specifications describe details that the media type name alone cannot convey.

## 2. Reading the structure of a media type

The general form is:

```text
type/subtype; parameter=value
```

Running example throughout this lesson:

```http
Content-Type: application/vnd.acme.order.v1+json
```

The name `application/vnd.acme.order.v1+json` is invented for this lesson; this example does not claim that the name is registered with IANA.

| Component | Value in example | Meaning |
| --- | --- | --- |
| Top-level type | `application` | Category of content processed by software |
| Full subtype | `vnd.acme.order.v1+json` | Specific identifier of the media type |
| Registration tree | `vnd.` | Naming convention belonging to the vendor tree |
| Designer-chosen name | `acme.order.v1` | Format identifier per the example's convention |
| Structured syntax suffix | `+json` | Underlying syntax is JSON |

Both `vnd.` and `+json` are part of the subtype. They are not independent headers. Specifically, `v1` is a contract convention, not a versioning mechanism natively understood by HTTP.

Type names, subtype names, and parameter names are case-insensitive; parameter values follow their own definitions. Lowercase should be used for consistency in documentation and logs. Naming rules, registration trees, and parameters are described in [RFC 6838](https://www.rfc-editor.org/rfc/rfc6838.html#section-4.2).

### 2.1. Parameters provide supplemental information for a media type

Example:

```http
Content-Type: text/plain; charset=utf-8
```

Here `charset` is a parameter, while `text/plain` is the type/subtype. Parameters must have specified semantics; do not invent an arbitrary parameter and expect every client or framework to understand it.

For `application/json`, the media type registration does not define a `charset` parameter. JSON exchanged between systems outside a closed ecosystem must use UTF-8. When designing typical JSON APIs, you can send `Content-Type: application/json` and encode the content as UTF-8; attaching `charset` does not replace the obligation to encode properly. See [RFC 8259, Sections 8.1 and 11](https://www.rfc-editor.org/rfc/rfc8259.html#section-8.1).

### 2.2. Media type differs from filename and compression

These three concepts serve different purposes:

```http
Content-Type: application/vnd.acme.order.v1+json
Content-Encoding: gzip
```

The content above is an order representation with JSON syntax compressed using gzip. Only after decompressing does the receiver parse the document according to the declared media type.

A `.json` extension in a filename or path is a separate convention. Do not look only at the path and ignore the `Content-Type` of the actual message. In this design, the resource still has the URI `/orders/42`, while headers describe the representation.

## 3. What does a structured syntax suffix tell you?

A structured syntax suffix is a suffix with a defined meaning, such as `+json` or `+xml`. It allows generic processors to recognize the underlying syntax without knowing all the semantics of the specific media type. This is the purpose stated in [RFC 6839](https://www.rfc-editor.org/rfc/rfc6839.html#section-2).

For example, a data inspector tool can read `application/vnd.acme.order.v1+json` into a JSON tree and display its fields. However, from `+json` alone, that tool does not know:

- Whether `status: "PAID"` allows cancelling the order.
- Whether `total.amount` is a decimal string in the currency unit or a count of minor units.
- Which fields are required and which appear only for certain permission roles.
- How to apply the document when it is sent in an update request.

A JSON parser succeeding only proves the syntax is readable. To process correctly, the application must still recognize the specific contract and validate the schema and business rules.

### 3.1. Same suffix, different processing semantics

| Media type | Underlying syntax | Processing purpose |
| --- | --- | --- |
| `application/json` | JSON | Generic JSON; endpoint contract supplies specific semantics |
| `application/problem+json` | JSON | Describe errors per Problem Details |
| `application/json-patch+json` | JSON | List of operations to modify a document |
| `application/merge-patch+json` | JSON | Change document according to JSON Merge Patch rules |
| `application/vnd.acme.order.v1+json` | JSON | Hypothetical order representation in this lesson |

`application/json` is a complete media type name; it does not have a `+json` suffix. A JSON document also does not necessarily have an object as its root value.

For instance, JSON Patch uses an array of operations:

```http
PATCH /orders/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json-patch+json
Accept: application/vnd.acme.order.v1+json

[
  { "op": "replace", "path": "/deliveryNote", "value": "Deliver in the afternoon" }
]
```

This example assumes the endpoint supports JSON Patch and the order has an editable `deliveryNote` field. The server must execute the semantics of the `replace` operation; merely deserializing the array and saving the raw array as the order would be wrong. This format is described in [RFC 6902](https://www.rfc-editor.org/rfc/rfc6902.html#section-3).

With JSON Merge Patch:

```http
PATCH /orders/42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json

{
  "deliveryNote": null
}
```

Under this format, a `null` value in a patch object indicates removing the corresponding member. Therefore, consider carefully if the data model needs to store `null` as a value with its own meaning. See [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396.html#section-2).

The two PATCH examples are standalone illustrations of media type semantics; they do not mean the GET controller shown later implements PATCH.

### 3.2. Do not invent or stack suffixes arbitrarily

Suffixes have their own registry at [IANA Structured Syntax Suffixes](https://www.iana.org/assignments/media-type-structured-suffix/media-type-structured-suffix.xhtml). When an underlying syntax is needed, check the registered definitions.

Do not assume that a name like `application/vnd.acme.order+json+gzip` means "gzipped JSON." In HTTP, compression is normally expressed via `Content-Encoding`. A suffix must accurately reflect the syntax that generic processors can read according to its definition.

## 4. Placing media types in the right HTTP direction

For requests with content and responses with content, separate two questions:

| Header | Where it appears | Meaning in this client–server exchange |
| --- | --- | --- |
| `Content-Type` | Request | What media type is the content the client is sending? |
| `Accept` | Request | Which media types does the client accept for the response? |
| `Content-Type` | Response | What media type is the content the server actually sent? |

`Accept` does not describe the request body. The request `Content-Type` also does not require the response to have the same media type.

For example, an order creation contract can accept plain JSON and return a custom representation:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/vnd.acme.order.v1+json, application/problem+json

{
  "productId": "SKU-100",
  "quantity": 2
}
```

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/vnd.acme.order.v1+json

{
  "id": "42",
  "status": "CREATED",
  "total": {
    "amount": "125000",
    "currency": "VND"
  }
}
```

The order creation input schema and the order representation output schema are two different contracts even though both use JSON. The contract must also state clearly that clients cannot dictate server-computed values such as the total amount.

A GET with no body usually only needs `Accept` for representation selection. Adding `Content-Type` to a GET does not cause the response to switch to that format.

### 4.1. Suffixes do not create automatic HTTP wildcards

Suppose the server only provides `application/vnd.acme.order.v1+json`. You cannot conclude that the following request already accepts that media type:

```http
Accept: application/json
```

Under HTTP media range rules, `application/json` specifies a single subtype. The relationship "both use JSON syntax" does not turn two media types into the same negotiation match.

Standard HTTP wildcards are `application/*` and `*/*`. Do not rely on `Accept: application/*+json` as a universally compatible suffix wildcard. Some libraries support that pattern in their own matching logic; that does not guarantee all HTTP clients, proxies, and servers handle it identically. See [RFC 9110, Section 12.5.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-12.5.1).

Clients should list the specific names they can actually process:

```http
Accept: application/vnd.acme.order.v1+json, application/json;q=0.5, application/problem+json
```

In this example, `q=0.5` indicates lower preference for plain JSON; entries without `q` default to weight 1. Weight does not mean the client understands every schema with the same syntax.

### 4.2. Distinguish format-selection errors from content errors

In an API that adopts a policy of honoring `Accept` and rejecting unsupported formats, you can design:

| Situation | Expected outcome per contract |
| --- | --- |
| POST sends `text/plain`, endpoint only accepts `application/json` | `415 Unsupported Media Type` |
| GET accepts only XML, endpoint only outputs JSON | `406 Not Acceptable` |
| Input media type is supported, but JSON is missing a brace | `400 Bad Request` |
| Valid JSON, but violates data rules | Validation error code defined by the API, e.g. `400` or `422` |

Do not turn every JSON error into `415`. At the same time, HTTP allows servers to ignore `Accept` preferences in some situations; therefore, the policy of returning `406` should be explicitly defined in the API rather than described as mandatory for every server.

## 5. When should you use a custom media type?

A REST API can use `application/json` with clear schemas and endpoint documentation. There is no requirement to create a separate media type for every table, DTO, or resource.

Custom media types are worth considering when a format needs independent identification: multiple applications exchange the same contract, easily confused semantics must be distinguished, or multiple incompatible representations must coexist on the same resource.

| Need | Recommended direction |
| --- | --- |
| Simple CRUD within one system, managed schemas | `application/json` is usually sufficient |
| Error responses per Problem Details | Use `application/problem+json` |
| List of JSON Patch operations | Use `application/json-patch+json` |
| Dedicated order format consumed independently by multiple parties | Consider a custom media type and accompanying specification |
| Renaming an unpublished internal field | Handle in the internal model; no new media type needed |

Start by checking whether an existing format solves the need cleanly. Creating a new name incurs costs in documentation, compatibility testing, gateway configuration, SDK generation tools, and operations.

### 5.1. Understand registration trees before naming

Prefixes such as `vnd.` and `prs.` denote registration trees. `vnd.` does not mean confidential data, mandatory proprietary status, or certification by a security authority.

Writing a name starting with `vnd.` does not mean it has been registered. For broad use, the format owner must review the appropriate registration process and avoid name collisions. Avoid choosing new names with `x-` as a default convention for public APIs; `x-` is not identical to the `x.` tree either. Registration trees and restrictions are described in [RFC 6838, Section 3](https://www.rfc-editor.org/rfc/rfc6838.html#section-3).

In this lesson, `acme` is purely a hypothetical organization. In real usage, choose a name with clear ownership, easy cross-referencing to specifications, and never impersonate an existing media type.

## 6. Custom names must come with a concrete contract

For `application/vnd.acme.order.v1+json`, a minimal specification for the example might stipulate:

| Contract item | Example specification |
| --- | --- |
| Syntax | JSON, UTF-8 encoded |
| Root value | Object |
| `id` | Identifier string; do not interpret as a number for arithmetic |
| `status` | One of `CREATED`, `PAID`, `CANCELLED` |
| `total.amount` | String of digits representing a non-negative integer amount in the currency unit |
| `total.currency` | `VND` within the scope of this illustrative contract |
| Required fields | `id`, `status`, `total`; inside `total`: `amount`, `currency` |
| Additional fields | Clients reading responses must ignore unknown fields; server still controls published data |
| Sensitive data | No confidential payment details in this representation |

These are decisions of the example, not universal rules for all `+json` media types. If multiple currencies or fractional amounts are needed, redesign the monetary representation and explicitly document precision and rounding rules.

For input documents, the rule for accepting unknown fields may differ from output. For example, the server may reject disallowed input fields to prevent clients from believing a value was updated. Do not apply the exact same policy mechanically in both directions.

A complete specification also needs valid examples, rejected examples, size limits, validation rules, ownership, and compatibility policy. OpenAPI describes schemas and media types; business semantics such as "when an order can be cancelled" need additional prose and processing rules.

## 7. Versioning inside a media type is a contract choice

An example might publish two representations:

```text
application/vnd.acme.order.v1+json
application/vnd.acme.order.v2+json
```

HTTP does not automatically convert between v1 and v2, nor does it assume v2 is better for every client. The server must maintain data mappers for each representation, and the client must request the type it understands.

Changing `amount` from a string in major currency units to a number in minor units can cause amounts to be misinterpreted even though the document remains valid JSON. Keeping the same media type name for such a change will break old clients' assumptions.

Conversely, adding an optional field may be compatible if the contract already requires clients to ignore unknown fields. Adding a new enum value is not necessarily compatible: applications might use switch logic that only accepts known values.

Another approach is defining a parameter such as `version=2` for a custom media type. That is also a convention requiring clear specification, support, and testing. Do not add `version=2` to `application/json` and treat it as a built-in standard versioning mechanism.

If both `application/json` and a custom media type are supported, determine:

1. Whether they share the same schema and semantics.
2. Which stable contract `application/json` is bound to.
3. Which type the server chooses when the client omits `Accept` or sends `*/*`.
4. What response clients receive when a type is retired and what migration path exists.

Do not silently change the meaning of `application/json` to "the latest version" if existing clients rely on the old contract.

## 8. Correct mapping in Java/Spring MVC

In Spring MVC, the two mapping attributes serve opposite directions:

| Attribute | Related header | Role |
| --- | --- | --- |
| `consumes` | Request `Content-Type` | Restricts the input content types an endpoint accepts |
| `produces` | Request `Accept` and response type | Declares the media types an endpoint can produce |

These are handler selection conditions, not instructions to automatically convert any data into the matching format. Declaration syntax is described in [Spring MVC: Mapping Requests](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-requestmapping.html#mapping-consumes).

The example below is an illustrative controller for an application already configured with Spring MVC and a JSON converter. It serves only sample order `42`, uses Java 17 or later for `record` declarations, and does not implement persistence or order business logic:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderRepresentationController {

    public static final String ORDER_V1 =
            "application/vnd.acme.order.v1+json";

    @GetMapping(path = "/orders/{id}", produces = ORDER_V1)
    public ResponseEntity<OrderDocument> getOrder(
            @PathVariable("id") String id) {

        if (!"42".equals(id)) {
            return ResponseEntity.notFound().build();
        }

        OrderDocument order = new OrderDocument(
                "42",
                "PAID",
                new Money("125000", "VND")
        );

        return ResponseEntity.ok()
                .contentType(MediaType.parseMediaType(ORDER_V1))
                .varyBy("Accept")
                .cacheControl(CacheControl.noStore())
                .body(order);
    }

    public record OrderDocument(String id, String status, Money total) {
    }

    public record Money(String amount, String currency) {
    }
}
```

Notable design decisions:

- `produces` and `contentType(...)` declare the exact same media type, avoiding claiming one type in the mapping while sending another.
- Only `id=42` has sample data; other identifiers return `404` with no body in this controller.
- `noStore()` keeps the example out of caching scope; real caching policies must be designed around data sensitivity and lifecycle.
- `Vary: Accept` records the representation negotiation dimension. If caching and multiple representations are enabled later, cache configuration must continue accounting for this dimension.

When creating an endpoint that accepts plain JSON and returns the custom order representation, the annotation could be:

```java
@PostMapping(
        path = "/orders",
        consumes = "application/json",
        produces = OrderRepresentationController.ORDER_V1
)
```

This is only the mapping declaration for an order-creation method, not code added directly to the sample controller. A real method needs an input DTO, validation, order creation logic, `201 Created`, and an appropriate `Location`.

### 8.1. A readable converter does not mean the endpoint accepts it

The general path of a request with a body is:

```text
Request Content-Type
    -> handler consumes condition
    -> message converter reads content
    -> DTO and validation
    -> business processing
```

Output likewise requires both a `produces` condition matching `Accept` and a converter able to write the object under the selected media type.

Concretely, Spring Framework 6.2's `MappingJackson2HttpMessageConverter` supports `application/json` and the `application/*+json` pattern by default in the converter's media type list. That converter capability is stated in the [official Javadoc](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/http/converter/json/MappingJackson2HttpMessageConverter.html).

However, a handler declaring only `consumes = "application/json"` does not automatically become a handler for every subtype ending in `+json`. Mapping conditions and converter capabilities are two separate steps.

When changing Spring versions, JSON libraries, or converter configurations, verify actual configuration. Do not infer from one converter that all Java/Spring environments share identical behavior.

### 8.2. Avoid overly broad input acceptance

An endpoint can be configured to accept multiple specific media types if their contracts are supported. Do not allow all `application/*+json` and assume every document is an order DTO.

For example, `application/problem+json` and `application/json-patch+json` documents can both be read by a JSON parser, but they are not order representations. The processor must select the right semantics before accepting data for business execution.

Similarly, changing an annotation to `produces = "*/*"` does not make the application capable of producing every format. That capability still depends on converters and representation-building code.

## 9. Explicitly document media types in OpenAPI

In OpenAPI, each key under `content` describes a media type paired with its corresponding schema and examples. Do not just write "returns JSON" if clients need a specific media type. See [OpenAPI 3.1.1, Media Type Object](https://spec.openapis.org/oas/v3.1.1.html#media-type-object).

The abbreviated specification below describes the sample GET above:

```yaml
openapi: 3.1.1
info:
  title: Order Representation Demo
  version: 1.0.0

paths:
  /orders/{id}:
    get:
      summary: Read sample order
      description: Only identifier 42 has data in this example.
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order representation version 1
          content:
            application/vnd.acme.order.v1+json:
              schema:
                $ref: '#/components/schemas/OrderV1'
              example:
                id: '42'
                status: PAID
                total:
                  amount: '125000'
                  currency: VND
        '404':
          description: No sample order found with this identifier
        '406':
          description: No representation matches Accept

components:
  schemas:
    OrderV1:
      type: object
      required: [id, status, total]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [CREATED, PAID, CANCELLED]
        total:
          $ref: '#/components/schemas/MoneyV1'
      additionalProperties: true

    MoneyV1:
      type: object
      required: [amount, currency]
      properties:
        amount:
          type: string
          pattern: '^[0-9]+$'
          description: Non-negative integer amount in VND
        currency:
          type: string
          enum: [VND]
      additionalProperties: true
```

In this example, `additionalProperties: true` expresses that the schema allows additional fields. That does not automatically force a generated SDK to ignore unknown fields; client configuration and testing must still align with the contract.

If an endpoint accepts a body, declare input media types under `requestBody.content`. If both plain JSON and a custom media type are supported on output, list each under `responses.<status>.content` and ensure the server can actually produce them.

Do not create header parameters named `Accept` or `Content-Type` to replace `content` declarations. What needs describing are the content types the operation actually accepts and returns.

## 10. Error responses also have their own media type

An API can return an order representation on success and Problem Details on error. The JSON format for Problem Details is identified by `application/problem+json`, per [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html#section-3).

Example contract for a complete API, independent of the minimal error handling in the sample controller:

```http
GET /orders/999 HTTP/1.1
Host: api.example.test
Accept: application/vnd.acme.order.v1+json, application/problem+json
```

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "No order matched the request.",
  "instance": "/orders/999"
}
```

The URIs in the example are hypothetical. A real API must decide what details can be safely disclosed to callers, especially when identifiers could be used for data probing.

Clients must inspect the response status code and `Content-Type` before mapping the body. Do not deserialize every response into `OrderDocument` simply because the endpoint is under `/orders`.

Including `application/problem+json` in `Accept` is not enough for the server to automatically have that error handler. The application must configure exception handling and declare error schemas in the corresponding contract. The GET controller in Section 8 only illustrates the success response and a bodyless `404`.

## 11. Caching, permissions, and authentication cannot be inferred from the name

When the same URI has multiple representations selected via `Accept` and responses can be cached, consider `Vary: Accept` together with cache or CDN configuration. If the representation-selection dimension is ignored, clients may receive a document stored for a different request.

Adding `Vary` alone does not solve caching of private data. Choose an appropriate `Cache-Control`, govern shared caches, and ensure authorization outcomes are never mixed across callers. For examples with private data where caching is not designed yet, `no-store` is a simple illustrative choice.

Media types also do not grant permissions. A caller sending `Content-Type: application/vnd.acme.order.v1+json` does not prove they are allowed to edit the order, are authenticated, or that the data is safe to trust.

On input, still limit payload size, structural depth, and updatable fields. On output, use DTOs containing publishable fields; do not return raw entities with internal fields just because a serializer can write JSON.

If endpoint processing requires idempotency, the media type does not replace an idempotency contract. The server must define how retried requests are compared; the same business data can serialize into different JSON byte sequences due to property order or whitespace.

## 12. Hands-on observation of contract behavior

The following commands are for learners running the sample controller themselves, assuming the application listens on port `8080`. In PowerShell, use `curl.exe` to invoke the curl executable.

### 12.1. Requesting the right media type

```powershell
curl.exe -i -H "Accept: application/vnd.acme.order.v1+json" "http://localhost:8080/orders/42"
```

Expected from the sample controller: `200`, `Content-Type: application/vnd.acme.order.v1+json`, `Cache-Control` containing `no-store`, `Vary` containing `Accept`, and a body matching the described schema.

Do not rely on header appearance order or JSON property order to determine success.

### 12.2. Testing a plain JSON request

```powershell
curl.exe -i -H "Accept: application/json" "http://localhost:8080/orders/42"
```

With a mapping having only `produces = ORDER_V1`, standard Spring MVC returns `406` when no matching representation exists. This demonstrates that the `+json` suffix does not automatically expand handler selection to `application/json`.

If the application has custom content negotiation or error-handler configuration, compare results against that configuration. Do not treat an environment-specific difference as a reason to ignore the contract.

### 12.3. Requesting an unsupported type

```powershell
curl.exe -i -H "Accept: application/xml" "http://localhost:8080/orders/42"
```

Under the example's policy, the expected result is `406`. Merely changing the response `Content-Type` header to XML will not fix this error: the server must actually produce XML content if it intends to publish XML support.

### 12.4. Checking input cases when extending to POST

After implementing POST yourself according to the contract in Section 4, check the following scenarios:

| Input | What to observe |
| --- | --- |
| `application/json`, valid JSON | Creates the order per business rules and returns the right output media type |
| `text/plain`, content looking like JSON | Rejected per `consumes` policy, without guessing the format |
| `application/json`, malformed JSON | Reports a content-reading error, not confused with unsupported media type |
| `application/problem+json`, object with some fields matching DTO | Not accepted as an order creation request just because the parser can read it |
| `Accept` accepting only types the server cannot produce | Handled per published negotiation policy |

This is a practical exercise for the learner; the POST and PATCH endpoints must be implemented separately before running the corresponding cases.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `Accept` to describe the request body | Endpoint or client chooses the wrong format | Put the outbound body type in `Content-Type` |
| Assuming all `+json` types share the same schema | Reads JSON successfully but misinterprets semantics | Identify the specific media type and apply its contract |
| Creating a new subtype without writing a specification | Clients do not know fields or compatibility rules | Write schemas, semantics, examples, and change policies |
| Only changing headers to "support" XML or PDF | Actual content does not match declaration | Generate the proper representation via a converter or generator |
| Assuming `vnd.` means already registered | Misstates the status of the format | Separate naming from registration procedures |
| Using `application/*+json` as a guaranteed HTTP wildcard | Behavior differs across components | List concrete types or govern and test extension mechanisms |
| Reusing the v1 name for content with changed currency units | Old clients misinterpret the data | Maintain the old contract or publish a new representation |
| Checking only the body in tests | Misses `Content-Type`, negotiation, and caching | Verify status, headers, and schema together |

## 14. Takeaways for representation design

A media type defines how content is interpreted. A structured syntax suffix helps identify the underlying syntax for generic processing; the specific media type contract explains the domain-specific rules.

For a Java/Spring REST API, start from the representation to be exchanged, look for an existing suitable media type, and then document its schema and semantics. Only add a custom media type when it provides clear identification value and can be maintained consistently across documentation, code, clients, error handling, and tests.
