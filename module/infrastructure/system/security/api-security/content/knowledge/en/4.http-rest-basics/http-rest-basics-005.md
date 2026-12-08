# Content-Type, Accept, and Content Negotiation

HTTP transfers data between client and server as messages. In REST APIs, data is commonly JSON, though it can also be XML, form data, plain text, images, or binary files. Two headers, `Content-Type` and `Accept`, allow both sides to agree on how data is interpreted: `Content-Type` describes the format of the body being sent; `Accept` lists the response formats the client can receive. The process by which the server selects an appropriate representation is called *content negotiation*.

While this is fundamental protocol knowledge, it directly impacts API security. Choosing the wrong parser can cause the server to interpret data unexpectedly; overly permissive parsers can accept out-of-contract payloads; and responses with incorrect media types can cause clients or browsers to handle content in dangerous ways. Every endpoint must explicitly define accepted input formats, supported output formats, how unsupported formats are handled, and parsing resource limits.

## 1. Representations and Media Types in HTTP

HTTP distinguishes between a resource and its representation. A resource `/users/42` can be represented as JSON, XML, or another format. Different representations may carry the same business data while differing in structure, encoding, or level of detail.

A **media type** identifies the data type and format of a representation. Its general syntax is:

```text
type/subtype; parameter=value
```

Examples:

```http
Content-Type: text/plain; charset=utf-8
Content-Type: application/json
Content-Type: application/problem+json
Content-Type: application/xml
Content-Type: multipart/form-data; boundary=----FormBoundary7MA4YWxk
```

- `type` is the top-level group, such as `application`, `text`, `image`, `audio`, `video`, or `multipart`.
- `subtype` specifies the exact format, such as `json`, `xml`, `plain`, `jpeg`, or `form-data`.
- `parameter` provides additional attributes for the media type. `charset` is common for text; `boundary` delimits parts in multipart messages.

For JSON exchanged between open systems, the encoding must be UTF-8. The `application/json` media type does not define a `charset` parameter for selecting encoding; therefore, use `Content-Type: application/json` and standardize on UTF-8 per the JSON specification instead of relying on `charset` to switch decoders.

Common media types in APIs:

| Media Type | Common Meaning | Example Usage |
|---|---|---|
| `application/json` | JSON data | Typical API requests and responses |
| `application/problem+json` | Error payload per Problem Details in JSON | Structured HTTP error descriptions |
| `application/xml` | XML data | Integrations with XML-based systems |
| `application/x-www-form-urlencoded` | Form fields encoded as key-value pairs | Login forms or simple HTML forms |
| `multipart/form-data` | Multi-part body where each part has its own headers | Uploading files alongside metadata |
| `text/plain` | Plain text | Webhooks or endpoints accepting raw text |
| `application/octet-stream` | Raw byte stream with no application-specific format | Binary file uploads/downloads |
| `image/png` | PNG image | Endpoints serving or accepting images |

Structured syntax suffixes such as `+json` indicate a format built on JSON syntax. For example, `application/problem+json` is a distinct media type whose content uses JSON syntax. The server should still allowlist the exact media types supported by each endpoint rather than assuming every value ending in `+json` shares the same schema or business semantics.

Media type names are case-insensitive under HTTP rules, though lowercase should be used consistently. Comparisons must handle tokens and parameters properly rather than using naive string matching like `contains("json")`.

## 2. Content-Type: In What Format Is the Body Sent?

`Content-Type` describes the media type of the message body. When a client sends JSON, it declares:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "productId": "P-100",
  "quantity": 2
}
```

The server reads this header to select the corresponding decoder/parser, then validates structure and data against the endpoint contract. This header does not prove the payload is safe, valid, or trustworthy. A client can declare `application/json` while sending XML, arbitrary text, or binary bytes. The server must inspect the actual content with the appropriate parser and reject malformed payloads.

### 2.1. Content-Type in Requests and Responses

This header can appear in both requests and responses:

```http
HTTP/1.1 201 Created
Location: /api/orders/ORD-9001
Content-Type: application/json

{
  "id": "ORD-9001",
  "status": "CREATED"
}
```

In a request, `Content-Type` tells the server how to parse the body. In a response, it tells the client how to interpret the returned body. Both sides do not have to use the same media type: a client can send JSON while requesting XML in return if the endpoint supports both.

### 2.2. Content-Type Is Not Content-Encoding

`Content-Type` describes the data format after content coding is decoded. `Content-Encoding` describes how the body is encoded or transformed at the transport/representation layer, typically for compression.

Example of a response whose JSON body is gzip-compressed:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<gzip-compressed bytes>
```

After decompression, the client obtains JSON. `application/gzip` means something different: the representation itself is a gzip archive file. Do not confuse the two cases.

`Accept-Encoding` is likewise a separate header for the client to state which content codings it accepts. Therefore:

- `Content-Type`: Is the data JSON, XML, an image, or another format?
- `Content-Encoding`: How is the payload compressed or encoded for transfer?
- `Accept-Encoding`: Which content codings does the client accept?

Size limits must be applied appropriately to both compressed and decompressed data. If you only limit compressed byte count, a payload can expand to huge sizes and exhaust memory or CPU.

### 2.3. When Does the Server Return 415 Unsupported Media Type?

The server typically returns `415 Unsupported Media Type` when the request body format or content coding is not supported by the endpoint. For example, an endpoint only accepts JSON, but the client sends XML:

```http
POST /api/orders HTTP/1.1
Content-Type: application/xml

<order><quantity>2</quantity></order>
```

The response can be:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "This endpoint only supports application/json."
}
```

`415` indicates an unacceptable request format, not a business error inside the JSON. Distinguish it from:

- `400 Bad Request`: HTTP syntax or request content cannot be parsed per the contract, such as malformed JSON.
- `413 Content Too Large`: body exceeds size limits.
- `422 Unprocessable Content`: syntactically valid content in a supported media type that fails semantic/validation rules per the API convention.

An API may adopt different error conventions in certain cases, but it must remain consistent and clearly documented.

## 3. Accept: Which Representation Does the Client Want?

`Accept` is a request header indicating which media types the client wants in the response. Example:

```http
GET /api/reports/2026 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The client prefers a JSON response. If the API supports both JSON and XML, the server can select JSON. Clients can list multiple options:

```http
Accept: application/json, application/xml;q=0.8, text/plain;q=0.5
```

In this example, the client prefers JSON, accepts XML at a lower preference, and can accept plain text at an even lower preference.

### 3.1. Wildcards and Quality Values

`Accept` supports wildcards:

| Value | Meaning |
|---|---|
| `application/json` | Accepts JSON under the application group |
| `application/*` | Accepts subtypes under the application group |
| `*/*` | Accepts any media type |

The `q` (quality value) parameter expresses preference weight, ranging from `0` to `1`. The default value is `1` if omitted. `q=0` means the client does not accept that option.

```http
Accept: application/json;q=1.0, application/xml;q=0.7, text/csv;q=0
```

The server must also account for media range specificity. A specific media type normally takes precedence over a wildcard covering it. Example:

```http
Accept: application/*;q=0.8, application/json;q=0.5
```

JSON matches both ranges; the more specific range `application/json` determines the acceptability for JSON. When implementing selection logic, follow HTTP matching and precedence rules rather than simply picking the highest `q` value across any string containing `json`.

If a request omits `Accept`, the server can typically choose the endpoint's default supported representation. If `Accept: */*`, the client places no media type restriction at this layer. That does not obligate the server to return every format; the server still picks from its implemented and permitted list.

### 3.2. When Does the Server Return 406 Not Acceptable?

If the client only accepts media types the endpoint cannot produce, the server may return `406 Not Acceptable`.

```http
GET /api/orders/ORD-9001 HTTP/1.1
Accept: application/xml
```

If the endpoint only supports JSON:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/not-acceptable",
  "title": "Not Acceptable",
  "status": 406,
  "detail": "This endpoint only returns application/json."
}
```

Under HTTP, a server may choose a default representation instead of returning `406` in some designs. Therefore, the API must publish a clear policy: always return JSON, negotiate via `Accept`, or return `406` when no match exists. Regardless of the policy chosen, never silently return an XML/HTML body when the client only accepts JSON without a documented compatibility contract.

### 3.3. Accept-Language and Accept-Encoding

Content negotiation can operate across multiple dimensions, not just media type:

- `Accept-Language` specifies preferred content languages, such as `vi`, `en`, or `en-US`.
- `Accept-Encoding` specifies accepted content codings, such as `gzip` or `br`.
- `Accept` specifies accepted media types, such as JSON or XML.

These headers serve different purposes and do not replace one another. If a response varies by a request header, caches may need corresponding `Vary` headers to avoid serving the wrong representation to another client.

## 4. How Does Content Negotiation Work?

An endpoint may support multiple representations. Upon receiving a request, the server must determine whether a request body is allowed and then select a response format matching both server capabilities and client preferences.

```mermaid
flowchart TD
    A[Receive HTTP request] --> B{Does endpoint accept a body?}
    B -->|Yes| C[Read Content-Type and Content-Encoding]
    C --> D{Media type and coding supported?}
    D -->|No| E[415 Unsupported Media Type]
    D -->|Yes| F[Decode and parse with selected parser]
    F --> G{Valid syntax and within limits?}
    G -->|No| H[400 or 413]
    G -->|Yes| I[Validate and execute business logic]
    B -->|No| I
    I --> J[List supported response representations]
    J --> K[Read Accept and select representation]
    K --> L{Compatible choice found?}
    L -->|No| M[406 or published default policy]
    L -->|Yes| N[Serialize response]
    N --> O[Set appropriate Content-Type and Vary]
    O --> P[Return HTTP response]
```

A practical selection pipeline should include these steps:

1. Determine whether the endpoint accepts a body and which media types are allowed.
2. Check `Content-Type` and `Content-Encoding` before parsing; reject unsupported types.
3. Decode/parse using the configured parser while enforcing byte, time, depth, and structural size limits.
4. Validate schema and business rules; do not treat successful parsing as valid data.
5. Determine the list of response representations the endpoint can produce.
6. Parse `Accept` and select a representation per policy, covering wildcards, quality values, and missing headers.
7. Serialize the response, set the exact `Content-Type`, and add `Vary` if the content varies based on negotiation headers.

Media type selection must rely on an endpoint allowlist. Never dynamically load classes or pick arbitrary parsers simply because the client sent an unexpected media type string.

## 5. End-to-End Request/Response Examples

Suppose an order-creation API accepts JSON and can return either JSON or XML.

The client sends JSON and prefers JSON:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json, application/xml;q=0.8

{
  "productId": "P-100",
  "quantity": 2
}
```

The server confirms the request media type is JSON, parses, and validates the payload. After processing, it selects JSON:

```http
HTTP/1.1 201 Created
Location: /api/orders/ORD-9001
Content-Type: application/json
Vary: Accept

{
  "id": "ORD-9001",
  "productId": "P-100",
  "quantity": 2,
  "status": "CREATED"
}
```

If the same request is sent with `Accept: application/xml`, the server can return XML if supported by the endpoint:

```http
HTTP/1.1 201 Created
Location: /api/orders/ORD-9001
Content-Type: application/xml; charset=utf-8
Vary: Accept

<order>
  <id>ORD-9001</id>
  <productId>P-100</productId>
  <quantity>2</quantity>
  <status>CREATED</status>
</order>
```

If a request sends `Content-Type: text/plain`, the server must not try to guess whether the body is JSON and switch parsers automatically. If the contract only accepts JSON, return `415`. If the client requests `Accept: image/png` while the endpoint only returns JSON/XML, apply the published `406` policy.

You can test quickly with curl:

```bash
# Send JSON and request JSON
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"productId":"P-100","quantity":2}'

# Send JSON but request XML
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/xml' \
  --data '{"productId":"P-100","quantity":2}'

# Send an unsupported media type
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: text/plain' \
  -H 'Accept: application/json' \
  --data 'hello'
```

## 6. Implementation with Spring MVC

Spring MVC lets you declare accepted request media types using `consumes` and produced response media types using `produces`. Message converters read and write bodies according to the configured data types.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse created = orderService.create(request);
        return ResponseEntity
                .created(URI.create("/api/orders/" + created.id()))
                .contentType(MediaType.APPLICATION_JSON)
                .body(created);
    }
}
```

In this example:

- `consumes` restricts the request body to `application/json`; mismatched media types typically yield `415`.
- `produces` describes the response representation created by the endpoint; if `Accept` is incompatible, the framework can return `406`.
- `@RequestBody` instructs a message converter to read the body.
- `@Valid` runs bean validation after successful parsing; validation failures should map consistently to error responses.
- Response `Content-Type` is set explicitly so the client knows the representation.

The input DTO should reflect the exact contract and enforce validation:

```java
public record CreateOrderRequest(
        @NotBlank
        @Size(max = 40)
        String productId,

        @NotNull
        @Min(1)
        @Max(100)
        Integer quantity) {
}
```

Do not use persistence entities directly as request DTOs. DTOs restrict writable fields, reduce mass assignment risk, and decouple the HTTP contract from internal data models.

If multiple response media types must be supported, list them in `produces` and register the corresponding converters/serializers:

```java
@GetMapping(
        value = "/{id}",
        produces = {
                MediaType.APPLICATION_JSON_VALUE,
                MediaType.APPLICATION_XML_VALUE
        })
OrderResponse getById(@PathVariable UUID id) {
    return orderService.getById(id);
}
```

Only declare XML if the application has configured a secure XML converter and genuinely needs to support that format. Declaring `produces` does not automatically ensure every serializer is secure or that both representations expose equivalent schemas.

### 6.1. Consistent Error Handling

`@RestControllerAdvice` can be used to map parsing, validation, and business errors to Problem Details. Illustrative example:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "Request body failed validation rules.");
        problem.setTitle("Unprocessable Content");

        return ResponseEntity
                .status(HttpStatus.UNPROCESSABLE_ENTITY)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
```

This example only shows validation error mapping; message converter read errors, unsupported media types, oversized bodies, and business errors must also be handled according to your Spring version. Never return stack traces, internal class names, SQL queries, or secrets in Problem Details.

## 7. Security Risks Related to Media Types and Parsers

Client-supplied `Content-Type` is untrusted input. If the server blindly trusts the header or enables too many formats, attackers can exploit discrepancies between parsers, validators, gateways, and applications to inject unexpected data into the system.

### 7.1. Content-Type Spoofing and Parser Confusion

A client might send a non-JSON body while declaring `application/json`, or declare a valid media type containing malformed structure. The server must apply the matching parser, restrict allowed formats, and reject payloads that fail parsing. Never try multiple parsers sequentially until one accepts the payload; doing so makes the contract ambiguous and expands the attack surface.

If an API gateway, WAF, and application interpret headers or bodies differently, one layer may inspect content differently from the layer executing it. Standardize media type rules across gateway and application, reject ambiguous or malformed headers, and test traffic through the full proxy chain. Request smuggling primarily involves disagreements over framing such as `Content-Length` and `Transfer-Encoding`; do not conflate it with `Content-Type` bugs, though parser discrepancies across tiers must always be tested.

### 7.2. XML and XXE

If an endpoint supports XML, the parser must be configured securely. XML External Entity (XXE) flaws can allow parsers to read local files or access network resources via external entities when unnecessary features are left enabled.

For XML that does not require DTDs or external entities, disable DTDs, external general entities, external parameter entities, and external schema access, and enable secure processing modes in the library. Do not rely solely on blocking the string `DOCTYPE` at the application layer. Verify the actual configuration of the XML parser and converter in use.

### 7.3. JSON Deserialization and Out-of-Contract Data

While JSON lacks external entities like XML, deserialization still carries risks:

- Enabling overly broad polymorphic/default typing can allow payloads to control which classes are instantiated.
- Deeply nested JSON, huge arrays, or extremely long strings can exhaust CPU or memory.
- Extra fields or sensitive properties outside the DTO can bind into entities if configured too permissively.
- Different parsers may handle duplicate keys differently, creating inconsistent interpretations across gateway, validator, and application.

Bind only to DTOs with field allowlists, avoid unnecessary polymorphic deserialization, enforce depth and size bounds, and explicitly define how unknown fields or duplicate keys are handled. Never let clients directly send `role`, `ownerId`, `tenantId`, `approved`, `price`, or internal attributes if they lack permission to modify them.

### 7.4. Multipart Uploads and Spoofed Files

`multipart/form-data` is commonly used to upload files alongside metadata. Each part can carry `Content-Disposition` and `Content-Type`, but these client-provided values do not prove the true file type.

Example:

```http
POST /api/documents HTTP/1.1
Content-Type: multipart/form-data; boundary=----UploadBoundary

------UploadBoundary
Content-Disposition: form-data; name="description"

October invoice
------UploadBoundary
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf

<file bytes>
------UploadBoundary--
```

The server must:

- Allowlist file types and upload purposes; validate magic bytes/signatures and file structure using appropriate libraries rather than trusting extensions or part `Content-Type`.
- Limit total request size, per-part size, part count, upload duration, and storage quota.
- Rename files server-side, sanitize names, prevent path traversal, and store files outside the web root or in object storage with isolated access controls.
- Scan for malware or process files in an isolated sandbox if business requirements demand it.
- Never serve user-uploaded files from a trusted origin with arbitrary MIME types. On download, set accurate `Content-Type`, safe `Content-Disposition`, and `X-Content-Type-Options: nosniff`.

Do not split multipart bodies manually by searching for boundary strings; use an updated HTTP/framework library configured with proper bounds.

### 7.5. MIME Sniffing and Incorrect Response Content-Type

Some clients or browsers attempt to guess content types by inspecting bytes rather than strictly trusting headers. MIME sniffing can cause content to be interpreted as HTML/script even when the server intended it as plain text or a file download.

The server must set an accurate `Content-Type` on every response. For content that browsers must not guess—especially uploaded files or user-controlled data—consider `X-Content-Type-Options: nosniff`, `Content-Disposition: attachment`, and isolating user content on a separate origin. The `nosniff` header is a browser defense layer and does not replace file validation or output encoding.

### 7.6. Content-Encoding and Decompression Bombs

If an API accepts `gzip` or other codings, a tiny compressed body can expand into massive amounts of data upon decompression. Enforce limits on decompressed size, compression ratio, processing time, and nested decompression layers. Only support content codings that are genuinely needed; reject unsupported codings with an appropriate error response. Avoid recursive or unbounded automatic decompression.

### 7.7. Accept Is Not an Authorization Mechanism

`Accept` only describes the representation the client wants to receive. Never treat `Accept: application/admin+json` or any custom media type as proof that the caller is an administrator. Attackers can set this header arbitrarily. Access permissions must be based on the authenticated principal and endpoint/object policies.

Similarly, do not rely on `Content-Type` to decide whether a user is allowed to submit a given type of data. The header only selects the parser; authorization must be checked independently.

## 8. Content Negotiation, Caching, and Consistency

If the server returns JSON when a client sends `Accept: application/json` and XML when a client sends `Accept: application/xml`, the same URL has multiple representations. Intermediate caches need to know which headers cause the response to vary.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: public, max-age=60
```

`Vary: Accept` tells caches that the representation may differ depending on the `Accept` header. If the content also varies by `Accept-Language` or `Accept-Encoding`, declare the corresponding dimensions as well, for example:

```http
Vary: Accept, Accept-Language, Accept-Encoding
```

Omitting `Vary` can cause a cache to serve a JSON response to a client requesting XML, or serve one user's language content to another user. In worse cases, an incomplete cache key combined with sensitive responses can leak data across clients. Verify CDN/cache/API gateway configurations and avoid caching private responses unless an appropriate policy is in place.

Do not echo the raw `Accept` header into responses or use unnormalized header strings as arbitrary cache keys. Let the framework or cache handle this according to proven HTTP rules; if implementing custom logic, canonicalize and test variations in whitespace, ordering, wildcards, and q-values.

## 9. Endpoint Design Conventions

Every endpoint should clearly specify:

| Property | Questions to Answer |
|---|---|
| Request media type | Does the endpoint accept `application/json`, XML, multipart, or something else? |
| Request content coding | Are gzip or other codings supported? What are the decompression limits? |
| Response media type | Does the endpoint return JSON, XML, a file, or multiple representations? |
| Negotiation policy | If `Accept` is missing, is there a default? If incompatible, does it return `406` or a default representation? |
| Validation | Which schema, field allowlist, encoding, nesting depth, and size limits apply? |
| Authorization | Who may call the endpoint and which objects/tenants may they access? |
| Error format | What consistent structure is used for `400`, `406`, `413`, `415`, and `422` errors? |
| Cache | Should responses be cached? Which headers must appear in `Vary`? |
| Logging | Are credentials, cookies, and sensitive data scrubbed from logs and traces? |

Practical guidelines:

1. Only support media types with a clear business need; each extra format increases testing cost and parser attack surface.
2. Explicitly declare `consumes` and `produces` in your framework rather than letting every endpoint accept or return everything.
3. Use DTOs and schema validation; bound fields, lengths, element counts, nesting depth, and body size.
4. Parse using consistent rules across gateway and application; reject duplicate or ambiguous headers per stack policy.
5. Return accurate `Content-Type` headers; use Problem Details or a unified error format.
6. Never use media types, `Accept`, or filenames in place of authentication/authorization.
7. Add `Vary` whenever representations depend on request headers; test caches across multiple clients, languages, and formats.
8. Monitor rates of `400`, `406`, `413`, `415`, body sizes, parse durations, and parser errors to detect abuse.

## 10. Testing Content-Type, Accept, and Parsers

Testing must verify not only properly formatted responses, but also that the server rejects disallowed inputs and enforces resource bounds.

| Category | Test Request/Condition | Expected Result |
|---|---|---|
| Valid Content-Type | Send schema-valid JSON with `application/json` | Parsed and processed successfully |
| Unsupported Content-Type | Send XML or `text/plain` to a JSON-only endpoint | `415`, no parser guessing |
| Missing header | Send a body to an endpoint requiring a media type without `Content-Type` | Rejected per published contract |
| Malformed body | Declare JSON but send broken JSON | `400`, no stack trace leaked |
| Specific Accept | Send `Accept: application/json` | Returns JSON with exact `Content-Type` |
| Wildcard Accept | Send `Accept: application/*` or `*/*` | Selects a server-supported representation per policy |
| Quality values | Send multiple media ranges with different q-values | Selects according to precedence and quality |
| Incompatible Accept | Accept only media types unsupported by the endpoint | `406` or published default behavior |
| Out-of-schema fields | Send `role`, `tenantId`, or disallowed internal fields | Not bound or updated improperly |
| Deep/oversized JSON | Send nested objects or arrays exceeding limits | Controlled rejection, no resource exhaustion |
| Malicious XML | Send XXE/DTD probe payloads | External entities are not resolved |
| Spoofed multipart | Change extension and part `Content-Type` while keeping mismatched bytes | Server detects mismatch or quarantines file |
| Excessive compression | Small gzip body expanding beyond limits | Rejected before exhausting memory/CPU |
| Cache variation | Same URL, varying `Accept` or `Accept-Language` | Cache does not serve mismatched representation/language |
| Response MIME | Inspect response headers and file downloads | Accurate `Content-Type`, with `nosniff` where appropriate |

Example curl tests for `415` and `406`:

```bash
# Expect 415 if the endpoint only accepts JSON
curl -i https://api.example.test/api/orders \
  -H 'Content-Type: text/plain' \
  -H 'Accept: application/json' \
  --data 'not-json'

# Expect 406 if the endpoint only returns JSON
curl -i https://api.example.test/api/orders/ORD-9001 \
  -H 'Accept: application/xml'
```

In integration tests, route requests through the same API gateway, reverse proxy, and caches used in production. Verify both the request headers arriving at the application and the final response delivered to the client, as intermediary layers may modify or strip headers.

## 11. Pre-Release Quick Checklist

- [ ] Endpoint explicitly lists supported request and response media types.
- [ ] `Content-Type` and `Content-Encoding` are validated before parsing.
- [ ] Parsers are selected from an allowlist, never via content sniffing or client-supplied class names.
- [ ] Bodies enforce limits on size, parse time, nesting depth, and element counts.
- [ ] DTOs and schema validation restrict readable/writable fields; sensitive entities are never bound directly.
- [ ] XML, JSON, multipart, and content codings are configured to meet each parser's security requirements.
- [ ] Responses always set the proper `Content-Type`; user-supplied files are served under safe policies.
- [ ] `Accept` is handled per published policy and never used to grant privileges.
- [ ] `406`, `415`, `413`, and parse/validation errors return consistent responses without leaking internal details.
- [ ] Caches declare accurate `Vary` headers matching every header that alters the representation.
- [ ] Logs and traces omit credentials or sensitive bodies; parser errors and resource abuse are monitored.
- [ ] Negative cases are tested through the full proxy chain.

`Content-Type` tells the server how a body must be parsed; `Accept` tells the server which response representation the client can handle; content negotiation connects both decisions in an HTTP exchange. In a secure API, media type contracts must be explicit, parsers must be bounded and securely configured, data must pass validation, responses must carry accurate MIME types, and authorization and resource limits must always be enforced independently of content-negotiation headers.
