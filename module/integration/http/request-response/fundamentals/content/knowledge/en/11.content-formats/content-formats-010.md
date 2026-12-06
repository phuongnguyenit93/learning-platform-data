# Validating Content Type, Schema, and Size Limits Before Processing

An HTTP endpoint can receive a message with valid transport syntax whose **body is in the wrong format**, **data violates the contract**, or **payload is too large to process safely**. For instance, a client declares `application/json` yet sends HTML, sends syntactically valid JSON with `quantity=-100`, or sends a tiny compressed body that expands to hundreds of megabytes after decompression. If the server detects this only after parsing the whole payload or writing to the database, the system can waste resources, emit confusing errors, or process invalid business logic.

This lesson belongs to the **Content and Formats** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the HTTP request–response journey across URL, method, status code, headers, body, protocol version, and connection, we will design **fail-fast validation** in the proper layer order: media type and content coding → byte length/limits → content syntax → schema → business constraints and authorization. Hands-on sections include JSON Schema, Java, JavaScript, and `curl` examples, plus choosing the right HTTP error codes.

## 1. Why Validate Before Business Processing?

Suppose an order creation API expects:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

The receiver can encounter varied situations:

| Received request | Issue | Detection layer |
|---|---|---|
| `Content-Type: text/html` with HTML | Wrong media type for a JSON-only endpoint | Header check |
| `Content-Type: application/json` but body `<p>Hi</p>` | Header and actual syntax mismatch | JSON parser |
| JSON `{"sku":"P-42","quantity":"2"}` | `quantity` is a string, not an integer | Schema/type check |
| JSON `{"sku":"P-42","quantity":-1}` | Properly typed integer that is out of bounds | Schema/validation |
| JSON with `quantity=2` but SKU does not exist | Schema-valid data failing business rules | Business validation |
| JSON tens of MB long | May exceed allowed request size | Byte limit |
| Tiny KB-sized JSON nested extremely deep | Exhausts parser/stack | Parser limits |
| Small gzip body expanding to gigabytes | Resource amplification | Decompressed size limit |

No single check solves everything. **Enforce resource bounds while reading and parsing**, and reject mistyped, malformed, or unauthorized data before triggering side effects.

### Pipeline Model

```mermaid
flowchart TD
    A["Incoming HTTP request"] --> B["Route, method, auth, and header limits"]
    B --> C{"Supported Content-Type and coding?"}
    C -->|No| D["415 or matching error"]
    C -->|Yes| E["Reject declared size; count bytes while streaming"]
    E --> F{"Exceeds limit?"}
    F -->|Yes| G["413 Content Too Large"]
    F -->|No| H["Bounded content decoding"]
    H --> I["Media-type parser with depth limits"]
    I --> J{"Valid syntax?"}
    J -->|No| K["400 Bad Request (per contract)"]
    J -->|Yes| L["Schema + types + lengths + constraints"]
    L --> M{"Satisfies schema?"}
    M -->|No| N["400 or 422 per contract"]
    M -->|Yes| O["Data authorization + business rules"]
    O --> P["Execute and return response"]
```

The diagram shows **logical order**. In practice, servers/frameworks may check some conditions concurrently or earlier. For instance, authenticating before reading large bodies avoids waste, though some systems must read part of the body to verify a signature. What matters is having **limits at every layer** and clear rejection policies.

## 2. Read `Content-Type` Correctly Before Choosing a Parser

`Content-Type` describes **the media type of the representation**. Example:

```http
Content-Type: application/json
```

A JSON-only endpoint can inspect `type/subtype` before passing bytes to a JSON parser. If a client sends:

```http
Content-Type: application/xml
```

while the endpoint does not support XML, the typical choice is returning **`415 Unsupported Media Type`**, instead of trying to parse XML with a JSON parser or guessing the format.

### Request `Content-Type` Differs from `Accept`

| Header | Who sends it? | Question answered |
|---|---|---|
| Request `Content-Type` | Client | “What format is the body I am sending?” |
| Request `Accept` | Client | “What format do I want for the response?” |
| Response `Content-Type` | Server | “What format is the body I am actually returning?” |

A client can send JSON and request HTML, or send multipart and request JSON. Therefore, **never use `Accept` to decide how to parse the request body**.

If the server cannot produce a response matching `Accept` and chooses to reject under content negotiation, the common code is **`406 Not Acceptable`**. That is a **response format** issue, distinct from `415` on the request.

### Media Types and Parameters

```http
Content-Type: text/plain; charset=utf-8
```

The media type is `text/plain`; `charset=utf-8` is a parameter. `type/subtype` and parameter names are case-insensitive. Parsers must respect parameter and quoted-string syntax instead of blindly splitting on `;` or `=` in every situation.

For JSON:

```http
Content-Type: application/json
```

JSON exchanged across systems per RFC 8259 uses UTF-8; the `application/json` registration **does not define a `charset` parameter**. Do not require `charset=utf-8` as a mandatory condition for JSON requests. If legacy clients send extra parameters, establish a documented compatibility policy rather than silently guessing.

Media types with a `+json` suffix such as `application/problem+json` or `application/vnd.example.order+json` use JSON syntax, yet **do not necessarily share the same schema or business semantics**. Accept only the media types published by the endpoint; do not blindly accept all `*+json` types just because a JSON parser can read them.

### When `Content-Type` Is Missing or Conflicting

If an endpoint requires JSON and a request carries a body without `Content-Type`, the server has no format commitment from the client. It can **reject per contract** instead of guessing from a `{` character; the exact status code depends on conditions and server design.

If the header contains malformed syntax, conflicting duplicates, or a disallowed media type, handle it explicitly so proxies, web servers, and the application do not **interpret data differently**. Standard HTTP parsing belongs at the protocol layer; do not “patch” ambiguous headers in business code by guessing.

## 3. Checking Media Type Does Not Mean Trusting the Body

Suppose a request declares:

```http
Content-Type: application/json

<html>Not JSON</html>
```

The header is **the sender's declaration**, not proof of a valid body. The server must still parse JSON and validate the schema before processing.

Similarly, an upload:

```http
Content-Type: image/png

[non-PNG bytes]
```

The server cannot conclude it is a safe PNG purely from `Content-Type` or the filename `avatar.png`. Actual format verification using an appropriate library is needed when required by the domain, alongside size limits and allowed file types.

**Distinguish three questions:**

1. Does the header declare a **supported media type**?
2. Do the actual bytes match **the syntax/format** of that media type?
3. Does the parsed content satisfy **the schema, business rules, and permissions**?

All three answers can differ. Even matching leading “magic bytes” **does not prove the entire file is valid or safe**; length and structure must be verified per the true format.

## 4. Before Reading the Body: `Content-Length` Is Only a Signal

An HTTP request may include:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 1048577
```

If an API allows at most **1 MiB = 1,048,576 bytes** of JSON, a request declaring `1,048,577` bytes can be rejected **before buffering the entire body** with `413 Content Too Large`.

However:

- `Content-Length`, when valid and applicable, reports **the content byte count** per HTTP semantics; not Unicode character count and not JSON field count.
- The header may be **absent**. HTTP/1.1 has other framing mechanisms; HTTP/2 and HTTP/3 transport bodies via frames.
- Clients can stream data; the server must **count actual bytes while reading**, not rely solely on the declared value.
- A `Content-Length` conflicting with framing or other HTTP headers is a **protocol and security issue**; let standard HTTP servers/proxies handle it rather than guessing byte counts in business code.
- `Content-Length: 0` does not mean JSON `null`. It reports a 0-byte body—meaning **there is no JSON document** to parse.

Some servers terminate or close the connection when rejecting an oversized body. Clients must handle cases where an error arrives or the connection drops before the entire body finishes sending.

### `Content-Length` Does Not Replace Stream Limits

Do not write only:

```java
// INSUFFICIENT: Content-Length may be absent or the request may stream more data.
if (contentLength <= maxBytes) {
    processEverything();
}
```

Instead, **enforce byte limits while reading**, even when `Content-Length` is missing or when using framing that does not rely on declared length. Configure limits at both proxy/server layers and where the application consumes the body so no gap leaves the backend exposed.

## 5. Defining “Maximum Size” Across Multiple Dimensions

A single number like “max request = 10 MB” is usually **not enough**. You may need at least these limits:

| Limit type | Sample endpoint policy | Purpose |
|---|---|---|
| Total HTTP body bytes | 1 MiB for JSON requests | Block oversized requests |
| Decompressed bytes | 2 MiB | Block amplified compressed payloads |
| JSON property count | Not exceeding a published threshold | Prevent massive objects |
| JSON/XML nesting depth | Max 64 nested levels | Reduce parser/stack risk |
| String length | SKU max 64 chars per schema | Protect data contract |
| Array element count | Max 100 order lines | Control business/CPU cost |
| Multipart part count | Max 10 parts | Prevent multipart parser overload |
| Size per file | e.g., max 5 MiB | Manage storage and file processing |
| Header count and length | Per server/proxy configuration | Reduce header flooding risk |
| Body receive duration | Timeout per endpoint type | Stop very slow connections |
| Total concurrent resources | Session/connection/upload limits | Protect system under high concurrency |

These thresholds are **illustrative**, not HTTP-mandated limits. An avatar upload endpoint and a bulk import endpoint may require completely different budgets.

### Bytes, Unicode Characters, and Data Elements Are Three Different Units

For example, `"Cà phê"` has six Unicode code points, yet accented characters in UTF-8 take multiple bytes. A JSON body also contains quotes, property names, escapes, and delimiters.

- **Byte limits** protect transport and memory.
- **String length limits** serve contracts, validation, and storage.
- **Element/structure count limits** protect CPU, stack, and business logic.

**Do not replace byte limits with Java's `String.length()`.** `String.length()` counts UTF-16 code units, not UTF-8 bytes and not always Unicode code points.

## 6. Compressed Bodies: Limit Before and After `Content-Encoding`

A request may declare:

```http
POST /api/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip

[gzip bytes of JSON]
```

If the endpoint supports gzip request bodies, the processing flow is:

```text
Transmitted and potentially content-encoded body bytes
    ↓ HTTP framing and input byte limit
Gzip bytes
    ↓ Decode Content-Encoding: gzip (bounded)
Uncompressed UTF-8 JSON bytes
    ↓ JSON parser (depth/size limits)
JSON value
    ↓ Schema and business validation
Permitted data to process
```

**`Content-Encoding: gzip` is not `Content-Type: application/gzip`.** The former indicates the representation was content-coded; the latter indicates the body is a **gzip file** that the application may wish to store as a data format.

### Decompression Bombs

A small compressed payload can decompress into massive data. Therefore:

1. Limit **encoded/compressed request bytes**.
2. Limit **produced decompressed bytes**.
3. Limit duration, CPU, and amplification ratio if needed.
4. Stop decompressing immediately once the limit is exceeded; never decompress everything first and check afterward.
5. If the endpoint does not support a sent content coding, return an unsupported error at the right layer; `415 Unsupported Media Type` can also apply to unsupported request content codings.

Do not enable automatic decompression at a layer and then **forget** to configure limits in that layer. A backend checking bytes only after a proxy decompressed them can still allow resource exhaustion on the proxy.

## 7. Choose the Parser Based on the Actual Media Type

Suppose an endpoint accepts only JSON:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{"sku":"P-42","quantity":2}
```

After media type and size checks, the JSON parser must verify **syntax**. Examples that are not valid JSON:

```javascript
// Examples that are NOT standard JSON:
{sku: "P-42", quantity: 2} // Unquoted property names
{"quantity": 2,}           // Trailing comma
{'quantity': 2}            // Single quotes
{"quantity": 2 /* note */} // Comments
```

Do not invoke a JSON parser directly on a `text/html` body merely because the request URI is `/api/orders`; use the right parser for HTML or XML if the endpoint supports them. Conversely, do not feed a JSON body to a form parser simply because it contains `=` or `&`.

### Syntactically Valid JSON Is Not Necessarily Schema-Valid

```json
{"sku":"P-42","quantity":"2"}
```

The JSON parser reads it. Yet `quantity` is a **string**, whereas the contract may require an **integer**.

```json
{"sku":"P-42","quantity":-3}
```

Syntactically valid as well. However, the value may violate a positive-quantity rule.

This is the boundary between **successful parsing** and **successful validation**. If a mapper silently coerces `"2"` into the number 2, the system may be applying a coercion policy not authorized by the contract.

### One JSON Document, Not Multiple Concatenated Documents

If the contract expects a single JSON body, reject input like:

```text
{"sku":"P-42","quantity":2}
{"sku":"P-43","quantity":3}
```

These are two consecutive JSON objects, **not a single valid JSON document** for typical request contracts. A streaming parser might read the first object and leave the second behind; check for **trailing tokens** or parse a single document verifying end-of-input.

If an API genuinely uses NDJSON or JSON streams, declare a dedicated media type/contract and limit **both individual records and total data**.

## 8. Schemas Define Data Shape

A schema is a verifiable description of **structure, types, and constraints** of a representation. For JSON, a common choice is JSON Schema.

Sample order creation request contract:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["sku", "quantity"],
  "properties": {
    "sku": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "note": {
      "type": "string",
      "maxLength": 500
    }
  },
  "additionalProperties": false
}
```

Under this illustrative schema:

- `sku` and `quantity` are required properties.
- `sku` must be a non-empty string, up to 64 characters per JSON Schema's counting rules.
- `quantity` must be an integer between 1 and 100 inclusive.
- `note` is optional; **if present**, it must be a string of at most 500 characters. `null` is invalid unless explicitly allowed by the schema.
- `additionalProperties: false` rejects undeclared properties.

Both requests:

```json
{"sku":"P-42","quantity":2}
```

and:

```json
{"sku":"P-42","quantity":2,"note":""}
```

conform to the schema above, because `note` is optional and an empty string satisfies `maxLength <= 500`. If the domain rejects blank notes, add `minLength: 1` or another validation rule.

### Schemas Do Not Replace Byte Limits

`maxLength` in JSON Schema counts string length per schema definition (Unicode units), **not total HTTP body bytes**. Escaped characters in JSON can also make wire size differ from parsed string length.

`maxItems` or `maxProperties` help bound structure, yet they do not replace **streaming byte limits**, timeouts, and parser constraints. Enforce both types of controls.

### Unknown-Field Policies and API Compatibility

`additionalProperties: false` keeps contracts strict but can affect extensibility: if newer clients send extra fields, older servers reject them. When designing versioning, decide:

- Reject unknown fields to catch typos and unexpected inputs?
- Or ignore unknown fields to improve forward/backward compatibility?

There is no single mandatory choice for all APIs. **Even when accepting unknown fields, never bind them directly to privileges or sensitive attributes.** Use DTOs/field allowlists and guard against mass assignment.

## 9. From Schema to Business Validation and Authorization

A structural schema can confirm that `quantity` is a positive integer. Yet it does not know whether the SKU is in stock or whether the caller is allowed to order the product.

Example request:

```json
{"sku":"P-42","quantity":2}
```

The following checks belong to different layers:

| Check type | Example | Outcome on failure |
|---|---|---|
| JSON syntax | Missing `}` | Parser error |
| Schema/type | `"quantity":"2"` | Type mismatch |
| Field constraint | `"quantity":-2` | Out of range |
| Data reference | SKU `P-42` absent from catalog | Invalid data state / app condition |
| Authorization | Caller lacks permission to order for another account | Permission error |
| Concurrency | Stock depleted by an earlier concurrent request | Conflict or business rule failure |
| Duplicate prevention | Client retries an order-creation POST twice | Requires idempotency policy if needed |

Do not validate **only on the client**; JavaScript running in a browser can be bypassed or modified. The server must re-validate every constraint affecting data, permissions, and resources.

Likewise, never treat DTO deserialization as authorization. Valid JSON containing `{"isAdmin":true}` must still be blocked if that field is outside the request contract or the caller lacks permission to change it.

## 10. Null, Missing, Empty Strings, and Numeric Types in Schemas

Four different payloads:

```json
{}
```

```json
{"sku":null,"quantity":2}
```

```json
{"sku":"","quantity":2}
```

```json
{"sku":"P-42","quantity":0}
```

Against the schema in section 8:

- `{}` fails because two required fields are missing.
- `sku:null` fails because `sku` must be a string.
- `sku:""` fails because of `minLength: 1`.
- `quantity:0` fails because of `minimum: 1`.

**An absent property differs from a property set to `null`**; `required` in JSON Schema checks presence, whereas `type` and other keywords check the value. If a field may be null, the schema must state so explicitly, e.g. `"type": ["string", "null"]` where appropriate.

### Exact Numbers and Datetimes

For money, JSON Schema `"type":"number"` does not guarantee all clients use exact decimals; specify currency units, scale, bounds, and representation (`integer minor units` or `decimal string` if chosen by the contract).

For timestamps like `"2026-11-29T09:00:00Z"`, you can use `"format":"date-time"` with a JSON Schema validator configured for **format assertion**. Note that in certain vocabularies/schema drafts, `format` may be treated only as an **annotation** unless assertion is enabled. Application-layer checks for offset, time zone, valid ranges, and business rules remain necessary.

### Deeply Nested Structures

A JSON document can pass every per-field schema rule yet overload resources before schema validation finishes. Enforce parser depth, element count, string length, and total body bytes **while parsing**, without waiting until a complete object graph is constructed.

## 11. For XML, Forms, and Multipart: Limits Must Match the Format

Validating content types does not mean pushing every body into a JSON parser. Each media type needs its own controls.

### XML

```http
Content-Type: application/xml

<order><sku>P-42</sku><quantity>2</quantity></order>
```

The XML parser must verify **well-formedness**; an XML schema like XSD can validate structure and types. For external XML input, configure parsers to restrict/disable external entities, DTDs, and unnecessary resource fetching to mitigate **XXE** and entity-expansion attacks.

Values like `<quantity>2</quantity>` are text at the XML syntax level; converting them to integers follows schema/application logic. Size, depth, and node-count limits remain vital.

### Form URL-Encoded

```http
Content-Type: application/x-www-form-urlencoded

sku=P-42&quantity=2
```

Form parsers must percent-decode and decode charsets appropriately while **limiting pair count and name/value lengths**. After parsing, `quantity` starts as the string `"2"`; the application converts it to an integer per contract and validates it.

Duplicate names like `role=user&role=admin` can cause discrepancies if proxies, frameworks, and business code pick different occurrences. Specify when multiple values are valid; reject unexpected duplicates for single-valued fields.

### Multipart Upload

```http
Content-Type: multipart/form-data; boundary=DemoB7

--DemoB7
Content-Disposition: form-data; name="description"

Ảnh sản phẩm
--DemoB7
Content-Disposition: form-data; name="file"; filename="avatar.png"
Content-Type: image/png

[raw PNG bytes]
--DemoB7--
```

This is a **structural illustration**; real multipart uses CRLFs and actual file bytes instead of placeholders.

Limits to enforce include:

1. Total multipart request bytes, including delimiters and part headers.
2. Maximum **part count**.
3. Size and processing time **per part/file**.
4. Length limits on part names, `filename`, and part headers.
5. In-memory/temp-file limits and disk storage quotas.
6. Verification of actual file type/format when required by business rules.
7. Filename/path-traversal protections; server-managed storage names.

`multipart/form-data` requires the `boundary` parameter; if missing or mismatched with the body, the parser will fail. **Never convert the entire multipart body to a UTF-8 `String`** to split binary files.

## 12. Defending Against Spoofed Files and Unsafe Data

Suppose a client sends:

```http
Content-Disposition: form-data; name="file"; filename="photo.png"
Content-Type: image/png

[bytes of an executable or another format]
```

Both `filename` and the part's `Content-Type` are sender-declared. To protect uploads:

- Use a business-appropriate **format allowlist**, not just file-extension checks.
- Inspect **byte signatures** and verify structure with a safe decoding library when needed. Magic bytes are only an indicator; they do not prove a file is harmless.
- Limit byte sizes, processing times, image dimensions/pixels, PDF page counts, or CPU/RAM-heavy dimensions by file type.
- Never allow `filename` to determine absolute paths or parent directories; sanitize and generate distinct storage names.
- Never auto-execute files, macros, or scripts; process untrusted files in restricted environments per policy.
- When serving user-uploaded content back to browsers, configure proper media types, `Content-Disposition`, `X-Content-Type-Options: nosniff`, and suitable browser controls.
- Enforce resource limits **after decompression/decoding**: a small image or ZIP file can demand massive RAM or disk space during processing.

Distinguish **valid format** from **safe to use**. A valid PNG may still be too large to decode safely or contain policy-violating metadata; a valid PDF may still carry unwanted active content.

## 13. Layered Validation Architecture: Proxy, HTTP Server, Parser, Application

A practical design spans multiple layers:

```text
Client
   │
   ▼
Reverse proxy / API gateway
   ├─ Header/request size limits, timeouts, rate limits
   └─ Basic routing/auth policies
   │
   ▼
HTTP server / framework
   ├─ Standard request-line/header/framing parsing
   ├─ Stream body, reject oversized uploads
   ├─ Handle content coding if supported
   └─ Select parser from Content-Type
   │
   ▼
Parser + schema validator
   ├─ Check syntax/media subtype
   ├─ Limit depth, element count, size
   └─ Check fields/types/required/ranges
   │
   ▼
Application
   ├─ Resource-level authorization
   ├─ Business, reference, and conflict checks
   └─ Persist data / execute operation
   │
   ▼
HTTP response status + Content-Type + body per contract
```

Do not rely **solely** on a single limit at the API gateway while leaving the backend accepting unbounded bodies: internal call paths, proxy config changes, or proxy decompression can bypass that safeguard.

Conversely, checking only inside a controller after the framework already bound the entire body into an object can be **too late** for large requests. Place limits at the layer that actually consumes bytes and allocates memory.

### When to Stop Receiving Data?

If the media type is already known to be unsupported or `Content-Length` exceeds the limit, the server can reject early. However, the client may have already started sending the body and connection state can be subtle. Let the HTTP server/framework handle **draining, closing the stream/connection, or aborting the request** safely; do not hand-roll HTTP framing.

`Expect: 100-continue` in HTTP/1.1 lets a client check with the server before sending a large body:

```http
POST /api/import HTTP/1.1
Host: api.example.test
Content-Type: application/json
Expect: 100-continue
Content-Length: 10485760
```

The server can evaluate conditions and return a final `413` or `415` response instead of `100 Continue`. Yet this mechanism **does not guarantee** the client has not sent body bytes yet; implementations and timings vary. `100 Continue` is also merely an **interim** response, not confirmation that the import succeeded.

## 14. Choosing the Right Status Code for Each Error Type

| Status | Meaning and common scenarios |
|---|---|
| `400 Bad Request` | Malformed request syntax or unreadable per server expectations, e.g., malformed JSON |
| `401 Unauthorized` | Request lacks valid authentication credentials; named Unauthorized yet relates to authentication |
| `403 Forbidden` | Server understands the request but refuses due to permissions/policy |
| `406 Not Acceptable` | Cannot produce a response representation matching `Accept` media ranges and server chooses to reject |
| `409 Conflict` | Conflicts with the current state of the target resource |
| `411 Length Required` | Server requires a valid Content-Length per endpoint conditions |
| `413 Content Too Large` | Request content exceeds server-accepted limit |
| `414 URI Too Long` | URI/request target is too long |
| `415 Unsupported Media Type` | Request media type or content coding is unsupported |
| `422 Unprocessable Content` | Media type and syntax are understood, yet contained instructions cannot be processed |
| `429 Too Many Requests` | Request count/rate limit exceeded |
| `431 Request Header Fields Too Large` | Header fields are too large |
| `500 Internal Server Error` | Unexpected server failure; should not be the default for expected input errors |

**There is no single mandatory mapping between every schema error and `400`/`422` across all APIs.** For example, one API uses `400` for missing required fields; another distinguishes syntax errors (`400`) from data constraint errors (`422`). What matters is publishing the rules and staying consistent.

The name `413 Content Too Large` is modern HTTP Semantics terminology; many older docs say `413 Payload Too Large`. Both refer to code `413`.

### Example Response When Sending the Wrong Media Type

Request:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: text/plain

sku=P-42&quantity=2
```

Response might be:

```http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Unsupported Media Type",
  "status": 415,
  "detail": "This endpoint accepts application/json."
}
```

This is a Problem Details (RFC 9457) error body, not a created order. **Error responses can have a different media type from the request.** Clients must inspect the actual response status and `Content-Type` before invoking a parser.

### Example Response When Exceeding Size Limits

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Content Too Large",
  "status": 413,
  "detail": "Maximum request body size is 1048576 bytes."
}
```

The limit in this example is an endpoint-specific policy. If a limit is temporary and semantics fit, the server may include `Retry-After` per HTTP semantics; not every `413` can be resolved simply by resending the exact same body.

## 15. Java: Reading an `InputStream` with a Byte Limit

To illustrate a size-guard layer, the Java code below reads **at most 1 MiB** from an `InputStream`. It can be used for small JSON bodies after the HTTP server has handled framing and—if applicable—content coding per policy.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

public final class BoundedBodyReader {
    private static final long MAX_BYTES = 1024L * 1024L;

    public static byte[] readJsonBody(InputStream input) throws IOException {
        try (ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            long total = 0L;
            int count;

            while ((count = input.read(buffer)) != -1) {
                if (count > MAX_BYTES - total) {
                    throw new BodyTooLargeException(
                        "JSON body exceeds " + MAX_BYTES + " bytes"
                    );
                }
                output.write(buffer, 0, count);
                total += count;
            }
            return output.toByteArray();
        }
    }

    public static class BodyTooLargeException extends IOException {
        public BodyTooLargeException(String message) {
            super(message);
        }
    }
}
```

Properties of this code:

- **Counts bytes while reading** instead of trusting `Content-Length` alone.
- Stops when the limit is exceeded, avoiding unbounded allocation in RAM.
- Suitable only for **small JSON**; for very large endpoints, use a bounded streaming parser instead of `ByteArrayOutputStream`.
- Does not emit HTTP statuses directly; the HTTP/controller layer must catch `BodyTooLargeException` and respond per contract, typically `413`.
- Does not manage aborting the connection or draining remaining body bytes; that belongs to the HTTP server/framework.
- If the `InputStream` was already **decompressed** by the framework, this limit applies to **decompressed bytes**; a wire-byte limit is still needed at an earlier layer.

**Order matters:** do not call `readAllBytes()` on a large request body and check `length` afterward. By then, the data may have already exhausted memory before rejection.

## 16. Java and Jackson: Validating JSON Syntax, Types, and Schema

The Java JDK does not include a built-in JSON Schema validator. The example below uses **Jackson Databind** (an external library) to illustrate parsing JSON and validating several basic constraints. This is **not** a full implementation of the JSON Schema from section 8.

```java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;

public class OrderBodyValidator {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static JsonNode validate(byte[] body) throws IOException {
        try (JsonParser parser = MAPPER.createParser(body)) {
            JsonNode root = MAPPER.readTree(parser);

            if (root == null || parser.nextToken() != null) {
                throw new IllegalArgumentException(
                    "Expected exactly one JSON value"
                );
            }
            if (!root.isObject()) {
                throw new IllegalArgumentException(
                    "Request root must be an object"
                );
            }

            JsonNode sku = root.get("sku");
            JsonNode quantity = root.get("quantity");

            if (sku == null || !sku.isTextual()
                    || sku.textValue().isBlank()
                    || sku.textValue().length() > 64) {
                throw new IllegalArgumentException(
                    "sku must be a nonblank string within 64 UTF-16 units"
                );
            }

            if (quantity == null
                    || !quantity.isIntegralNumber()
                    || !quantity.canConvertToInt()
                    || quantity.intValue() < 1
                    || quantity.intValue() > 100) {
                throw new IllegalArgumentException(
                    "quantity must be an integer between 1 and 100"
                );
            }

            return root;
        }
    }
}
```

Key points to read carefully:

- The parser checks JSON syntax, and the code enforces **a single top-level value**, rejecting trailing tokens after the document.
- `quantity.isIntegralNumber()` verifies an integer type before converting to Java `int`, avoiding silent coercion of `"2"` or overflowing numbers.
- `sku.textValue().length()` in Java measures UTF-16 code units, as explicitly noted in the message. To match **JSON Schema `maxLength`** in Unicode code points, use a standard JSON Schema validator or appropriate counting.
- The code does not yet enforce `additionalProperties: false`, handle `note`, apply parser depth constraints, or verify permissions/SKU in a database. It is a **partial validation illustration**.
- In production, configure the parser/mapper and a compliant validator appropriately; enforce **byte, depth, and resource** limits before materializing a full `JsonNode` tree.

Pseudocode for HTTP-layer integration:

```text
on POST /api/orders:
  authenticate and check request Content-Type
  reject excessive Content-Length if reliably declared by HTTP layer
  boundedRead(bodyStream) or bounded streaming parser
  parse exactly one JSON document
  validate schema + field bounds
  check permissions, SKU, inventory
  only then execute order-creation transaction
  return status + Content-Type + JSON response per contract
```

### Body Edge Cases That Require Explicit Handling

- A **0-byte** JSON body is not JSON `null`; if the endpoint requires an object, reject explicitly.
- JSON `null` is a valid JSON value but fails a schema requiring `type: object`.
- JSON `{}` is syntactically valid but lacks `sku` and `quantity`.
- JSON string `"{...}"` differs from JSON object `{...}`.

## 17. Client-Side Validation: Early Feedback Without Replacing the Server

A JavaScript client can validate before sending to provide fast UI feedback:

```javascript
function validateOrder(order) {
  if (typeof order.sku !== "string"
      || order.sku.trim().length === 0
      || order.sku.length > 64) {
    throw new Error("Invalid SKU");
  }
  if (!Number.isInteger(order.quantity)
      || order.quantity < 1
      || order.quantity > 100) {
    throw new Error("Quantity must be between 1 and 100");
  }
}

async function submitOrder(order) {
  validateOrder(order);

  const json = JSON.stringify(order);
  const response = await fetch("/api/orders", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json"
    },
    body: json
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  return response.json();
}
```

This is **client-side** validation to improve UX, **not a final security boundary**. An arbitrary client can bypass it; the server must validate again.

The example also assumes successful responses always have a JSON body. If the API can return `204 No Content`, handle that status before `response.json()`. If the server returns an HTML error page or `application/problem+json`, the client must read the error response according to **the actual media type**.

For `FormData` uploads, do not manually set `Content-Type: multipart/form-data` without a boundary: let the browser set the header/boundary automatically. Checking `file.size` on the client is helpful yet **never replaces server limits**, and `file.type` is likewise client/metadata-supplied and insufficient to prove valid content.

## 18. Practicing with `curl`: Testing Rejection Cases

The `api.example.test` URLs are illustrative examples, not live endpoints. When practicing, substitute a server you control and compare against the endpoint contract.

### A. Valid JSON Request

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data-binary '{"sku":"P-42","quantity":2}'
```

Expected when accepted: success status per contract (e.g., `201 Created`) and response with the matching media type. Do not assume every server returns `201`.

### B. Sending a JSON Body with the Wrong Media Type

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: text/plain' \
  --data-binary '{"sku":"P-42","quantity":2}'
```

If the endpoint accepts only `application/json` and checks strictly, it may return `415`. Looking like JSON in bytes does not change the header's meaning.

### C. Right Media Type, Malformed JSON Syntax

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"P-42","quantity":2,}'
```

This is invalid JSON due to the trailing comma. An API may return `400 Bad Request` with parse error details.

### D. Valid JSON Syntax, Schema Failure

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary '{"sku":"P-42","quantity":"2"}'
```

`quantity` is a string instead of an integer; the status may be `400` or `422` depending on the API's rules.

### E. Absent Body While Declaring JSON

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary ''
```

The body contains no JSON document, even though the header advertises JSON. If the endpoint requires an object, it handles it as a missing-content or malformed request per contract.

### F. Testing Size Limits

Generate a **test file** larger than the endpoint's limit using an appropriate tool in your environment, then send it:

```bash
curl -i 'https://api.example.test/api/orders' \
  -H 'Content-Type: application/json' \
  --data-binary @oversized.json
```

Inspect the `413` response and server logs. Never run limit tests against production or send repeated oversized loads; test limits in a controlled environment. `--data-binary` preserves file bytes without fixing JSON syntax.

### G. Observing Responses

In a browser, open **Developer Tools → Network** and inspect:

- Method, request URL, status code, and redirects;
- Request `Content-Type` and `Content-Encoding`;
- Request/response sizes and form/raw payloads;
- Actual response `Content-Type`, not just the `Accept` sent;
- Error payloads, truncation signs, and timeouts.

Tools may display **already-decompressed or decoded** bodies, so do not rely solely on displayed character counts to assert wire byte sizes.

## 19. Design Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming valid `Content-Type` guarantees valid body | Parse errors, wrong data | Validate syntax and schema |
| Using `Accept` to parse request bodies | Wrong parser chosen | Rely on request `Content-Type` |
| Checking `Content-Length` only | Unannounced/unmeasured streams | Count bytes while reading |
| Limiting only compressed bytes | Decompression bombs | Limit decompressed bytes too |
| Buffering whole body before checking size | OOM, wasted RAM | Bounded stream/read/parser |
| Checking only string length | Deep arrays/massive objects still overload | Limit structure and CPU/time |
| Silently coercing `"2"` to integer without a contract | Masks client bugs, inconsistent behavior | Strict schema, explicit conversion rules |
| Ignoring unknown fields while binding directly to entities | Mass assignment | Request DTOs/allowlists |
| Checking only file extension | Spoofed files, processing risks | Verify actual format and decode limits |
| Hand-parsing multipart with `String.split` | Corrupted file bytes, wrong boundaries | Standard streaming multipart parser |
| Returning `500` for every client error | Prevents clients from diagnosing issues | Map status codes per error layer |
| Retrying POST blindly after timeout | Duplicate records created | Contract-defined idempotency, verify state |
| Treating JSON Schema as authorization | Unauthorized data reads/writes | Enforce per-resource/user permissions |
| Testing only the happy path | Boundary, null, 413, 415 bugs missed | Test negative cases and limits |

### Notes on Caching and Redirects

If a client requests `Accept: application/json` yet automatically follows a redirect to an HTML login page, the final response can be `text/html` with status `200`. Calling a JSON parser directly fails; that **is not necessarily a schema bug on the original endpoint**. When diagnosing, trace the `3xx`/`Location` chain, final status, and actual `Content-Type`.

Caches can also return a representation from the wrong variant if `Vary: Accept` is misconfigured on an endpoint using content negotiation. Whether data arrives from a cache or the origin server, the client must inspect the media type before deserializing.

## 20. Self-Check Exercises

**Question 1.** A client sends `Content-Type: application/json` with body `<h1>Hello</h1>`. Which step catches the error?

**Answer:** The media-type check may pass initially because the header declares JSON. The **JSON parser** detects that the body is not valid JSON syntax. Servers must never trust headers as proof of valid content.

**Question 2.** An endpoint allows at most 1 MiB. The client omits `Content-Length`. Should size checking be skipped?

**Answer:** No. You must still **count bytes while receiving** and reject when the limit is exceeded; HTTP framing may not rely on a declared `Content-Length`.

**Question 3.** A 100 KiB gzip request decompresses to 200 MiB. Is a 1 MiB raw-body limit enough?

**Answer:** No. You must limit decompressed bytes and decompression resources; otherwise a decompression bomb can occur.

**Question 4.** Can JSON `{"sku":"P-42","quantity":"2"}` be parsed? Does it pass a schema requiring an integer?

**Answer:** It parses as JSON; it **fails** a schema requiring an integer because `"2"` is a string.

**Question 5.** What does `additionalProperties: false` in JSON Schema help with? What is its drawback?

**Answer:** It rejects fields outside the schema, catching unexpected input; however, it can cause older servers to reject newly added fields and requires a clear versioning policy.

**Question 6.** A file is named `avatar.png` with part `Content-Type: image/png`. Is that sufficient proof the file is valid?

**Answer:** Not yet. Name and header are client-supplied; inspect bytes/format, enforce size limits, and handle safely per business needs.

**Question 7.** A `multipart/form-data` request has a 6 MiB total body containing a 5 MiB file and other parts. Can `Content-Length` say just 5 MiB?

**Answer:** No. `Content-Length`, when describing the body, must reflect **all** multipart bytes, including delimiters, part headers, CRLFs, and data.

**Question 8.** How do `415` and `406` differ?

**Answer:** `415` means the server does not support the **request's media type/content coding**. `406` concerns a **response representation** that fails to satisfy the preferences sent in `Accept` when the server chooses to reject.

**Question 9.** Can all schema validation errors be handled with `500 Internal Server Error`?

**Answer:** No, that is inappropriate. Expected invalid input typically calls for `4xx` codes per contract, such as `400` or `422`; `500` is for unexpected server failures.

**Question 10.** Why check authorization after the body passes schema validation?

**Answer:** Because valid syntax and data types **do not prove** the caller is permitted to create or modify the resource. Authorization and business rules are independent checks.

## Key Takeaways

- **Fail fast in layers:** media type/content coding → byte limits → parser → schema → business rules and authorization. Headers and schemas **do not replace each other**.
- **Request `Content-Type`** selects the parser; `Accept` requests the **response** format. Check response status and actual media type before deserializing.
- Size limits must operate **while streaming**, even without `Content-Length`. For compressed content, limit **both compressed and decompressed bytes**.
- JSON Schema checks fields, types, required keys, min/max, and structure; domain validation, authorization, and guards against overly deep/large inputs remain essential.
- XML, forms, and multipart have distinct risks: XXE, duplicate names, bad boundaries, spoofed files, and huge files. Use standard parsers with appropriate limits.
- Choose clear HTTP errors: commonly **`400` (syntax), `413` (too large), `415` (media type/coding), `422` (unprocessable), `406` (response negotiation)**, with explicit rules published in the API contract.

### References

- [RFC 9110 — HTTP Semantics: Content-Type, Content-Length, status 413/415/422](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1: Message Framing](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 7578 — Returning Values from Forms: multipart/form-data](https://www.rfc-editor.org/rfc/rfc7578.html)
- [JSON Schema: Draft 2020-12](https://json-schema.org/draft/2020-12)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP — XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html)
- [Java SE 17 — InputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/InputStream.html)
- [Jackson Databind documentation](https://github.com/FasterXML/jackson-databind)
