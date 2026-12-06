# Self-Descriptive Messages and the Role of Media Types

## 1. Lesson Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson explains how an HTTP message provides the information a recipient needs to understand and process a request or response. The focus is on the **self-descriptive** property of messages and the role of **media types** in API contracts.

After this lesson, you will be able to:

- Read method, URI, status code, headers, and body as coordinated parts of one message.
- Distinguish the content type being sent from the response type the caller wishes to receive.
- Explain the limitations of `application/json` and the value of specialized media types.
- Distinguish content-type errors, content-negotiation errors, and business-data errors.
- Apply these principles when designing contracts and structuring HTTP adapters in Java/Spring or equivalent technologies.

## 2. Why Looking Only at JSON Is Not Enough

Suppose a client receives a body:

```json
{
  "id": "ord_8421",
  "status": "PENDING"
}
```

From these two fields alone, the recipient does not yet fully know:

- Is this the result of reading an existing order or the response after creating a new order?
- Did the request succeed, or is this data attached to an error?
- Is `PENDING` an order status or a payment attempt status?
- Was a new resource just created, and at which URI can it be accessed?
- Under which contract should the body be interpreted?

Place that body inside a fuller message:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/ord_8421

{
  "id": "ord_8421",
  "status": "PENDING"
}
```

Now the client has clearer grounds for processing:

- `201 Created` indicates the request resulted in creating a resource.
- `Location` identifies the URI of the primary resource created in this response.
- `Content-Type` states the sent payload is JSON.
- The order representation contract explains the business meaning of `id` and `status`.

An HTTP message must be read as a whole. A valid JSON body does not replace the semantics of methods, status codes, or metadata.

The HTTP examples in this lesson omit certain transport details and authentication credentials to focus on the lesson topic. Real implementations must still obey the chosen authentication, authorization, and transport contracts.

## 3. Self-Descriptive Messages in REST

### 3.1. Self-Descriptiveness Is Message Interpretability

A self-descriptive message provides the information needed for a recipient to understand how to process it, based on agreed protocol semantics, metadata, and representation types.

In REST, this is part of the **uniform interface** constraint. Parties use shared rules to interact with resources, rather than each endpoint inventing an entirely custom way to interpret messages.

For example, a client can understand `Content-Type`, `Location`, or `Cache-Control` via standard HTTP semantics even if it has never called this specific ordering API before.

### 3.2. Self-Descriptive Does Not Mean No Contract Knowledge Is Needed

A client still needs to understand the protocol, media types, and domain semantics used by the application. `application/json` does not teach a client that `totalAmount` is money or what transitions `PENDING` permits.

Self-descriptiveness also does not require stuffing full API documentation, schemas, and interaction history into every response. Rules already established by a media type or contract can be reused.

What must be avoided is forcing recipients to guess processing rules from uncontracted cues, such as "if the body has a `result` field, treat it as success" even when the HTTP status code reports an error.

### 3.3. Distinguishing from Stateless

The two properties are related, not synonymous:

- **Stateless** concerns whether the server must retain conversational context from prior requests to understand the current request.
- **Self-descriptive messages** concerns whether the message's components supply clear enough semantics for the recipient to process it.

A request can fully identify a resource and still declare the wrong `Content-Type`. Conversely, declaring `Content-Type` accurately does not fix a server relying on "the order selected in the previous session."

## 4. Components That Together Create Meaning

| Component | Role | Example |
|---|---|---|
| HTTP method | States operation semantics against the target resource | `GET`, `POST`, `PATCH` |
| Target URI | Identifies the resource the request acts upon | `/products/P-100` |
| Status code | Reports request processing outcome per HTTP semantics | `200`, `201`, `400`, `415` |
| `Content-Type` | Describes the media type of the payload being sent | `application/json` |
| `Accept` | Lists response media types the caller accepts | `application/json, application/problem+json` |
| Other headers | Supply metadata or processing controls | `Location`, `ETag`, `Cache-Control` |
| Body | Carries representation or operation payload per media type | Order JSON, problem document, patch document |

Not every message contains all components. For instance, a `204 No Content` response has no body; do not force an empty JSON object into it just to make responses look uniform.

A `GET` returning `200 OK` can carry a product representation. A `POST` returning `201 Created` can carry the newly created resource representation. Body shapes may look identical while interaction semantics differ.

## 5. What Does a Media Type Describe?

### 5.1. Basic Structure

Media types typically take the form:

```text
type/subtype
type/subtype; parameter=value
```

Some examples:

| Media Type | Primary Meaning |
|---|---|
| `application/json` | Payload uses JSON syntax |
| `application/xml` | Payload uses XML syntax |
| `text/html` | Payload is an HTML document |
| `application/problem+json` | Error details per Problem Details model, formatted in JSON |
| `application/json-patch+json` | Operation document per JSON Patch |
| `application/merge-patch+json` | Update document per JSON Merge Patch |

Parameters carry meanings defined by the corresponding media type. Never invent a custom parameter and assume all clients or frameworks will understand it.

### 5.2. Resource and Representation Type Are Different Concepts

`/products/P-100` identifies the product resource. `application/json` describes the content type of one transferred representation.

The same resource can be offered in multiple representation types if the API supports it. For instance, a client may receive JSON or XML while accessing the same product.

That does not force every API to support multiple formats. A JSON-only API still needs to declare its content type and data contract accurately.

### 5.3. `application/json` Has Semantic Limits

JSON defines how to represent objects, arrays, strings, numbers, booleans, and null. By itself it does not specify:

- Whether `price` is in dong, thousands of dong, or another unit.
- Which format and timezone `createdAt` uses.
- Which fields are required or optional.
- Whether `CANCELLED` still permits updates.
- Which algorithm applies to a body sent with `PATCH`.

Those meanings require application contracts, schemas, documentation, or specialized media types. Valid JSON syntax is only part of understanding a message.

## 6. Distinguishing `Content-Type` and `Accept`

### 6.1. `Content-Type`: What Content Am I Sending?

In an order creation request:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json, application/problem+json

{
  "items": [
    {
      "productId": "P-100",
      "quantity": 2
    }
  ]
}
```

`Content-Type: application/json` describes the request body. It helps the server pick how to parse the incoming payload.

In a response, `Content-Type` describes that response's body. Both sides may send different media types within the same interaction.

For instance, the request uses plain JSON, while invalid input prompts the server to return error details as `application/problem+json`.

### 6.2. `Accept`: Which Types Am I Willing to Receive?

`Accept` specifies the response media types acceptable to the client. It does not describe the request body and does not convert JSON into XML.

```http
GET /products/P-100 HTTP/1.1
Accept: application/json
```

This request needs no body. `Accept` is still meaningful because the client asks for a JSON representation in the response.

If `Accept` is omitted, no media type preference constraint is sent via that header; the server can serve its default representation type per contract. Do not assume omitting `Accept` always means requesting JSON.

### 6.3. Both Directions Can Differ

| Case | Request `Content-Type` | Request `Accept` | Possible Response `Content-Type` |
|---|---|---|---|
| Read product | No body to describe | `application/json` | `application/json` |
| Order creation succeeded | `application/json` | `application/json, application/problem+json` | `application/json` |
| Order creation failed input validation | `application/json` | `application/json, application/problem+json` | `application/problem+json` |
| Update with JSON Patch | `application/json-patch+json` | `application/json, application/problem+json` | Resource JSON or problem details depending on outcome |

Each case also depends on the formats the endpoint actually supports. Putting a value in `Accept` does not magically equip the server with a new format converter.

### 6.4. Priorities via Quality Factor `q`

Clients can express preferences:

```http
Accept: application/json, application/xml;q=0.5
```

Here, JSON has the default weight `1`, higher than XML's `0.5`. A value of `q=0` indicates that type is not acceptable.

The server selects based on supported types and negotiation rules. The client must still inspect the actual response `Content-Type` rather than assuming it always gets its top preference.

## 7. Reading a Self-Descriptive Interaction

### 7.1. Product Read Request

```http
GET /products/P-100 HTTP/1.1
Host: api.example.test
Accept: application/json, application/xml;q=0.5
```

The server supports both JSON and XML and selects JSON for this interaction:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept
ETag: "P-100-json-v3"

{
  "id": "P-100",
  "name": "Notebook",
  "price": 125000,
  "currency": "VND"
}
```

The contract defines `price` as integer Vietnamese dong. The message also carries metadata for HTTP-aware components:

- `Content-Type` specifies the body is parsed as JSON.
- `Cache-Control` permits caches to reuse this public response within the stated directive's timeframe.
- `Vary: Accept` indicates representation selection depends on `Accept`, enabling caches to distinguish variants.
- `ETag` provides a representation validator per API and HTTP rules.

This example uses public product data. Never copy this public cache policy onto per-user private data without designing an appropriate policy.

A cache does not need to know what a "notebook" is to obey cache directives. That is a key benefit of metadata with shared semantics.

### 7.2. Matching Content with Wrong Metadata Still Causes Problems

If the server sends that exact same JSON with:

```http
Content-Type: text/plain
```

then although the payload looks like JSON, it declares plain text. A client processing strictly by media type may decline to invoke a JSON parser.

Clients should not have to sniff every body by peeking at the first character or trying parsers until one succeeds. Contracts should declare accurate content types; if additional formats are supported, declare and handle them explicitly.

## 8. Same JSON Syntax, Different Semantics

### 8.1. JSON Patch Is a List of Operations

Suppose the product has a `name` field. A JSON Patch request can look like:

```http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/json-patch+json
Accept: application/json, application/problem+json

[
  {
    "op": "replace",
    "path": "/name",
    "value": "Hardcover notebook"
  }
]
```

Here, the body is an array of operations. `op`, `path`, and `value` carry semantics defined by JSON Patch. The server must also verify the endpoint supports this update format, that the path is writable, and that the resulting data is valid.

### 8.2. JSON Merge Patch Describes Structural Changes

An alternative is:

```http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json, application/problem+json

{
  "name": "Hardcover notebook"
}
```

This body is interpreted per JSON Merge Patch. For the object in this example, the sent field is applied per merge patch rules; fields absent from the patch remain untouched by that merge step.

In merge patch rules for objects, `null` means delete the member, so it cannot arbitrarily be treated as "do not update." Arrays are also not patched element-by-element in ways a reader might guess. The API must specify editable fields and validate the resulting resource against business rules.

### 8.3. Do Not Swap Media Type Labels Arbitrarily

Both bodies above are valid JSON, yet their interpretations cannot be swapped:

- A JSON Patch processor expects a document of valid patch operations.
- A JSON Merge Patch processor applies the merge algorithm per patch document rules.
- `application/json` by itself defines no standard update algorithm for `PATCH`.

If an API chooses to accept `application/json` for a custom update operation, it must document those custom rules explicitly. Never assume clients will guess the same convention.

### 8.4. The `+json` Suffix Helps, Yet Is Not Enough

The `+json` structured syntax suffix signals that a representation uses JSON syntax, helping tools recognize generic parsing capability. It does not make different media types semantically or operationally equivalent.

Being able to parse JSON of a problem detail does not mean a client may apply it as a patch document. Likewise, do not assume every framework negotiates or accepts every `+json` subtype automatically without configuration.

## 9. Error Media Types and HTTP Status Codes

### 9.1. A Structured Input Error

Suppose an order creation request has quantity `0`. The API can return Problem Details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-order",
  "title": "Invalid order data",
  "status": 400,
  "detail": "One or more fields failed order creation requirements.",
  "instance": "/problem-occurrences/err_100",
  "errors": [
    {
      "field": "items[0].quantity",
      "code": "MUST_BE_POSITIVE"
    }
  ]
}
```

In this model:

- `type` identifies the problem type via URI.
- `title` gives a short human-readable summary of the problem type.
- `status`, when provided, states the HTTP status code for that occurrence and must match the actual HTTP status.
- `detail` explains the specific occurrence.
- `instance` identifies the specific occurrence via URI.
- `errors` is an extension defined by this API contract; it is not a universal required field of Problem Details.

Not every field in this example is mandatory in every problem detail. Clients must understand the model and extensions supported by the API instead of assuming all errors share this exact shape.

A generic client can understand standard problem-detail fields. A client aware of the `errors` convention can highlight the specific input field without parsing localized prose in `detail` to find the quantity field.

### 9.2. Distinguishing Error Categories

| Situation | Typical Contract Outcome | Key Distinction |
|---|---|---|
| Endpoint accepts only JSON, request sends XML | `415 Unsupported Media Type` | Inbound content type is unsupported |
| Client accepts only XML, server only provides JSON | May return `406 Not Acceptable` | No response representation matches negotiation |
| Request declares JSON, body has invalid JSON syntax | `400 Bad Request` | Payload cannot be parsed per declared type |
| Valid JSON syntax, invalid quantity value | This example chooses `400 Bad Request` | Content type is fine; data violates contract |

`406` depends on the server's negotiation policy: the server may strictly enforce `Accept`, or apply another allowed fallback documented in the contract. Do not claim every `Accept` mismatch always yields `406` in every implementation.

These distinctions help clients react properly. Resending an XML body with a different quantity will not fix an endpoint that only accepts JSON; changing `Accept` will not fix malformed JSON syntax.

### 9.3. Error Media Types Do Not Replace Status Codes

An error described using `application/problem+json` still needs an appropriate HTTP status code. Returning `200 OK` for every outcome and making clients inspect a `success` field undermines generic HTTP handling by intermediaries and clients.

Conversely, returning `400` with no helpful error payload can leave clients unable to guide users in fixing inputs. HTTP status codes and error representations complement each other.

## 10. Do Not Confuse Media Types with Other Specification Layers

### 10.1. Media Type and Schema

A media type identifies the representation kind and its associated rules. A schema specifies finer data structure: field types, requiredness, bounds, and representable constraints.

For example:

```text
Media type:
  application/json

Product representation contract:
  id: string, required
  name: string, required
  price: non-negative integer, VND unit
  currency: string "VND" within example scope
```

Schemas do not replace all business rules either. Whether a user has permission to change prices still depends on authentication context and server policies.

OpenAPI can describe accepted or returned media types alongside schemas for each response. Keep those descriptions aligned with actual runtime behavior.

### 10.2. Media Type and Content Encoding

The following two headers describe two separate concerns:

```http
Content-Type: application/json
Content-Encoding: gzip
```

`Content-Encoding: gzip` indicates the content has been gzip-encoded. After decoding gzip, the recipient interprets the representation as `application/json`.

Never change `Content-Type` to an unrelated type merely because the body is compressed. Media type, content compression, and character encoding choice are distinct concerns. JSON exchanged between systems should use UTF-8 per JSON specifications; examples in this lesson use `application/json` without adding a custom charset parameter.

### 10.3. Media Type and Contract Versioning

An API can design a custom subtype, such as:

```text
application/vnd.example.order+json
```

This name merely illustrates a dedicated representation type for orders. Picking a custom subtype name does not automatically grant semantics, compatibility, or tool support. Data interpretation rules and contract-change conditions still must be defined.

If an API uses a version parameter or another versioning mechanism, parties must agree clearly on selection rules. No invented parameter causes clients to understand a new version automatically.

You do not need a unique media type for every endpoint. Choose based on semantics to publish, reuse level, and integrator capabilities.

### 10.4. Media Type and Hypermedia

A media type or representation contract can specify how to recognize links and controls for next interactions. Clients then know how to discover and invoke capabilities offered by the server.

However, merely adding a `links` field to a JSON object does not establish a general rule. Link relations, URI resolution, and action input contracts must be defined. `application/json` alone defines none of those.

## 11. Applying in Java/Spring

### 11.1. DTO Shape and Media Type Are Separate Concerns

A Java DTO can describe product data:

```java
import java.math.BigDecimal;

record ProductResponse(
        String id,
        String name,
        BigDecimal price,
        String currency
) {}
```

This object does not decide whether the response becomes JSON, XML, or another format. Choosing message converters and setting headers belong to HTTP handling and configuration.

Similarly, a Java object with `type`, `title`, and `detail` fields does not guarantee full Problem Details compliance if the HTTP status or `Content-Type` is wrong.

### 11.2. Decisions to Express at the HTTP Adapter

An implementation contract can be written out as:

```text
POST /orders
  Accepted inbound content:
    application/json
  Success:
    201 Created
    Content-Type: application/json
    Location: URI of created order
  Input error:
    400 Bad Request
    Content-Type: application/problem+json

PATCH /products/{productId}
  Accepted inbound content:
    application/merge-patch+json
  Success with body:
    200 OK
    Content-Type: application/json
```

In Java/Spring or equivalent stacks, divide responsibilities clearly:

| Layer | Responsibility |
|---|---|
| Routing & HTTP handling | Define endpoints, methods, and supported media types |
| Content readers/writers | Serialize/deserialize between wire payloads and application types accurately |
| Data validation | Validate payload structure and input requirements |
| Business logic | Decide operation validity by resource, permissions, and current state |
| Response & error handling | Produce consistent statuses, headers, media types, and representations |

Do not assume success-response configuration automatically applies properly to all errors. Body parsing errors, unsupported media type errors, and business errors may traverse different handler paths. Contracts must cover what clients actually receive.

### 11.3. Points to Verify During Integration

- Requests declare the correct media type for the body sent.
- Responses declare the correct media type for the actual body returned.
- Clients accept the expected response types, including agreed error media types.
- Status codes and headers match operation outcomes.
- Update rules, data units, and error extensions are clearly documented.
- Tools and frameworks genuinely support all advertised types rather than merely listing names in docs.

These serve as contract verification criteria during implementation. Having a DTO or valid schema alone does not prove the full HTTP interaction is correct.

## 12. Practice Exercise

### 12.1. Diagnosing a Faulty Contract

A client sends:

```http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/json
Accept: application/xml

{
  "name": "New Notebook"
}
```

The server responds:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

{
  "success": false,
  "message": "Update format not supported"
}
```

Analyze three problem areas:

1. Have client and server agreed on rules for applying the `PATCH` body?
2. Does the client's `Accept` match response types the endpoint supports?
3. Do status, `Content-Type`, and error content coordinate consistently?

### 12.2. One Way to Fix It

Suppose the contract selects JSON Merge Patch for product updates, JSON for success responses, and JSON Problem Details for errors. The client can send:

```http
PATCH /products/P-100 HTTP/1.1
Content-Type: application/merge-patch+json
Accept: application/json, application/problem+json

{
  "name": "New Notebook"
}
```

If successful and returning the updated representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "P-100",
  "name": "New Notebook",
  "price": 125000,
  "currency": "VND"
}
```

If a request uses a content type the endpoint does not support, the server can return `415 Unsupported Media Type` per contract instead of `200 OK` with a failure flag. If an error body is returned, its media type must accurately describe the error format sent, and error negotiation must be agreed upon.

When designing and reading a REST API, determine resources, HTTP semantics, and representation types together. Media types guide how content is parsed; data and business contracts clarify meanings that wire formats alone cannot supply.
