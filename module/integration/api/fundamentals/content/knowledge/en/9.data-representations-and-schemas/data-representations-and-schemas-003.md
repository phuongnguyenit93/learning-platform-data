# The Role of Content-Type and Accept in Content Negotiation

When two systems exchange data over HTTP, they must agree not only on **resources and operations**, but also on **how data is represented**. One system may send JSON, another may only read XML, or the same endpoint may serve multiple formats depending on the client's capabilities. Two key headers for expressing this contract are **`Content-Type`** and **`Accept`**.

This lesson belongs to the chapter **Data Representations and Schema Contracts** in the `INTEGRATION_API_FUNDAMENTALS` module, where an API is treated as a communication contract between systems. The goal is to understand HTTP semantics around content formats, know how to negotiate representations, design error responses, and test incompatibility scenarios—while considering security, performance, reliability, and API evolution.

**Core message:** `Content-Type` describes **the content of the current message**; `Accept` describes **which representation types the client is willing to receive in the response**. These two headers answer different questions, so you should never swap them or infer the meaning of one from the other.

## 1. Two Independent Directions in One HTTP Call

An HTTP request can carry a **request body** sent from the client to the server and a **response body** sent from the server back to the client. Each direction can use a different format.

```mermaid
sequenceDiagram
    participant C as Integrating Client
    participant S as API Server
    C->>S: POST /v1/orders<br/>Content-Type: application/json<br/>Accept: application/xml
    Note over S: Parse request body as JSON<br/>and validate input contract
    Note over S: Select XML if supported<br/>and matching Accept
    S-->>C: 201 Created<br/>Content-Type: application/xml<br/>XML Body
```

In this diagram:

- Request `Content-Type: application/json` states that **the body the client is sending is JSON**.
- Request `Accept: application/xml` states that the client **prefers/allows receiving XML**, according to the listed media ranges.
- Response `Content-Type: application/xml` indicates that **the body the server returns is XML**.
- HTTP status `201 Created` indicates that the resource was created; the status does not itself describe the body format.
- Whether the API actually supports a JSON request with an XML response is **a contract decision of the server**, not an automatic conversion by HTTP.

An illustrative request/response pair:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/xml

{"customerId":"cus_17","items":[{"sku":"SKU-51","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/xml

<order>
  <id>ord_2048</id>
  <status>draft</status>
</order>
```

If the server only supports returning JSON and cannot fulfill the request for XML, the outcome must follow the published **negotiation policy**; the server may return `406 Not Acceptable` or, in some situations, choose a default response, as analyzed later.

## 2. What Is a Media Type and Why Must It Be Published Clearly?

Common values for `Content-Type` or `Accept` are **media types**, such as `application/json`, `application/xml`, `text/csv`, `image/png`, or `application/pdf`.

General structure:

```text
type/subtype; parameter=value
```

Examples:

| Media type | Typically describes | What must be understood |
|---|---|---|
| `application/json` | JSON | Requires a contract for field names, types, units, nulls, and valid data |
| `application/xml` | XML | May require namespaces, XSD, parsing rules, and charset |
| `text/plain` | Plain text | Does not by itself provide business data structure |
| `text/csv` | CSV data | Must agree on delimiter, header, encoding, quoting, and column schema |
| `application/octet-stream` | Generic binary bytes | Does not tell the client whether it is an image, PDF, or custom format |
| `application/pdf` | PDF | Document data, not a JSON object |
| `application/problem+json` | Structured error per Problem Details | Has standard fields and may include extensions |
| `application/vnd.example.order+json` | Application media type with JSON structure | Requires a specific published contract and documentation |

A media type **does not replace a schema**. `application/json` only tells you how to parse data into JSON values; it does not state whether `totalAmount` is an integer in VND or a decimal in USD, which values `status` can take, or whether `customerId` is required.

Example of two bodies that are both JSON:

```json
{"amount":250000,"currency":"VND"}
```

```json
{"amount":"250000 VND"}
```

Both are valid JSON, yet they **do not share the same schema**. Server and client must share the corresponding representation contract; schema mismatches are handled differently from media type mismatches.

## 3. Content-Type on the Request: How Will the Server Interpret the Body?

The **request** `Content-Type` describes the content the client is sending. The server can use it to:

1. Select the decoder (JSON parser, XML parser, multipart parser, etc.).
2. Determine whether that format is supported for the **specific endpoint and operation**.
3. Check relevant media type parameters.
4. Parse and validate the schema before executing business logic.
5. Reject incompatible content instead of "guessing" from the first few bytes.

### Example: Server Receives JSON

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{
  "customerId": "cus_17",
  "items": [{"sku": "SKU-51", "quantity": 2}]
}
```

If the endpoint publishes that it only accepts `application/json` for the request body, the server must handle each case properly:

| Case | Primary issue | Typically appropriate response |
|---|---|---|
| `Content-Type: application/json` and valid body | Supported format, parsed successfully | Proceed to schema/business validation |
| `Content-Type: application/xml` when endpoint only accepts JSON | Input format not supported | `415 Unsupported Media Type` |
| `Content-Type: application/json` with unparseable body | Invalid JSON syntax | `400 Bad Request` |
| Valid JSON body missing a required field | Violates schema/data constraints | `400` or `422 Unprocessable Content` per contract |
| Valid data but action conflicts with resource state | Conflicts with business state | May be `409 Conflict` |

**Important distinction:** `415` refers to an **unsupported input content type** (and in some cases an unsupported content coding). It is not a catch-all label for every validation error.

### Do Not Omit Content-Type and Hope the Server Guesses

If a request has a body but lacks `Content-Type`, HTTP does not guarantee the server knows which format the content uses. A server may define default handling for an endpoint, but for public integration APIs, it **should require an explicit input format** and document behavior when the header is missing.

Example:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test

{"customerId":"cus_17"}
```

This is a request with a body that **does not declare a media type**. If a client relies on the server guessing today that it is JSON, the integration can break when proxies or frameworks change. Always send `Content-Type: application/json` when actually sending JSON.

### Requests Without a Body

A typical GET request without a request body **does not need `Content-Type`** just to read a JSON response. Set `Accept` if the client wants to indicate the expected response type. Do not mechanically add `Content-Type: application/json` to every GET thinking it means "I want to receive JSON."

## 4. Content-Type on the Response: What Did the Client Actually Receive?

The **response** `Content-Type` describes the media type of **the response content being sent**. The client should use this information, together with the endpoint contract, to choose the appropriate parser.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

```http
HTTP/1.1 200 OK
Content-Type: application/xml

<order><id>ord_2048</id><status>confirmed</status></order>
```

Same resource and status `200`, yet **two different representations**. If a client tries to `JSON.parse` an XML response simply because the endpoint "usually returns JSON," errors can occur. A well-behaved client should:

- Check both HTTP status and `Content-Type` before decoding the payload.
- Accept only media types supported by the contract; do not parse indiscriminately.
- Distinguish success responses from error responses; error bodies may use `application/problem+json`.
- Validate the schema after parsing, because valid JSON syntax does not guarantee valid business data.

**Not every response has a body.** `204 No Content` must not send response content; `304 Not Modified` also does not carry response content in the same way as `200`. Do not force clients to parse empty JSON just because the API normally returns JSON, and do not fabricate a body to match `Accept` on responses without content.

### Both Sides Can Carry the Header

`Content-Type` on a request describes the **request body**; `Content-Type` on a response describes the **response body**. The two values do not have to mirror each other. An API that accepts `multipart/form-data` for file uploads can return `application/json` containing the saved file's ID.

## 5. Accept on the Request: Which Formats Can the Client Receive?

`Accept` is a request header indicating the **media ranges** the client desires or is willing to receive in the response. It is the signal for **proactive/server-driven content negotiation**: the server inspects its capabilities alongside the client's preferences and selects a representation.

Basic example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/json
```

If the API offers a JSON representation, the server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept

{"id":"ord_2048","status":"confirmed"}
```

`Vary: Accept` in this example matters when **the server actually selects a representation based on Accept** and the same URI can return other representations. If an endpoint has only a single fixed representation, `Vary: Accept` may not be needed.

### Accept Does Not Indicate the Request Body Type

`Accept: application/json` **does not assert** that the body sent by the client is JSON. The request below explicitly says: XML input, JSON output expected.

```http
POST /v1/orders/import HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<import><orderId>ord_2048</orderId></import>
```

The server may or may not support this combination. Both directions must be checked independently; a server that supports JSON responses **does not necessarily** accept JSON requests on every endpoint.

### What If the Client Omits Accept?

Under HTTP semantics, **omitting `Accept` means the client accepts any media type in the response**. This does not mean the response is guaranteed to be JSON; the server may select a default per its contract.

Therefore:

- Clients with a fixed parser should send a specific `Accept` header and verify the actual `Content-Type` received.
- Servers should publish their default media type when `Accept` is absent.
- If an API only supports JSON, it can still return JSON for requests without `Accept`.
- Do not equate a missing header with `Accept: application/json`.

## 6. Media Ranges, Wildcards, and the Quality Factor q

`Accept` can contain multiple comma-separated media ranges; each range can include a **quality value** (`q`) to express preference.

Example:

```http
Accept: application/json;q=1.0, application/xml;q=0.6, text/plain;q=0.2
```

Interpretation: the client prefers JSON most, accepts XML at a lower preference, and accepts plain text if needed. The server can still only choose a representation **that the endpoint itself supports**.

### Basic q Rules

| Syntax | Interpretation |
|---|---|
| `Accept: application/json` | Accepts JSON, implicit `q` equals `1` |
| `Accept: application/json;q=0.9` | JSON with preference `0.9` |
| `Accept: application/xml;q=0.5` | XML with preference `0.5` |
| `Accept: application/json;q=0` | JSON marked **not acceptable** |
| `Accept: */*` | Accepts all media types |
| `Accept: application/*` | Accepts subtypes under `application` |
| `Accept: text/*;q=0.3` | Types under `text` have `q` of `0.3` |

Valid `q` values are normally in the range **0 to 1**, with syntax limited to **at most three decimal places**. For example, `q=0.875` is valid; `q=2` is invalid. When `q` is omitted, it defaults to `1`.

**`q=0` means not acceptable**, not "slightly less preferred." If a client writes `application/json;q=0`, a broader wildcard with a higher value **does not automatically re-enable** acceptance of JSON, because when multiple ranges match, the more specific match takes precedence.

### Specificity of Media Ranges

When determining the `q` that applies to a representation, **a more specific range takes precedence over a broader wildcard**.

Example:

```http
Accept: application/*;q=0.7, application/json;q=0.2
```

For `application/json`, the effective `q` is `0.2` because `application/json` is more specific than `application/*`. For `application/xml`, the `application/*` range can apply `q=0.7`. If the server supports both JSON and XML and has no other constraints, XML may be chosen even though JSON is explicitly named.

Example blocking JSON:

```http
Accept: application/json;q=0, */*;q=1
```

`application/json` is excluded by the specific `q=0` range; another format can still be accepted under `*/*`.

### Do Not Invent Non-Standard Wildcards

The syntax `Accept: application/*+json` **is not a standard suffix wildcard mechanism in regular HTTP media range negotiation**. A client wishing to accept a specific vendor media type such as `application/vnd.example.order+json` must list the appropriate media type or a broader standard range, and still verify the received `Content-Type`. The structured syntax suffix `+json` describes format characteristics, but **does not mean servers automatically understand an invented wildcard pattern**.

## 7. How Does the Server Select a Representation?

A server may support multiple representations for the same resource, for example:

- `application/json` — representation for applications.
- `application/xml` — for legacy partners.
- `text/csv` — for list export features, if that is part of the actual contract.

Upon receiving `Accept`, the server evaluates **which media types it can produce**, determines which media ranges match along with their effective preferences, and then selects according to policy (for example, preferring higher `q`, accounting for generation capability and server cost).

```mermaid
flowchart TD
    A["Receive request<br/>and read Accept"] --> B{"Is Accept present?"}
    B -->|No| C["Choose default representation<br/>per endpoint contract"]
    B -->|Yes| D["List response media types<br/>supported by the server"]
    D --> E["Determine matching media ranges,<br/>specificity, and effective q"]
    E --> F{"Is any representation<br/>acceptable?"}
    F -->|Yes| G["Select by q and server policy"]
    F -->|No| H{"Does policy require<br/>strictly honoring Accept?"}
    H -->|Yes| I["406 Not Acceptable"]
    H -->|No| J["May return default representation<br/>and clearly publish this behavior"]
    C --> K["Return response + accurate Content-Type"]
    G --> K
    J --> K
```

This diagram depicts common **proactive negotiation**, not the sole selection algorithm for every HTTP server. When multiple representations tie on `q`, the server may apply an internal preference order or other criteria. If this decision affects consumers, document the rules.

### Representation Selection Examples

Suppose the server supports **exactly JSON and XML** for `GET /v1/orders/{id}`:

| Client's Accept | JSON acceptable? | XML acceptable? | Expected selection |
|---|---|---|---|
| `application/json` | Yes | No | JSON |
| `application/xml` | No | Yes | XML |
| `application/json;q=0.9, application/xml;q=0.5` | Yes, q 0.9 | Yes, q 0.5 | JSON |
| `application/*;q=0.7, application/json;q=0.2` | Yes, q 0.2 | Yes, q 0.7 | XML |
| `application/json;q=0, application/xml;q=0.4` | No | Yes, q 0.4 | XML |
| `text/plain` | No | No | Usually 406 if API strictly honors Accept |
| `*/*` | Yes | Yes | Server picks default, e.g., JSON |
| *No Accept sent* | Treated as accepting any media type | Same | Server picks default |

**Do not assume `Accept` forces the server to always return the desired format in every situation.** HTTP allows an origin server to **ignore Accept and return a response that does not match client preferences**, or return `406` when it cannot satisfy them. For strict integration APIs, agree on a clear policy clients can handle—usually selecting a matching representation or returning `406`.

## 8. Distinguishing 415 and 406: Two Opposite Negotiation Directions

This is the pair of HTTP status codes most frequently confused.

| Status | Question answered | Primary header involved | Example |
|---|---|---|---|
| **`415 Unsupported Media Type`** | **Does the server understand/allow the media type of data sent by the client?** | Request `Content-Type`; sometimes `Content-Encoding` | Client sends XML to an endpoint accepting only JSON |
| **`406 Not Acceptable`** | **Does the server have a response representation acceptable to the client?** | Request `Accept` and response capabilities | Client accepts only XML while endpoint outputs only JSON |

### 8.1. 415 Example: Wrong Request Body Format

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<order><customerId>cus_17</customerId></order>
```

Suppose the `POST /v1/orders` endpoint only supports JSON requests:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-content-type",
  "title": "Unsupported request media type",
  "status": 415,
  "detail": "This operation accepts application/json.",
  "code": "UNSUPPORTED_REQUEST_MEDIA_TYPE"
}
```

The server may return metadata indicating supported formats per contract; the `type` URL and `code` field here are illustrative only. Returning an `application/problem+json` error body does not mean the endpoint accepts `application/problem+json` as a request body.

### 8.2. 406 Example: No Acceptable Response Representation

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

Suppose this endpoint publishes only JSON responses, and policy requires honoring `Accept`:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/no-acceptable-representation",
  "title": "No acceptable representation",
  "status": 406,
  "detail": "The requested representation is unavailable.",
  "code": "NOT_ACCEPTABLE"
}
```

**Note:** a `406` error response needs to choose an error representation that the client can practically understand. The example above illustrates an API policy that uses Problem Details JSON for errors even when the request only accepted XML; under HTTP, the server may choose to return error information this way. If an integration's goal is to never return content outside `Accept`, the server can use another agreed error mechanism, including a response without a body. Always **clearly publish the error response policy**, rather than implicitly promising every error follows the same media type as success responses.

### 8.3. What If Both Directions Mismatch?

For example, the client sends XML and only wants CSV back, while the server only accepts and returns JSON. The server may detect the input error first or the negotiation error first depending on implementation. Consumers should not infer internal ordering solely from a single status code. The contract should document **possible errors and how to handle them**, while avoiding leaking sensitive information about supported formats before authentication/authorization.

## 9. Content-Type and Accept Do Not Replace Validation or Schemas

Consider the request-processing pipeline:

```mermaid
flowchart TD
    A["Incoming request"] --> B["Authentication / authorization<br/>per endpoint policy"]
    B --> C["Check Content-Type<br/>and content coding"]
    C --> D{"Input format<br/>supported?"}
    D -->|No| E["415"]
    D -->|Yes| F["Parse body"]
    F --> G{"Valid syntax?"}
    G -->|No| H["400 or corresponding syntax error"]
    G -->|Yes| I["Validate schema and business rules"]
    I --> J{"Data and state<br/>allow operation?"}
    J -->|No| K["400 / 422 / 409 depending on error"]
    J -->|Yes| L["Execute operation and produce result"]
    L --> M["Select representation per Accept"]
    M --> N["Response with matching Content-Type"]
```

This diagram simplifies the processing flow: in practice, the order of negotiation checks, authorization, and business work must be designed safely. **Especially for POST operations with side effects, the server should check whether an acceptable response can be produced before performing irreversible operations**, if the endpoint policy requires returning `406`. Do not commit order creation and then report `406` with no way to look up the result, because the client might retry and create duplicates.

Separating error layers keeps the contract clear:

1. **Media type / content coding (`415`):** the server does not support how the client represented the request.
2. **Parsing (`400`):** the server supports the media type, but the content has invalid syntax.
3. **Schema (`400` or `422`):** the content parses, but violates structure, values, or constraints.
4. **Business/state (`409` or appropriate code):** data is valid, but the current state disallows the operation.
5. **Response negotiation (`406`):** the server cannot provide an acceptable representation under its policy.

For a JSON document, `Content-Type: application/json` does not guarantee the `items` field exists; for XML, `Content-Type: application/xml` does not guarantee XSD validity. Both require separate schemas and validation.

## 10. Content-Type with Charset Parameters and Special Media Types

Not all media types consist solely of `type/subtype`; some carry **parameters** with specific meanings.

### JSON and Unicode

An HTTP JSON body is typically sent with:

```http
Content-Type: application/json
```

Under interoperability rules for JSON exchanged between systems outside a closed ecosystem, **JSON must use UTF-8**. The `application/json` media type registration does not define a `charset` parameter with standard semantics for changing encoding; therefore, **`application/json; charset=utf-8` is common in practice, but the parameter carries no standard meaning that alters JSON interpretation for compliant parties**. APIs should publish `application/json` and use UTF-8, avoiding reliance on clients picking other encodings.

Unicode field names and string values can appear in JSON, yet **byte-level encoding and schema** remain two separate concerns. For instance, the string `"Hà Nội"` is text data inside JSON, not a separate media type.

### XML and Charset

An XML response might send:

```http
Content-Type: application/xml; charset=utf-8
```

XML can also declare an encoding inside the document itself. The server must keep the actual bytes, internal declaration, and HTTP metadata consistent; if they conflict, clients may misparse or reject the payload. APIs exchanging XML should standardize namespaces, schemas, and encoding rules.

### Multipart/form-data for Uploads

When uploading multiple parts, clients typically send:

```http
POST /v1/files HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=----api-boundary-123
Accept: application/json

------api-boundary-123
Content-Disposition: form-data; name="metadata"
Content-Type: application/json

{"purpose":"invoice"}
------api-boundary-123
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

[binary PDF bytes]
------api-boundary-123--
```

This example is a **structural illustration**; `[binary PDF bytes]` is an explanatory placeholder, not valid PDF file bytes, and a real body must use standard multipart boundaries and CRLF line endings. `boundary` is an essential parameter enabling the parser to split parts; do not manually hardcode a `multipart/form-data` header without a boundary if your HTTP library is already building the body and header for you.

Each part can carry its **own Content-Type**, independent of the outer `multipart/form-data` Content-Type.

### Binary Data

When an API accepts a PDF directly:

```http
POST /v1/documents HTTP/1.1
Content-Type: application/pdf
Accept: application/json

[PDF file bytes]
```

`application/pdf` is more specific than `application/octet-stream`. If an API accepts multiple file types, it must enforce a media type allowlist, inspect actual content, and apply safe storage rules; a client-declared header **is not trustworthy proof** of file type.

## 11. Distinguishing Content-Type from Content-Encoding and Accept-Encoding

These pairs of headers operate at two different layers:

| Header | Typical sender | What does it state? |
|---|---|---|
| **`Content-Type`** | Request or response | Media type of the representation, e.g., JSON/XML/PDF |
| **`Accept`** | Request | Media types the client is willing to receive in the response |
| **`Content-Encoding`** | Request or response | Which additional content coding was applied to the content, e.g., `gzip` |
| **`Accept-Encoding`** | Usually request | Which content codings the client can decode in the response, e.g., `gzip`, `br` |
| **`Content-Language`** | Request or response | Intended natural language of the content, when applicable |
| **`Accept-Language`** | Request | Natural languages preferred by the client |

Example of a response containing JSON compressed with gzip:

```http
GET /v1/reports/summary HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept, Accept-Encoding

[gzip-compressed JSON bytes]
```

**`Content-Type` remains `application/json`** because the representation after decoding the compression is JSON; `Content-Encoding: gzip` indicates that gzip decoding is needed to obtain the JSON content. Do not change it to `application/gzip` merely because JSON was compressed, unless the **exchanged resource itself** is a gzip file as an independent application format.

`Accept: application/json` **does not indicate** whether the client can decode gzip; that belongs to `Accept-Encoding`. Likewise, `Accept-Encoding: gzip` does not tell the server the client wants JSON instead of XML.

In modern HTTP, `Transfer-Encoding` plays a different role and **is not** a media type negotiation header. Do not confuse HTTP/1.1 chunked framing with representation compression.

## 12. Caching and Vary: Do Not Serve the Wrong Representation Variant

When the same URI can return JSON or XML, caches need to know **which request headers affect representation selection**.

Example with two clients:

```http
GET /v1/products/SKU-51 HTTP/1.1
Host: api.example.test
Accept: application/json
```

```http
GET /v1/products/SKU-51 HTTP/1.1
Host: api.example.test
Accept: application/xml
```

If the server actually negotiates via `Accept` and the response is cacheable, it should return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept

{"sku":"SKU-51","name":"Notebook"}
```

`Vary: Accept` tells caches that **the response content was selected based on the request's Accept header**, so the JSON copy cannot be served as a match for a request that only accepts XML. For compressed variants, `Vary: Accept-Encoding` may also be necessary.

### Points to Design Consistently

- If the server negotiates on `Accept`, CDN/gateway/cache configurations must support distinguishing the corresponding variants.
- `Vary` **does not** protect user-specific data on its own; personalized responses require appropriate caching policies, typically `private` or `no-store` depending on requirements.
- `ETag` must be meaningful for the specific representation and encoding variants; do not improperly reuse a strong ETag across different byte sequences.
- `304 Not Modified` is the result of a **conditional GET**, not a `406` or `415`. Caches must use the correct validator/variant.
- If an API always returns JSON, do not add `Vary: Accept` as decoration; it can degrade cache efficiency when no actual variants exist.

Performance optimization must account for JSON/XML serialization cost, compression, cache hit rate, streaming capability, payload size, and latency. Adding multiple format variants **can** increase caching, testing, and schema maintenance overhead.

## 13. Designing the Contract When Supporting Multiple Representations

Not every API needs multiple formats. Adding XML or CSV "just in case" can increase implementation and compatibility costs.

### Support Scope Must Be Published Per Operation

Example of a hypothetical contract:

| Endpoint | Supported request Content-Type | Success response Content-Type | Notes |
|---|---|---|---|
| `GET /v1/orders/{id}` | No request body | `application/json`, `application/xml` | Selected via `Accept` |
| `POST /v1/orders` | `application/json` | `application/json` | Create order; requesting only XML may return 406 |
| `POST /v1/files` | `multipart/form-data` | `application/json` | Requires valid boundary |
| `GET /v1/reports/{id}/file` | No request body | `text/csv`, `application/pdf` | Depends on the generated report format |
| `GET /v1/health` | No request body | `application/json` or empty body per status | Does not need to be multi-format |

**Do not infer** that because a server returns XML on a GET endpoint, it also accepts XML on POST, or that because CSV exists for report exports, every resource can be negotiated as CSV.

### Contract-First and OpenAPI

In OpenAPI, `requestBody.content` describes supported **request media types**; `responses[status].content` describes **response media types** per status. Abbreviated example:

```yaml
paths:
  /v1/orders:
    post:
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrderRequest'
      responses:
        '201':
          description: Order created
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '415':
          description: Unsupported request media type
        '406':
          description: No acceptable response representation
```

This example **only illustrates where media types are declared**; a production contract must also describe authorization, `Location` header, other statuses, error schemas, idempotency conditions, and all business-dependent behavior.

### Vendor Media Types and Versioning

A system might publish:

```http
Accept: application/vnd.example.order-v2+json
```

In that case, **the server and consumer must agree on the exact meaning of this media type**. Simply appending `+json` does not entitle callers to assume every schema is identical, nor do all clients/proxies automatically understand vendor versions.

Contracts can be versioned via URI (`/v2/...`), media types, or other mechanisms. What matters is not the form, but **compatibility with existing consumers**, policies for changing fields, enums, errors, and parallel support windows.

## 14. Security: Never Blindly Trust Headers and Prevent Content Sniffing

Clients supply `Content-Type` themselves, so servers **must not treat the header as proof that data is safe**. Common risks:

1. **Parser confusion:** server and proxy interpret `Content-Type` differently, leading to misparsing or bypassed validation. Maintain an allowlist and consistent rejection behavior.
2. **Spoofed file uploads:** a file containing scripts declared as `image/png`. Verify actual format, enforce size limits, never execute uploaded content, and scan when policy requires.
3. **Dangerous XML parsers:** when supporting XML, disable or restrict external entities/DTDs and bound parser resources to mitigate XXE and entity expansion.
4. **Browser content sniffing:** for content that should not have its media type guessed, consider `X-Content-Type-Options: nosniff` and accurate `Content-Type`, especially when serving files/assets.
5. **Unsafe format conversions:** XML/CSV/JSON have different escaping rules. If exporting CSV for spreadsheets, guard against malicious formulas (CSV injection) appropriate to the consumer context.
6. **Data leaks via cache variants:** isolate content by user/permissions and appropriate headers; `Vary: Accept` does not replace `Cache-Control`, auth, or access control.
7. **Parser denial of service:** limit body size, JSON/XML nesting depth, element counts, and processing time; do not enable every media type unless serving a verified need.

Security is tied to the **ingest–parse–validate–process–serialize** chain. If a server ignores `Content-Type` and tries parsing the body through multiple decoders sequentially, behavior becomes unpredictable and hard to monitor.

## 15. Testing and Diagnosing Content Negotiation Errors

A solid test suite must cover both request and response directions.

### Suggested Test Suite

| Test | Key request | Result to verify |
|---|---|---|
| JSON in, JSON out | `Content-Type: application/json`, `Accept: application/json` | Parsed/validated properly, response `Content-Type` matches |
| JSON in, XML out | `Content-Type: application/json`, `Accept: application/xml` | Works if endpoint supports it; otherwise handled per policy |
| Unsupported XML input | `Content-Type: application/xml` to JSON-only POST | `415` or published rejection behavior |
| Only unsupported response type accepted | `Accept: text/plain` on JSON-only GET | `406` if endpoint enforces strict negotiation |
| Missing Accept | GET without `Accept` | Selects contract default, without assuming HTTP defaults to JSON |
| q=0 rejects JSON | `Accept: application/json;q=0, */*;q=1` | Does not select JSON when honoring preferences |
| Wildcard vs specific q | `Accept: application/*;q=0.8, application/json;q=0.1` | JSON has effective q 0.1; verify other representation |
| Right Content-Type, broken body | JSON media type + unparseable JSON | Syntax error, not confused with 415 |
| Invalid schema | Valid JSON body with wrong field/type | Validation error, not confused with 406 |
| With gzip | `Accept-Encoding: gzip` | Accurate `Content-Encoding`, parser processes after decompression |
| Cached variants | GET JSON and GET XML on same URI | Proper `Vary`/cache key, never serves wrong format |
| Bodyless response | `204` response | Client does not attempt to parse JSON |

### Testing Examples with curl

```bash
# Client requests JSON
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/orders/ord_2048'

# Client requests XML
curl -i \
  -H 'Accept: application/xml' \
  'https://api.example.test/v1/orders/ord_2048'

# Send JSON to order creation endpoint
curl -i -X POST \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"customerId":"cus_17","items":[{"sku":"SKU-51","quantity":2}]}' \
  'https://api.example.test/v1/orders'
```

These commands use the illustrative domain `api.example.test`, not a live server. When testing a real API, use proper URLs, tokens, and test data; **never put keys or sensitive information in publicly shared logs or commands**.

### Diagnostic Logging

In gateways/servers, selectively log:

- HTTP method, route, and status code.
- Request `Content-Type`, `Accept`, and response `Content-Type`.
- Selected representation, unsupported media types, and counts of `406`/`415`.
- Correlation ID, parse/serialization time, and schema errors by category.

Do not log sensitive request bodies just to debug negotiation. On errors, responses should suggest supported formats within the level of detail permitted for disclosure.

## 16. Practice Exercises

Consider an illustrative API: `GET /v1/products/{id}` supports `application/json` and `application/xml` responses, defaulting to JSON; `POST /v1/orders` **only accepts JSON requests and only returns JSON responses**. Using these endpoints, answer each scenario.

**Question 1.** A client calls GET product with `Content-Type: application/json` and no `Accept`. Does this `Content-Type` header force the server to return JSON?

**Question 2.** A client calls GET product with `Accept: application/xml;q=0.8, application/json;q=0.5`. Without other constraints, what should the server pick?

**Question 3.** A client calls GET product with `Accept: application/json;q=0, */*;q=1`. Should the server pick JSON?

**Question 4.** A client POSTs an order with an XML body, `Content-Type: application/xml`, and `Accept: application/json`. Which error is appropriate?

**Question 5.** A client POSTs an order with a valid JSON body and `Accept: application/xml`. If the server must strictly honor `Accept`, what must the response negotiation outcome be? Should the order be created before detecting the mismatch?

**Question 6.** A client POSTs an order with `Content-Type: application/json` and body `{"items": [}`. Should `415` be returned because the request is broken?

**Question 7.** The server returns gzip-compressed JSON with `Content-Type: application/json` and `Content-Encoding: gzip`. What must the client do before parsing JSON?

**Question 8.** A CDN caches the JSON response of GET product. The next client only accepts XML, yet the CDN returns JSON. What is missing or misconfigured?

**Question 9.** A client sends `Accept: application/json;q=0.2, application/*;q=0.9`. If the server also supports XML, how should preferences be compared?

**Question 10.** A file containing HTML/script is uploaded with `Content-Type: image/png`. Can the server trust the header to treat the file as safe?

### Answers and Explanations

1. **No.** Request `Content-Type` describes the request body if present; a bodyless GET gives this header no meaning as a request for JSON output. When `Accept` is absent, the server selects its contract default (JSON in this example).
2. **XML**, because XML's effective `q` (0.8) is higher than JSON's (0.5), assuming both representations are supported and there are no other criteria.
3. **Do not select JSON** when honoring `Accept`: the specific `application/json` range with `q=0` excludes JSON; `*/*` does not override a specific rejection. XML can be selected.
4. **`415 Unsupported Media Type`**, because the POST endpoint only accepts JSON; `Accept: application/json` does not fix the XML input issue.
5. **`406 Not Acceptable`** under strict policy because the endpoint only returns JSON. Negotiation capability should be checked **before executing irreversible side effects**, or clear idempotency/result-lookup mechanisms must exist.
6. **No.** `Content-Type` specifies the right media type; syntactically invalid JSON is normally **`400 Bad Request`**, not 415.
7. **Decompress gzip first**, then parse the body indicated as JSON. `Accept-Encoding` and `Content-Encoding` are distinct from `Accept` and `Content-Type`.
8. Check **`Vary: Accept`**, the corresponding cache key/behavior, and variant distribution policy. If the response depends on `Accept`, the cache must not mistakenly serve the JSON variant to a request accepting only XML.
9. JSON has an **effective q of 0.2** from the specific range; XML can match `application/*;q=0.9`. If both are supported and no other conditions apply, **XML** is preferred.
10. **No.** The header is client-declared; media type allowlists, content inspection, storage controls, and preventing arbitrary file execution are required.

## 17. Checklist When Publishing a Data Representation Contract

- [ ] Each endpoint explicitly lists **accepted request media types** and **possible response media types**.
- [ ] Distinguish request `Content-Type`, request `Accept`, and response `Content-Type`.
- [ ] Do not send `Content-Type` on GET merely to request JSON.
- [ ] When responses have multiple types, define defaults, wildcards, `q`, and `406` policy.
- [ ] Use `415` for unsupported request media types/codings; keep it separate from `400`/`422` and `409`.
- [ ] Never let operations with side effects commit and then fail negotiation in a way that causes clients to create duplicates.
- [ ] Verify clients check response `Content-Type` before parsing, including error responses.
- [ ] Ensure JSON/XML/CSV/files have appropriate schemas, encodings, parsers, and data limits.
- [ ] Distinguish `Content-Type` from `Content-Encoding`, and `Accept` from `Accept-Encoding`.
- [ ] When caches serve negotiated variants, configure `Vary` and caching policies properly.
- [ ] Review upload security, XML parsers, content sniffing, and data exposure risks.
- [ ] Document media types per operation and per response status in OpenAPI.
- [ ] Include contract tests for `q=0`, wildcards, wrong media type, syntax errors, missing `Accept`, `204`, gzip, and caching.

**Conclusion:** `Content-Type` answers **"in what format is the data in this message represented?"**, while `Accept` answers **"which data formats is the client willing to receive from the server?"**. Good design handles both directions independently, negotiates clearly, properly separates `415` from `406`, and never conflates media types with schemas. Combined with validation, cache control, parser security, and compatibility testing, APIs communicate reliably even when consumers use different formats.
