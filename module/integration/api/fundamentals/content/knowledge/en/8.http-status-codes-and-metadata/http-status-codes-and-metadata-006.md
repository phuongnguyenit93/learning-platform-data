# Distinguishing 400, 415, and 422 by Format, Content Type, and Validity

## 1. Three similar-looking requests failing at three different layers

Suppose a partner system calls **POST /v1/orders** to create an order. The API specifies that the request body must be **JSON**, with **externalOrderId** as a non-empty string and **quantity** as an integer greater than or equal to 1.

Three illustrative cases:

**Case A — Syntactically broken JSON:**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"P-42","quantity":1,}
~~~

The trailing comma before the closing brace makes the content **invalid JSON**. A typically appropriate response: **400 Bad Request**.

**Case B — Body looks like JSON, but declares a different content type:**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"externalOrderId":"P-42","quantity":1}
~~~

If the endpoint accepts only **application/json** and does not support **text/plain** for this request, an appropriate response is **415 Unsupported Media Type**. A body that “looks like JSON” does not automatically change Content-Type to JSON.

**Case C — Valid JSON syntax and supported media type, but violates data rules:**

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"P-42","quantity":0}
~~~

The JSON is valid and the format is supported, but **quantity = 0** violates the endpoint's business constraint. The API can return **422 Unprocessable Content** to distinguish this from syntax errors. **400** may also be used for validation errors if the service contract standardizes on it.

| Request | Failing layer | Commonly chosen response | Remediation |
| --- | --- | --- | --- |
| A: Malformed JSON structure | **Message syntax** | **400** | Fix JSON and resend |
| B: Unsupported Content-Type | **Declared/supported content type** | **415** | Send an accepted media type |
| C: Valid JSON with invalid quantity | **Content semantics/constraints** | **422** or **400** per contract | Fix the quantity value |

This is the topic of this lesson in the **HTTP Status Codes and Response Metadata** chapter of **INTEGRATION_API_FUNDAMENTALS**. When an API serves as a **contract between systems**, distinguishing format errors, media type errors, and validity errors helps clients fix the right issue, avoid futile retries, emit meaningful logs, and maintain compatibility as the API evolves.

**Learning objectives:** accurately identify the three error layers; inspect HTTP requests/responses and related metadata; design a consistent error contract; experiment with curl; evaluate security, reliability, and edge cases.

> **Core principle:** 400, 415, and 422 are not three severity levels. They describe **different rejection causes**. There is no mandatory rule forcing every API to use 422 for all validation errors; what matters is fitting semantics, a consistent contract, and guiding the client to the right fix.

## 2. Foundational HTTP meaning of each status

### 2.1. 400 Bad Request

**400** means the server cannot or will not process the request due to something perceived to be a client error, such as malformed request syntax, invalid framing, or deceptive routing. It is a fairly **broad** code.

In JSON APIs, 400 is commonly used when:

- The body is declared as JSON yet **fails JSON parsing**.
- A query parameter has invalid syntax.
- A header required by the operation is malformed per application contract.
- The URI/request target or request structure violates rules enforced by the server.
- Data violates the schema and **the API deliberately standardizes all validation errors as 400**.

Because of its broad scope, an API returning 400 needs a **machine-readable error code** to distinguish syntax errors from validation and other errors. Returning only “Bad Request” leaves integrators unsure what to fix.

### 2.2. 415 Unsupported Media Type

**415** indicates the origin server refuses to service the request because the payload is in a format **not supported** by the target resource. The issue may involve **Content-Type** or **Content-Encoding**, or detecting that the actual content format is unsupported per server processing rules.

For instance, an endpoint accepts only **application/json**, yet the client sends:

~~~http
Content-Type: application/xml
~~~

or:

~~~http
Content-Type: text/plain
~~~

The API has grounds to return **415** before attempting to interpret the body against a JSON schema.

Another case: the body carries **Content-Encoding: br** while the service does not support decoding Brotli requests. The server can return 415 per unsupported content coding rules. Do not tie 415 solely to the Content-Type string.

### 2.3. 422 Unprocessable Content

**422** is used when the server understands the content type and the request content syntax is correct, yet it **cannot process the instructions contained within that content**. Examples:

- JSON has valid basic types/structure, yet **quantity = -3** in an order request.
- End date precedes start date in a report export request.
- Body includes a field failing a published enum or value bound.
- A payload business rule is violated despite valid syntax.

422 was previously associated mostly with WebDAV; its name **Unprocessable Content** and semantics are now defined in **RFC 9110**. Avoid explaining 422 solely as “JSON failed schema”, since it encompasses broader semantic rules, and its boundary with 400/409 also depends on endpoint policy.

### 2.4. Summary decision table

| Question | If the answer is “no” | Commonly used code |
| --- | --- | --- |
| Does the HTTP request have acceptable syntax/framing? | The request itself is malformed | **400**, or another detailed code |
| Is the body's media type/coding supported by the endpoint? | Cannot/will not process this content format | **415** |
| Does the body match the syntax of the supported format? | Unparseable JSON/XML | **400** |
| Are the instructions/data inside the body valid for processing? | Invalid value domain or content rules | **422** or **400** per contract |
| Is the data valid yet conflicts with the resource's current state? | Conflict exists | Consider **409** or another suitable code |
| Is the request valid yet the caller lacks permissions? | No | **401/403** depending on conditions |

**There is no universal mandatory ordering** across all checks. A gateway might return 401 or 413 before the application inspects media type. If a request has both a wrong Content-Type and invalid JSON, the actual response depends on which layer detects the issue first and the published policy. You cannot demand that every server “must always return 415 before 400” across all implementations.

## 3. Before picking a status: inspect the request metadata

To classify accurately, examine **what the client actually sent**, not just a prettified JSON snippet in logs.

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Encoding: gzip
Content-Length: 128

[gzip-compressed bytes]
~~~

Separate these components:

| Component | Question | Related errors |
| --- | --- | --- |
| **Method and target** | Was the right operation/resource called? | 400, 404, 405, and others |
| **Content-Type** | Is the body declared as JSON, XML, form, or multipart? | **415** if format unsupported |
| **Content-Encoding** | Is the body encoded with gzip/br/other? | **415** if coding unsupported |
| **Content-Length / framing** | How is the message body delimited in bytes? | **400** or other HTTP-layer error if framing invalid |
| **Accept** | Which response media types does the client accept? | Usually **406**, not 415 |
| **Authorization** | Is the caller authenticated and authorized? | **401/403** or corresponding security error |
| **Actual body** | Can it decode and parse, and does data satisfy schema/semantics? | **400** or **422** depending on scenario |

**Content-Type describes the body being sent**, whereas **Accept describes the response type the client wants to receive**. These are two opposite directions of the exchange. Confusing these two headers is a common cause of misdiagnosing 406/415.

### 3.1. Content-Type is not a file extension

A text body starting with a curly brace does not inherently carry the JSON media type. The server inspects **Content-Type** and the target resource policy. Some servers might sniff bytes or accept requests missing the header, but **clients must never rely on server guesswork**.

Example:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: text/plain

{"externalOrderId":"P-42","quantity":1}
~~~

If the API supports **text/plain** and defines how to process text, it may accept it. If the API supports only **application/json**, it may return 415. **The status depends on the formats the resource actually supports**, not the shape of data visible to a developer.

### 3.2. Media types consist of type, subtype, and parameters

A Content-Type header can contain a media type and parameters, such as:

~~~http
Content-Type: application/json
~~~

~~~http
Content-Type: application/json; charset=utf-8
~~~

~~~http
Content-Type: application/vnd.example.order+json
~~~

**application/json** is standard for JSON. For inter-system JSON exchange, **UTF-8** is the universal compatibility choice and encoding rules must be respected. The **charset** parameter is not defined to alter semantics for **application/json** in RFC 8259; clients and servers should not invent custom charset rules that break interoperability.

**application/vnd.example.order+json** has the structured syntax suffix **+json**, yet that does not compel every `application/json` endpoint to accept arbitrary vendor media types. Parties must publish supported Content-Types. Likewise, a syntactically valid Content-Type still triggers 415 if it is outside that supported set.

### 3.3. Content-Encoding differs from Content-Type

~~~http
Content-Type: application/json
Content-Encoding: gzip
~~~

This means the representation is JSON, but its payload is gzip-compressed for transfer/submission. The server must support the content coding and decompress properly before parsing JSON.

- **Supported Content-Type, unsupported Content-Encoding:** may return **415**.
- **Supported Content-Encoding, corrupted gzip bytes:** a data decoding error; many APIs choose **400**, though the exact code must be specified by contract.
- **Decompresses to syntactically broken JSON:** typically **400**.
- **Decompresses to valid JSON with invalid business data:** consider **422** or **400** per contract.

HTTP/1.1 **Transfer-Encoding** and **Content-Encoding** are not synonymous. Transfer coding serves framing/transport; content coding applies to the representation content.

## 4. Multi-layer validation model: from bytes to business rules

A helpful analytical breakdown separates five layers:

~~~mermaid
flowchart TD
    A["HTTP request reaches server"] --> B{"Request syntax / framing acceptable?"}
    B -->|No| E400["400 or appropriate HTTP error"]
    B -->|Yes| C{"Media type and content coding supported?"}
    C -->|No| E415["415 Unsupported Media Type"]
    C -->|Yes| D{"Decodes and parses format cleanly?"}
    D -->|No| F400["Typically 400 Bad Request"]
    D -->|Yes| E{"Schema / instructions in body valid?"}
    E -->|No| E422["422 or 400 per contract"]
    E -->|Yes| F["Check permissions, resource conflicts, and execute logic"]
    F --> G["2xx or other appropriate status"]
~~~

This is a **conceptual model**, not a mandate that every middleware stack execute strictly in this sequence. Authentication, quota checks, body size limits, routing, or infrastructure protections may run before parsing and return 401, 403, 413, 429, etc. Statuses 400/415/422 classify specific rejection types rather than replacing all HTTP status codes.

### 4.1. Three layers of content validation

**Layer 1 — Identify media type/coding:**

The server inspects Content-Type and Content-Encoding to decide if it can handle the declared format. If not, **415** typically describes the issue.

**Layer 2 — Parse the representation:**

The parser reads the supported JSON/XML/multipart input and checks syntax. Trailing commas, missing quotes, unclosed strings, etc., in JSON typically yield **400**. This fails before a valid data object exists to apply business rules against.

**Layer 3 — Evaluate data and instructions:**

JSON parsed cleanly, yet a required field is missing, a field has the wrong type, quantity is out of range, data violates semantic bounds, or business rules fail. This can be classified as **422**. If the contract standardizes all validation into **400**, 400 with specific error codes in the body may also be used.

### 4.2. Distinguish three meanings of “wrong format”

The phrase “wrong format” can point to several distinct causes:

| Issue reporter says | Clarifying question | Appropriate classification |
| --- | --- | --- |
| “Wrong format” because XML was sent to a JSON API | Does the endpoint accept **application/xml**? | Typically **415** |
| “Wrong format” because JSON had a trailing comma | Can the parser read the JSON? | Typically **400** |
| “Wrong format” because date is **27-11-2026** instead of ISO 8601 | Is this a valid JSON string failing schema format? | Typically **422**, or **400** per contract |
| “Wrong format” because Content-Encoding declares gzip when server lacks support | Is this coding supported? | Typically **415** |
| “Wrong format” because body exceeds byte limit | Did it exceed maximum body size? | Typically **413**, not 422 |

Do not pick a status code merely from the word “format” in an internal message. Identify **which layer failed**.

## 5. 400: request syntax and unparseable representations

### 5.1. Syntactically invalid JSON

Request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"externalOrderId":"P-42","quantity":1,}
~~~

This is **invalid JSON** due to the trailing comma at the end of the object. Example response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Request body is not valid JSON",
  "status": 400,
  "code": "MALFORMED_JSON",
  "detail": "Could not parse request JSON syntax."
}
~~~

**MALFORMED_JSON** is an error code defined by the example API. No standard requires every server to use this exact name; choose a stable name and document it.

Other JSON syntax errors in the same category:

~~~text
{"quantity": 1,}        <- Trailing comma in object
{'quantity': 1}         <- JSON forbids single quotes for strings
{"quantity": 01}        <- JSON numbers forbid leading zeros like this
{"quantity": 1          <- Missing closing brace
{"note": "unclosed}     <- Unclosed string
~~~

**Note:** JSON **null**, **false**, **0**, **""**, **[]**, and **{}** are all syntactically valid JSON values. They might fail schema or business requirements on an endpoint, but they are **not JSON syntax errors**.

### 5.2. Query, headers, and path can also lead to 400

Not every 400 originates from the body:

~~~http
GET /v1/orders?pageSize=abc HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

If the endpoint defines **pageSize** as an integer, the server may return **400** for an invalid query parameter. This error is not “invalid JSON business logic in body”; a GET request might have no body at all.

Some APIs return 400 for malformed header parameters, improperly structured path segments, or invalid URI encoding. For low-level HTTP framing errors, the request may not even reach the business handler and the gateway itself returns 400.

### 5.3. 400 is broad, not synonymous with “bad JSON”

RFC 9110 allows 400 to describe many request-side issues. Thus an API might use:

~~~text
400 + code=MALFORMED_JSON
400 + code=INVALID_QUERY_PARAMETER
400 + code=MISSING_REQUIRED_FIELD
400 + code=INVALID_FIELD_VALUE
~~~

If taking this approach, supply **stable error codes, field paths, and remediation descriptions** so clients do not have to parse human prose. The downside of “400 for everything” is losing granularity in HTTP status metrics; the upside is simplicity if the engineering team and partners agree on it.

Do not swap 400 for 422 just to “look more professional”. Establish **clear criteria**, apply them uniformly, and test them.

## 6. 415: body has an unsupported content type or coding

### 6.1. Sending text/plain to a JSON-only endpoint

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

{"externalOrderId":"P-42","quantity":1}
~~~

If the endpoint accepts only **application/json**:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported media type",
  "status": 415,
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "detail": "This endpoint accepts application/json request bodies."
}
~~~

Key insight: the server does not have to prove whether the string inside the body is valid JSON before rejecting it. **Content-Type: text/plain** already violates the contract.

### 6.2. Sending XML to an endpoint that does not support XML

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml

<Order><Quantity>1</Quantity></Order>
~~~

**application/xml** is a valid media type. It is simply **not supported by this endpoint** if the resource has no XML handler. That is why 415 differs from “request has an altogether invalid format”.

If the endpoint genuinely supports both XML and JSON, it should not return 415 just because a request uses XML. In that case, syntactically broken XML can yield 400; valid XML failing XSD or application rules can yield 422/400 per policy.

### 6.3. How to handle a missing Content-Type?

A request with a body but no Content-Type declared:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Length: 39

{"externalOrderId":"P-42","quantity":1}
~~~

One server may reject it for lacking required metadata, returning 415 or 400 per contract. Another might sniff the format in its own way. **There is no universal rule that every request missing Content-Type must return specifically 415.**

If an endpoint only accepts JSON and requires Content-Type, document clearly:

- Is Content-Type **required** whenever a body is present?
- Is **application/json** accepted, and which variants?
- What status and error code are returned if Content-Type is missing?
- How does absent body differ from empty body when requestBody is required?

**Recommendation:** never force clients to rely on server format sniffing.

### 6.4. Unsupported Content-Encoding

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: br
Content-Length: 1024

[Brotli-encoded bytes]
~~~

If the server supports only uncompressed or gzip request bodies, it can respond **415** for unsupported content coding. Separate this from **gzip supported yet gzip bytes corrupted**: the latter is a data/decoding error whose code is defined by contract, not automatically 415.

### 6.5. Vendor media types and versioning

~~~http
Content-Type: application/vnd.company.order.v2+json
~~~

The **+json** suffix only hints at JSON-structured syntax; it does not force a v1 endpoint to accept this media type. If the service advertises only **application/json** and a v1 custom media type, it can return 415 for v2.

When versioning via media types, document the exact supported types, how clients switch versions, and responses for old/new types. Avoid inferring a media type merely because the body parses as JSON.

## 7. 422: valid syntax yet instructions in content cannot be processed

### 7.1. Values outside business domain bounds

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{
  "externalOrderId": "P-42",
  "quantity": 0
}
~~~

JSON syntax is valid and Content-Type is right. If the contract requires **quantity >= 1**, the API can choose:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid data",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity must be greater than or equal to 1."
    }
  ]
}
~~~

Here **errors** is an **application extension field**, not a mandatory member of Problem Details. **/quantity** is a JSON Pointer path to the body field per application convention, not an API endpoint path.

This error falls under **unable to process syntactically valid content**. If the system standardized on 400 for schema validation, the exact same scenario can return **400** as long as it is consistent and published clearly.

### 7.2. Valid JSON syntax with schema-mismatched data type

~~~json
{
  "externalOrderId": "P-42",
  "quantity": "two"
}
~~~

The string **"two"** is valid JSON. Yet if **quantity** must be an integer, the request **fails schema validation**. Many APIs map this to **422**; others map it to **400** because the body structure fails the input contract.

Do not call this a JSON parser error. The parser succeeded in reading an object containing a string-typed `quantity` field. The failure happens at the **application schema/type validation step**.

### 7.3. Cross-field constraints

~~~json
{
  "startAt": "2026-11-27T10:00:00Z",
  "endAt": "2026-11-27T09:00:00Z"
}
~~~

Both date strings may be valid ISO 8601 and valid JSON, yet **endAt precedes startAt**. This is a content-rule error, typically suited to **422** or 400 per contract.

### 7.4. Not every business rule is 422

Suppose a client creates an order with **externalOrderId = P-42**, which is already used by another order. The request is completely valid in syntax and schema yet conflicts with current state.

~~~text
POST /orders with externalOrderId = P-42
                 |
                 v
Another resource already uses this externalOrderId
~~~

Here **409 Conflict** generally conveys resource state conflict better than 422. Likewise, when **If-Match** no longer matches the ETag, **412 Precondition Failed** describes the failed HTTP precondition.

**Do not dump every business error into 422.** Distinguish **content failing data rules** from **current-state conflicts**, **authorization**, **quotas**, **HTTP preconditions**, and **downstream failures**.

### 7.5. Value states that must be distinguished

~~~json
{"note": null}
~~~

~~~json
{"note": ""}
~~~

~~~json
{}
~~~

All three are syntactically valid JSON. Yet the contract may specify:

- **Omitted note:** use default value.
- **note = null:** clear value or reject, per business logic.
- **note = "":** valid empty string or violates `minLength`.

Do not call JSON with a null key “malformed” at the syntax layer. Acceptance/rejection belongs to schema and semantics; if rejected, consider 422 or 400 per contract.

## 8. Comparing the 400 and 422 boundary on one endpoint

Suppose an API accepts only a JSON object:

~~~json
{
  "externalOrderId": "P-42",
  "quantity": 2,
  "shippingMethod": "standard"
}
~~~

Published rules:

- **externalOrderId:** non-empty string.
- **quantity:** integer from 1 to 100.
- **shippingMethod:** one of **standard**, **express**.
- Resource is created for the authenticated tenant.

| Body or condition | Does JSON parse succeed? | Where is the error? | Common response |
| --- | --- | --- | --- |
| **{"quantity":1,}** | No | JSON syntax | **400** |
| **{"quantity":** | No | JSON syntax | **400** |
| **[]** | Yes | Schema expects object | **422** or **400** |
| **{}** | Yes | Missing required fields | **422** or **400** |
| **{"quantity":0}** | Yes | Min value, plus possibly missing field | **422** or **400** |
| **{"quantity":"2"}** | Yes | Wrong type string vs. integer | **422** or **400** |
| **{"shippingMethod":"drone"}** | Yes | Not in enum | **422** or **400** |
| **{"quantity":2,"shippingMethod":"standard"}** | Yes | Missing externalOrderId | **422** or **400** |
| Valid JSON yet Content-Type **text/plain** | Might parse if tried, shouldn't need to | Unsupported media type | **415** |
| Valid JSON with unsupported **Content-Encoding** | Cannot decode | Content coding | **415** |
| Valid JSON yet ID belongs to another tenant | Yes | Authorization | **403** or **404** per security |
| Valid JSON yet externalOrderId already exists | Yes | Current-state conflict | Consider **409** |

**Validity** should be interpreted across levels:

1. **Syntax validity:** is the byte stream valid JSON?
2. **Structural validity:** does the object have fields/types matching the schema?
3. **Domain validity:** do values and cross-field relations obey business rules?
4. **State validity:** is the operation permitted in the system's current state?
5. **Authorization:** is the caller allowed to execute that operation?

In this example, one API might choose **400 for syntax**, **422 for structural/domain**, **409 for state conflict**, and **403 for permissions**. Another might choose **400 for both syntax and structural/domain**. Both approaches can be sound when clearly documented, consistently enforced, and never conflated with unrelated error types.

## 9. Distinguishing 415 from 406: Content-Type vs. Accept

A common mistake is returning 415 when the server cannot produce a **response** in the type requested by the client. That case calls for **406 Not Acceptable**, because **415** pertains to the **request content** format.

### 9.1. Request Content-Type: what am I sending?

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/json

<Order><Quantity>2</Quantity></Order>
~~~

If the endpoint does not accept XML even though it can return JSON, it can still reject with **415**. **Accept: application/json** does not turn an XML request into a JSON request.

### 9.2. Request Accept: what response format do I want?

~~~http
GET /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Accept: application/xml

~~~

If the endpoint can only supply **application/json** and cannot satisfy Accept, **406** may be appropriate. Under HTTP semantics, a server also has other response options during content negotiation; there is no rule that every mismatched Accept must return 406. What matters is the contract not confusing **request media type** with **response representation**.

### 9.3. One request can fail both

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/xml
Accept: application/xml

<Order><Quantity>2</Quantity></Order>
~~~

Suppose the API only accepts JSON and only returns JSON. This request may be rejected for **Content-Type** (415) or unfulfillable response negotiation (406), depending on evaluation order. Do not demand a rigid universal error precedence across multi-tier systems unless specified by a concrete contract.

## 10. Frequently misclassified edge cases

### 10.1. Oversized body: 413 instead of 400/422/415

~~~text
Content-Type: application/json
Body size: 20 MiB
Endpoint limit: 1 MiB
~~~

If request content exceeds what the server is willing to process, **413 Content Too Large** is usually appropriate. There is no need to parse all 20 MiB only to return 422 “too many items”. A gateway may reject early upon seeing Content-Length or while reading up to the limit.

If the JSON is small yet an array exceeds published **maxItems**, that is an **item count** limit rather than a body-size breach: 422/400 per contract. **Byte limit** and **schema limit** are distinct constraints.

### 10.2. Empty body when requestBody is required

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 0

~~~

A request with an empty body is not the same as the JSON value **null**. On endpoints requiring a body, many APIs choose **400** for missing body or **422** for content failing the contract. If the parser treats an empty string as unparseable JSON, 400 is a natural choice.

If the endpoint **does not require a body**, an empty body can be valid and should not automatically trigger an error. The contract must state clearly **whether body is required** and how absent/empty/null states are handled.

### 10.3. Multipart/form-data and boundaries

~~~http
POST /v1/uploads HTTP/1.1
Host: api.example.test
Content-Type: multipart/form-data; boundary=----demo-boundary

[multipart bytes]
~~~

In multipart, the **boundary** parameter lets the parser delimit data parts. If an endpoint accepts only JSON, multipart is typically **415**. If the endpoint accepts multipart yet the boundary is missing/corrupted or the payload violates multipart structure, that is a **syntax/parse error**, potentially **400**.

Do not conclude “any multipart failure is 415”. First ask **is the media type supported**, then ask **is the multipart syntax and contract valid**.

### 10.4. Right type, wrong charset or encoding

~~~http
Content-Type: application/json
~~~

JSON in open exchange uses UTF-8 per modern JSON interoperability requirements; if the body contains invalid UTF-8 byte sequences where UTF-8 is required, that is a **content decoding/syntax** issue, usually leading to 400. Do not automatically classify every byte issue as 415, since the media type itself is supported.

If the API does not support a declared **content coding**, that can be 415. Do not confuse character encoding with content coding like gzip.

### 10.5. Unsupported method: 405, not 415

~~~http
PATCH /v1/order-exports HTTP/1.1
Host: api.example.test
Content-Type: application/json

{}
~~~

If the resource does not support PATCH, **405 Method Not Allowed** is appropriate, typically with **Allow** listing supported methods. JSON Content-Type may be completely valid; the issue is **the method against the target resource**.

### 10.6. Valid JSON yet unauthorized: 401/403

A request with valid schema yet invalid token may be rejected with **401**, while a caller lacking permission on a tenant may receive **403** or **404** per resource-hiding policy. Never “prioritize validation in a way that leaks internal structure or data” before authorization checks.

### 10.7. Failed HTTP precondition: 412

~~~http
PATCH /v1/orders/ord_42 HTTP/1.1
Host: api.example.test
Content-Type: application/merge-patch+json
If-Match: "order-v3"

{"note":"Deliver in the morning"}
~~~

If the current ETag differs from **"order-v3"**, **412 Precondition Failed** fits better than 422 “valid note yet cannot update”. HTTP preconditions and content constraints operate at different layers.

### 10.8. Quotas and downstream issues: 429/5xx

When the body is completely valid yet the tenant exceeds quota, **429 Too Many Requests** reflects rate policy. When downstream is unavailable, **503 Service Unavailable** or **502/504** may appear depending on the gateway and cause. Never switch these to 422 simply because processing did not succeed.

## 11. Designing error responses: status paired with actionable metadata

HTTP status identifies the **error class**, yet real integrations need more. A useful response helps the client learn:

- Did the failure occur in the **request target, header, media type, body syntax, data field, or system state**?
- Is there a **stable error code** for programmatic client handling?
- If a field failed, **which field**, **which rule**, and how to fix it safely?
- Is there a **requestId/traceId** for log correlation?
- Should the client retry, or fix the request first?
- Does the response expose sensitive details that should be redacted?

### 11.1. Problem Details is a standardized option

Per **RFC 9457**, an HTTP error response can use the **application/problem+json** media type. Standard members include **type**, **title**, **status**, **detail**, and **instance**; some members may be omitted.

Validation error example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-Id: req-42

{
  "type": "https://api.example.test/problems/validation",
  "title": "Request content violates rules",
  "status": 422,
  "detail": "Two fields need adjustment.",
  "instance": "/v1/orders",
  "code": "VALIDATION_FAILED",
  "requestId": "req-42",
  "errors": [
    {
      "path": "/quantity",
      "code": "MIN_VALUE",
      "message": "quantity must be between 1 and 100."
    },
    {
      "path": "/externalOrderId",
      "code": "REQUIRED",
      "message": "externalOrderId is required."
    }
  ]
}
~~~

In this example:

- **type/title/status/detail/instance** follow the Problem Details model.
- **code/requestId/errors** are **extension members of this illustrative contract**, not required by every Problem Details response.
- **instance** here identifies the occurrence related to this recorded error, not necessarily an endpoint or JSON Pointer.
- **errors[].path** uses JSON Pointer to point to fields within the **request body**, per application convention.

Do not use **detail** prose as logic keys, since wording may be localized or refined. Clients should branch on **status + stable type/code + path when needed**.

### 11.2. Three identically structured responses with different causes

**400 — unparseable:**

~~~json
{
  "type": "https://api.example.test/problems/malformed-json",
  "title": "Malformed JSON",
  "status": 400,
  "code": "MALFORMED_JSON"
}
~~~

**415 — unsupported media type:**

~~~json
{
  "type": "https://api.example.test/problems/unsupported-media-type",
  "title": "Unsupported Media Type",
  "status": 415,
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "supportedMediaTypes": ["application/json"]
}
~~~

**422 — validation failed:**

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Validation Failed",
  "status": 422,
  "code": "VALIDATION_FAILED",
  "errors": [
    {"path": "/quantity", "code": "MIN_VALUE"}
  ]
}
~~~

**supportedMediaTypes** is also an application extension. There is no mandatory standard 415 response field listing supported media types. If included, ensure the values match each specific endpoint and do not leak sensitive configuration.

### 11.3. Response metadata must also be accurate

- **Actual HTTP status** must match the **status** field in the body if present.
- **Content-Type: application/problem+json** must match the returned JSON structure.
- If an error comes from a gateway, the body may differ from the application's schema; clients must handle this safely.
- **Content-Length**, if present, must measure exact body bytes per HTTP rules, not displayed character count.
- **Retry-After** is for appropriate errors like 429/503, **not a default hint for 400/415/422**.
- **Cache-Control** should reflect sensitivity and cacheability of the specific error response; do not blindly apply `no-store` everywhere without considering requirements.

## 12. Conventions to publish in the API contract

A policy table helps both backend teams and partners act consistently:

| Item | Example policy | What to verify |
| --- | --- | --- |
| Accepted media type | **application/json** for POST /orders | Sending text/plain/XML returns 415 |
| Accepted coding | Uncompressed body or gzip per config | Unsupported coding returns published error |
| Syntax | JSON must parse, valid bytes | Trailing comma returns 400 |
| Validation | Syntactically valid JSON failing schema/rules returns **422** | 0, missing required, invalid enum |
| Query/header validation | 400 with error code naming field | pageSize=abc returns machine-readable error |
| Business conflict | 409 for duplicate externalOrderId with different intent | No duplicate created |
| Too large | 413 when exceeding request byte limit | No unbounded read/write |
| Fixable business error | code/path invariant across languages | Client does not parse message |
| Error Content-Type | **application/problem+json** if implemented | SDK handles non-standard gateway errors too |
| Security | Never echo tokens, passwords, PII | Verify logs and responses |
| Compatibility | Keep status, code, path semantics stable | Contract tests with older clients |

**This is a policy example**, not a mandatory table from the HTTP standard. If an organization's product already dictates **400 for all validation errors**, keep that policy consistent for existing clients or execute a versioned migration rather than silently switching to 422.

## 13. OpenAPI 3.1: documenting content types, schemas, and errors

Condensed contract example for **POST /v1/orders**:

~~~yaml
openapi: 3.1.0
info:
  title: Orders Integration API
  version: 1.0.0
paths:
  /v1/orders:
    post:
      summary: Create order
      description: >
        Request body must be JSON. Malformed JSON returns 400;
        unsupported media type or content coding returns 415;
        data violating schema or content rules returns 422.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [externalOrderId, quantity]
              properties:
                externalOrderId:
                  type: string
                  minLength: 1
                  maxLength: 64
                quantity:
                  type: integer
                  minimum: 1
                  maximum: 100
      responses:
        '201':
          description: Order created.
          headers:
            Location:
              description: URI of the new order resource.
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [id, externalOrderId, quantity]
                properties:
                  id:
                    type: string
                  externalOrderId:
                    type: string
                  quantity:
                    type: integer
        '400':
          description: Malformed request syntax or invalid HTTP parameters.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '415':
          description: Unsupported media type or content coding.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '422':
          description: JSON syntax valid but content invalid for processing.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '409':
          description: Conflict with current resource state.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '413':
          description: Request content exceeds size limit.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  schemas:
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        requestId:
          type: string
        errors:
          type: array
          items:
            type: object
            properties:
              path:
                type: string
              code:
                type: string
              message:
                type: string
~~~

### 13.1. What can OpenAPI define?

In this example:

- **requestBody.content.application/json** advertises the supported **request media type**.
- **schema** describes the object, required fields, data types, and bounds.
- **responses.400/415/422** document distinct error scenarios.
- **application/problem+json** defines the **error response media type**, independent of request media type.
- **components.schemas.Problem** enables clients to generate shared error types.

### 13.2. OpenAPI does not enforce the entire contract automatically

Having a **'422'** line in OpenAPI **does not make the server automatically return 422**. Backend, gateway, middleware, and validation layers must implement it accordingly. Likewise, schemas do not automatically define charset handling, content coding, timeouts, decompressed byte limits, or business conflicts.

The example covers only **part** of the error contract to focus on 400/415/422. A real service needs **401/403, 429, 5xx**, authentication schemes, empty-body rules, idempotency, and appropriate operational limits.

### 13.3. Valid schema is not enough for cross-field rules

For instance, a schema states `quantity >= 1`, yet cannot state “disallow ordering discontinued SKUs” or “maximum total quantity per customer policy”. State- and business-dependent checks must be documented additionally; error codes may be **422, 409, or another code** depending on their nature.

The contract should include **error request + error response** examples for each category so clients understand the remediation logic, rather than seeing an OpenAPI status without knowing when it triggers.

## 14. Implementing classification logic: which layer owns which boundary?

An implementation typically includes a gateway, router, parser, validator, and business service.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant A as API handler
    participant P as Parser
    participant V as Validator
    participant B as Business
    C->>G: POST /orders
    G->>G: TLS, auth/quota/body limits
    G->>A: Request passed gateway
    A->>A: Check media type/coding
    alt Unsupported media type or coding
      A-->>C: 415
    else Format supported
      A->>P: Decode + parse body
      alt Parse error
        P-->>C: 400
      else Parse succeeded
        A->>V: Validate schema and content rules
        alt Content invalid
          V-->>C: 422 or 400 per policy
        else Content valid
          A->>B: Permissions, conflicts, execution
          B-->>C: 201 or other result/error
        end
      end
    end
~~~

This illustrates **separation of responsibilities**, not a requirement that the parser run in a separate process or that a gateway cannot return 415/400.

### 14.1. Pseudocode for a consistent policy

~~~text
handleCreateOrder(request):
    authenticateAndAuthorizeRequestContext(request)  // may return 401/403

    if bodySizeExceedsLimit(request):
        return problem(413, "CONTENT_TOO_LARGE")

    if not isSupportedContentEncoding(request.contentEncoding):
        return problem(415, "UNSUPPORTED_CONTENT_ENCODING")

    mediaType = parseContentType(request.contentType)
    if not isSupportedRequestMediaType(mediaType):
        return problem(415, "UNSUPPORTED_MEDIA_TYPE")

    bytes = decodeBodyWithBounds(request.body)
    if decodingFails(bytes):
        return problem(400, "INVALID_BODY_ENCODING")

    try:
        document = parseJsonStrictly(bytes)
    catch JsonSyntaxError:
        return problem(400, "MALFORMED_JSON")

    violations = validateOrderSchemaAndDomainRules(document)
    if violations.notEmpty():
        return problem(422, "VALIDATION_FAILED", violations)

    return createOrderOrRespondWithSpecificBusinessStatus(document)
~~~

These functions are **pseudocode**, not a prebuilt library or framework. Real implementations must handle streaming, decompressed limits, media type parameters, missing headers, bodyless requests, JSON types, DoS mitigation, and safe persistence.

**Pitfall to avoid:** middleware that automatically parses JSON **before checking Content-Type** while returning 400 for all errors. Then a **text/plain** request with broken JSON gets treated as “malformed JSON” instead of “unsupported media type”, diverging from the contract. Consistency must be verified at the integration level, not only inside one controller.

### 14.2. Which error to return when a request has multiple errors?

Example: **Content-Type: text/plain**, broken JSON body, and expired token. The server may reject immediately on authentication (401) or content type (415) depending on architecture; it does not have to evaluate everything and return a combined list. The contract should state **enough precedence principles for clients to fix issues**, while avoiding exposing resource structure prior to authorization.

## 15. Hands-on with curl: seeing each layer clearly

The **api.example.test** URLs are **illustrative addresses**, not live runnable APIs. Replace them with endpoints in an authorized test environment. The responses below are **expected results if the server follows the example contract**.

### 15.1. Baseline: valid request

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":2}' \
  'https://api.example.test/v1/orders'
~~~

Because **--data-binary** is present, curl defaults to POST when no other method is specified. On the example server, the request can return **201 Created** if business and authorization checks pass.

### 15.2. 400: JSON syntax error

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":2,}' \
  'https://api.example.test/v1/orders'
~~~

The bug is the comma after `2` before the closing brace. Expectation per policy: **400 + code=MALFORMED_JSON**.

### 15.3. 415: wrong Content-Type

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: text/plain' \
  --data-binary '{"externalOrderId":"P-42","quantity":2}' \
  'https://api.example.test/v1/orders'
~~~

The JSON looks fine, yet the request declares `text/plain`. If the API accepts only `application/json`, expectation: **415 + code=UNSUPPORTED_MEDIA_TYPE**.

A common trap: using **curl -d/--data** without specifying Content-Type causes curl to default to **application/x-www-form-urlencoded**, not `application/json`. Always inspect the **actual request headers** using verbose mode when suspecting 415.

### 15.4. 422: valid syntax, invalid value range

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":0}' \
  'https://api.example.test/v1/orders'
~~~

Expectation per illustrative contract: **422 + code=VALIDATION_FAILED**, with error path **/quantity**.

### 15.5. 422 or 400: valid JSON with wrong type

~~~bash
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":"two"}' \
  'https://api.example.test/v1/orders'
~~~

This is valid JSON, yet `quantity` is a string. If the API uses 422 for all schema validation, expect 422; if it uses 400 for validation, expect 400. **Do not treat the difference as a bug when the contract documents its classification clearly.**

### 15.6. Inspecting the real request via verbose mode

~~~bash
curl --http1.1 -v \
  -H 'Content-Type: text/plain' \
  --data-binary '{"externalOrderId":"P-42","quantity":2}' \
  'https://api.example.test/v1/orders'
~~~

In the output, **>** marks outgoing request details, **<** marks incoming response details, and **\*** marks connection diagnostics. Check:

- Method and URL sent.
- Actual Content-Type.
- HTTP status and response Content-Type.
- Problem Details body, code, and path.
- Whether a gateway/proxy is involved.

**Never share raw verbose/trace output containing tokens, cookies, or personal data.**

### 15.7. Distinguishing HTTP status from curl exit code

Curl can finish with **exit code 0** when it normally exchanges an HTTP 400/415/422 response. To surface the code explicitly, print the HTTP status:

~~~bash
curl -sS -o /dev/null \
  -w 'http_status=%{http_code}\n' \
  -H 'Content-Type: application/json' \
  --data-binary '{"externalOrderId":"P-42","quantity":0}' \
  'https://api.example.test/v1/orders'
~~~

On curl versions that support it, **--fail-with-body** is an option to return a non-zero exit code for many HTTP 4xx/5xx responses while preserving the body; it does not replace reading the HTTP status and application error code.

## 16. Client rule: fix content instead of retrying futilely

An integrating client must distinguish **which follow-up action applies**.

| Status | Usually appropriate action | What not to do |
| --- | --- | --- |
| **400** | Fix JSON syntax, query, header, or field per error code | Resend identically dozens of times |
| **415** | Set proper Content-Type/Content-Encoding or use an API-supported format | Change only quantity and retry |
| **422** | Fix payload schema/value/business rules | Increase timeout thinking the network is slow |
| **406** | Adjust Accept or negotiate representation | Change body Content-Type if error is only on Accept |
| **409** | Re-read resource state, resolve conflict | Generate a new ID to bypass uniqueness constraints |
| **412** | Re-read ETag/update precondition | Drop If-Match and overwrite unconditionally |
| **413** | Reduce body size or use suitable upload/batching | Retry the same oversized payload |
| **429** | Wait/throttle; check Retry-After | Retry all requests simultaneously at once |
| **503/504** | Investigate transient failure; bounded retry if safe | Assume write operation did not occur |

**400/415/422 are usually errors requiring request fixes**, not transient infrastructure errors. Auto-retrying the identical request increases load, logs, and cost without improving outcomes.

### 16.1. Do not assume 4xx errors prove “zero side effects”

If the server adheres to **validate before commit**, 400/415/422 are usually caught early without side effects. However, an HTTP status **is not absolute proof of transaction atomicity**, especially with streamed requests, other middleware, or operations calling downstream before detecting an error.

For side-effecting POST operations, a safe integration should have **Idempotency-Key**, a **business key**, a status lookup path, and published commit semantics. If a response is lost, do not blindly generate a new intent simply because the caller missed the status.

### 16.2. What happens when a request has multiple errors?

Example: wrong Content-Type and invalid quantity. Once the client fixes Content-Type and resends, the server may next return 422 for quantity. This is normal behavior: an earlier error masks deeper ones. Clients should fix errors layer-by-layer or apply local validation to reduce round trips.

## 17. Security and reliability in validation error design

Detailed errors help clients fix requests, yet overly detailed responses can leak data.

### 17.1. Do not expose unnecessary data

Never include in Problem Details:

- Stack traces, SQL table/column names, server file paths.
- Full tokens, cookies, passwords, payment details, or raw original bodies.
- Resource listings from other tenants.
- Internal values and infrastructure configs unnecessary for fixing the request.

Better example:

~~~json
{
  "type": "https://api.example.test/problems/validation",
  "title": "Invalid request content",
  "status": 422,
  "code": "INVALID_QUANTITY",
  "errors": [
    {"path": "/quantity", "code": "OUT_OF_RANGE"}
  ]
}
~~~

Error codes give the client enough to fix the data without exposing database internals.

### 17.2. Bound parsing to prevent resource exhaustion

A JSON body may have the right media type yet span tens of MB, nest deeply, or contain arrays of millions of items. Servers must limit byte size, nesting depth, item counts, parse duration, and decompressed size.

- Exceeding request byte limit: typically **413**.
- Unsupported format: **415**.
- JSON syntax error: typically **400**.
- Valid JSON with too many items per schema rules: **422/400** per contract.

**Never feel obligated to parse the entire payload** just to return 422 if doing so exhausts CPU/RAM. The gateway can return 413 much earlier.

### 17.3. Observability without leaking secrets in logs

You can log metadata for investigation:

~~~json
{
  "event": "request_rejected",
  "requestId": "req-42",
  "method": "POST",
  "route": "/v1/orders",
  "status": 415,
  "errorCode": "UNSUPPORTED_MEDIA_TYPE",
  "requestMediaType": "text/plain",
  "durationMs": 5
}
~~~

Log only permitted fields. **Never log raw Authorization headers or full real bodies.** If tracing is required, govern log access permissions, retention periods, redaction, and cross-tenant isolation.

### 17.4. Error codes must not become permission-probing tools

If a caller lacks permission to view an order, the server can choose 403 or 404 per security policy. Do not return 422 with a message confirming that another tenant's order exists. Error classification must respect authorization boundaries.

## 18. Compatibility: can changing 400 to 422 break clients?

**Yes.** Even within the 4xx class, clients and SDKs may branch differently:

~~~text
If HTTP 400: display generic input error
If HTTP 422: display per-field validation errors
If HTTP 415: reconfigure serializer / Content-Type
~~~

If an API previously returned 400 for all schema errors and silently switches to 422, older clients may miss the expected handler branch. Similarly, if an API suddenly accepts only a new vendor media type and returns 415 for legacy `application/json`, partners will break even with an identical body.

### 18.1. Changes to assess before release

| Change | Integration risk |
| --- | --- |
| Changing validation 400 to 422 | SDK/client handles only one code |
| Switching accepted media type from application/json to vendor type | Older clients get 415 |
| Making Content-Encoding mandatory | Older clients cannot compress |
| Changing schema required, nullable, enum, bounds | Surge in 422/400 despite parseable JSON |
| Changing Problem Details structure | Client fails to extract code/path |
| Renaming stable error codes in body | Retry/data-fix branches misfire |
| Changing precedence between auth vs. validation | Client or monitoring sees different statuses |
| Lowering request body limit | Surge in 413 for previously valid payloads |

### 18.2. Safe change process

1. Announce the new rule and rationale.
2. Inventory which clients depend on which HTTP statuses/error codes.
3. Add before/after error request-response examples and test against SDKs.
4. If breaking the contract, introduce versioning or an appropriate migration policy.
5. Monitor 400/415/422 rates per endpoint and client/tenant while protecting data privacy.
6. Keep classification consistent across gateway, backend, and docs.

A clear error contract is part of **API compatibility**, not merely a logging concern.

## 19. 30-case contract test matrix

Set up a test endpoint accepting only **application/json**, using the order schema from Section 13 and a policy returning **400 on JSON parse errors, 415 on unsupported media type/coding, and 422 on schema/domain violations**. Verify both the HTTP response and that **no unauthorized data is created**.

| # | Request/scenario | Expected outcome per example contract |
| --- | --- | --- |
| 1 | Valid JSON, Content-Type application/json, all fields | Business processing; if created, returns **201** |
| 2 | JSON body with trailing comma on object | **400 MALFORMED_JSON** |
| 3 | Body missing closing brace | **400 MALFORMED_JSON** |
| 4 | JSON using single quotes | **400 MALFORMED_JSON** |
| 5 | Body containing unclosed JSON string | **400 MALFORMED_JSON** |
| 6 | Body declares application/json yet contains XML | **400 MALFORMED_JSON** or published parse error |
| 7 | Body is valid JSON yet Content-Type text/plain | **415 UNSUPPORTED_MEDIA_TYPE** |
| 8 | Body is valid JSON yet Content-Type application/xml | **415 UNSUPPORTED_MEDIA_TYPE** |
| 9 | Content-Type is an unsupported vendor media type | **415** |
| 10 | Body has unsupported Content-Encoding | **415** |
| 11 | Body has supported gzip yet corrupted gzip bytes | Contract-defined decode error; usually **400**, never 415 by default |
| 12 | Syntactically valid JSON yet quantity = 0 | **422 VALIDATION_FAILED** |
| 13 | quantity is string instead of integer | **422** per example policy |
| 14 | Missing externalOrderId | **422** per example policy |
| 15 | externalOrderId is empty string | **422** per minLength |
| 16 | quantity = 101 exceeds maximum | **422** |
| 17 | JSON root is array while schema requires object | **422** per example policy |
| 18 | JSON root is null while schema requires object | **422** per example policy |
| 19 | Undeclared field present when additionalProperties=false | **422** per example policy |
| 20 | Query pageSize=abc on endpoint expecting integer pageSize | **400** or query error per contract |
| 21 | Empty body when requestBody is required | **400/422** per published empty-body rule |
| 22 | Body exceeds byte limit | **413 Content Too Large** |
| 23 | Content-Type application/json; charset=utf-8 | Not rejected merely for charset parameter when matching JSON is supported |
| 24 | GET Accept application/xml to JSON-only endpoint | **406** if server chooses to reject negotiation |
| 25 | PATCH sent to resource not supporting PATCH | **405** per method semantics |
| 26 | Valid request yet missing token | **401** or appropriate auth code |
| 27 | Valid request yet accessing another tenant | **403/404** per security policy |
| 28 | externalOrderId collides with another resource | Consider **409**, do not create duplicate |
| 29 | If-Match does not match current resource | **412 Precondition Failed** |
| 30 | Tenant exceeds quota on valid request | **429**, with Retry-After if contract supports |

**Assertions to verify** beyond status:

- **Error response Content-Type** matches the returned body.
- Problem Details **type/code/status** are consistent and stable.
- For validation errors, **errors[].path** points to the right field.
- No stack traces, tokens, or cross-tenant data leaked.
- No resources or unintended side effects created when input errors are detected.
- Metrics/logs record the exact rejection layer, distinguishing gateway vs. application failures.

Note: case 23 does not imply arbitrary charsets must all be accepted; it only confirms adding **charset=utf-8** should not spuriously trigger 415 in a compatible JSON contract. Cases 24 and 21 follow **documented policy**, rather than one fixed status across all HTTP servers.

## 20. Scenario exercise: what error appears after fixing Content-Type?

**Context:** A partner sends order-creation data. The client SDK receives **415 Unsupported Media Type**; a developer checks the logs and finds:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

externalOrderId=P-42&quantity=0
~~~

The API supports only **application/json** request bodies, and `quantity` must be an integer from 1 to 100.

### 20.1. Step-by-step analysis

1. **First issue:** the request declares form-urlencoded, which the endpoint does not accept. **415** is the right classification.
2. **Do not fix only the header:** if you change Content-Type to `application/json` while leaving the body as **externalOrderId=P-42&quantity=0**, the body is **not JSON**. When the server parses JSON, you get **400**.
3. **Fix the body to JSON:** **{"externalOrderId":"P-42","quantity":0}**. Now the parser reads the JSON, yet `quantity` fails the constraint; per the example contract the server returns **422**.
4. **Fix quantity = 1:** the request satisfies the input checks under review; the server may still verify authentication, authorization, conflicts, and business state before creating the order.

Progression chain:

~~~text
Form-urlencoded, endpoint accepts only JSON
   |
   v
415: unsupported content type
   |
   | Change Content-Type yet keep form body
   v
400: JSON unparseable
   |
   | Reformat body into valid JSON
   v
422: quantity = 0 violates rule
   |
   | Fix quantity = 1
   v
Proceed to auth / business / conflict checks
   |
   v
201 Created if created per contract
~~~

**Lesson learned:** fixing one error can uncover an error at a deeper layer. It does not mean the server is behaving erratically. Each status reveals **how far the request was understood and why it was rejected**.

### 20.2. Self-assessment questions

1. If a body contains valid JSON yet Content-Type is `text/plain`, why isn't parsing JSON necessary before returning 415?
2. Why is `"quantity": "0"` not a JSON syntax error?
3. Must every API use 422 instead of 400 for invalid quantity?
4. If a request is valid yet the resource ID collides, why might 409 be more accurate than 422?
5. If a client sets only **Accept: application/json** without **Content-Type**, is that sufficient to send JSON per contract?
6. Why can a curl command receiving HTTP 415 still exit with code 0?
7. When 415 occurs, should you retry the same payload 5 times with backoff to “push past the error”?
8. Why shouldn't you echo the entire body inside validation error messages?

**Hints:** (1) An unsupported request media type suffices to reject. (2) A string is valid JSON yet fails schema type/value checks. (3) No, 400 is broad and may be the validation policy. (4) Conflicts with current resource state. (5) No; Accept governs the response. (6) Curl's exit code measures transfer completion per flags, not HTTP 2xx. (7) No; fix the media type. (8) Risks leaking PII, tokens, or business data.

## 21. API design and review checklist

Before releasing an endpoint with a request body, confirm:

1. **Media type:** which Content-Types does the endpoint support? Which parameters and vendor media types are accepted?
2. **Content coding:** are gzip/br supported; what response is returned for unsupported codings?
3. **Required body:** how are missing body, empty body, and JSON `null` handled differently?
4. **Syntax:** which status and error code do JSON/XML/multipart parser errors return?
5. **Schema:** are required, type, nullability, min/max, enum, and additionalProperties clear?
6. **Semantics:** which layer handles cross-field rules, value domains, and business state?
7. **Status classification:** when 400, 415, 422; when do 401/403, 405, 406, 409, 412, 413, 429 take precedence?
8. **Response metadata:** are error Content-Type, status, type/code, path, and requestId consistent?
9. **Safe errors:** avoid stack traces, tokens, personal data, and unauthorized permission details?
10. **Non-retryable errors:** do clients know 400/415/422 require fixing the request before resending?
11. **Infrastructure:** do gateway, framework parser, and service share the same policy? Are statuses overwritten by intermediaries?
12. **Resource limits:** are request byte limits, decompressed size, nesting depth, and item counts enforced before memory exhaustion?
13. **Compatibility:** does switching 400 to 422 or changing Content-Type impact older clients?
14. **Testing:** is there at least one case for wrong media type, broken JSON syntax, invalid schema, invalid business rules, empty body, wrong permissions, and oversized body?
15. **Observability:** do dashboards separate 400/415/422 rates by endpoint and request media type without exposing sensitive data?

## 22. Takeaway

- **400 Bad Request:** broad code for request issues, commonly used for **invalid JSON syntax or malformed requests**. May also be used by an API for validation if policy defines it that way.
- **415 Unsupported Media Type:** endpoint **does not support the request's content format or content coding**. A body that looks like JSON will not help if the declared Content-Type is rejected.
- **422 Unprocessable Content:** server understands the content type and syntax, yet **cannot process instructions within the content**. Useful for schema/domain validation, though **not required to replace 400 for all validation**.
- **Content-Type** describes the outgoing body; **Accept** describes the desired response representation. Never confuse **415** with **406**.
- **413** handles oversized content; **409** handles state conflicts; **412** handles failed HTTP preconditions; **401/403** handle authentication/authorization.
- A solid API contract pairs **status + machine-readable error code + metadata + examples + tests**, not a bare “invalid request” string.
- 400/415/422 errors normally require **fixing the request**, not increasing timeouts or retrying indefinitely; for write operations, still enforce **idempotency and commit certainty**.
- **Classification is part of compatibility**. Never silently alter status codes, media types, or error schemas once clients depend on them.

**Standard references:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (400, 406, 413, 415, 422, and content semantics), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [RFC 8259 — JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0). In practice, always cross-check these principles against the contract your system actually publishes and implements.