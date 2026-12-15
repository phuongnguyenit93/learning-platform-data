# Content-type validation: verifying media types for APIs and JSON to prevent parser confusion

> **Chapter:** APIs and JSON  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Content-type validation — inspecting and enforcing the body format an API actually supports, consistently across gateway, middleware, parser, and business logic; preventing untrusted data from being parsed by an unintended interpreter. This is one defense layer within injection prevention, **not a substitute for schema validation, parameterization, authorization, or resource controls**.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **HTTP `Content-Type`**, **`Accept`**, **`Content-Encoding`**, **MIME/media types**, **charset**, actual wire bytes, and business schemas.
2. Explain how an API accepting overly broad media types or auto-"guessing" parsers creates **parser confusion**, silently opens XML/YAML/form/multipart decoders, or bypasses input checks.
3. Design **per-endpoint** media-type allowlists, parse headers according to proper grammar, and define clear rules for parameters, vendor `+json`, duplicate/malformed `Content-Type`, and absent bodies.
4. Return contract-compliant status codes: `415 Unsupported Media Type` when the request representation is unsupported; `400` for syntactically invalid JSON; `413` for oversized bodies; `422` for schema/semantic validation failures if chosen by API convention.
5. Place media-type checks **before parsers and side effects**, pairing them with body-byte caps, decompression policies, and safe JSON parsing.
6. Apply examples in **Node.js/Express**, **Python/FastAPI**, and **Java/Spring**, understanding the exact safety scope of each pattern.
7. Handle special flows: JSON webhooks, raw-body HMAC verification, JSON Patch, GraphQL over HTTP, multipart file uploads, HTML/form clients, legacy `text/plain`, and compressed requests.
8. Distinguish request `Content-Type` validation from **response `Content-Type`/`nosniff`**, **CORS/CSRF**, and **file signature/type inspection**.
9. Design an end-to-end test matrix through reverse proxies/frameworks covering case sensitivity, parameters, charsets, duplicate headers, missing headers, mismatched bytes, decompression, and parser mismatches.

## 1. What is `Content-Type`?

The HTTP `Content-Type` header describes the **media type of the representation** carried in the message body. Example:

```http
POST /api/orders
Content-Type: application/json

{"productId":"p-1001","quantity":2}
```

The header states what the client **claims** the body is—JSON. It does not prove the bytes actually form valid JSON, much less that fields are valid or the caller is authorized to create an order.

### 1.1. Four distinct questions

| Question | Control layer | Example |
|---|---|---|
| In **which format** does the client want the server to read the body? | `Content-Type` and endpoint media-type allowlist | `application/json` |
| Do the bytes match **that format's syntax**? | JSON/XML/form parser | `JSON.parse` |
| Does the data match **schema/types/business limits**? | Runtime schema validation | `quantity` is an integer within range |
| Is the caller **authorized to perform the operation**? | Authentication/authorization | User belongs to `productId`'s tenant |

Each layer catches a different failure class. Syntactically valid JSON never proves the data is safe to concatenate into SQL, render as HTML, use as a filename, or pass to a shell command.

### 1.2. HTTP headers are client claims, not trust signals

A caller can send:

```http
POST /api/orders
Content-Type: text/plain

{"productId":"p-1001","quantity":2}
```

The body looks like JSON, yet the header says `text/plain`. If the endpoint accepts only JSON, the app should **reject unsupported media types**, rather than sniffing bytes and parsing as JSON to be "helpful".

Conversely:

```http
POST /api/orders
Content-Type: application/json

productId=p-1001&quantity=2
```

The header claims JSON while the bytes look like form data. The server **must not fall back to a form parser** when JSON parsing fails. The proper response is a JSON syntax error per contract.

### 1.3. MIME types and media types

Media types follow the structure:

```text
type "/" subtype *( ";" parameter )
```

Examples:

- `application/json`: ordinary JSON.
- `application/problem+json`: JSON format for problem details.
- `application/merge-patch+json`: JSON Merge Patch, with **different semantics** from ordinary JSON objects.
- `application/json-patch+json`: JSON Patch, containing an operation list rather than an arbitrary object update.
- `application/x-www-form-urlencoded`: URL-encoded form data.
- `multipart/form-data; boundary=...`: multipart, requiring a boundary to separate parts.
- `text/plain; charset=utf-8`: plain text.
- `application/xml` or `text/xml`: XML when an endpoint genuinely supports it.

**Every accepted media type must map to its own parser and schema**, not merely share handling because multiple formats "carry similar fields".

## 2. `Content-Type` vs. `Accept` and `Content-Encoding`

### 2.1. `Content-Type` describes the request's representation

For example, `POST /api/orders` expects JSON:

```http
Content-Type: application/json
```

If `application/xml` is sent to that endpoint without XML support, the response should be `415 Unsupported Media Type`.

### 2.2. `Accept` states the response format the client wants

```http
Accept: application/json
```

`Accept` is **not** proof that the request body is JSON. A client may submit form data while requesting a JSON response:

```http
POST /api/login
Content-Type: application/x-www-form-urlencoded
Accept: application/json

username=demo&password=example
```

If response negotiation finds no suitable representation, a server may return `406 Not Acceptable` per contract. **Never return 406 for unsupported request `Content-Type`**—that is 415's role.

### 2.3. `Content-Encoding` describes byte transformations like gzip

```http
POST /api/orders
Content-Type: application/json
Content-Encoding: gzip
```

Here the body is gzip-compressed, and **after decompression** the representation is JSON. The server must:

1. Accept only policy-approved encodings (e.g., `identity`, or `gzip` when explicitly supported).
2. Cap both **compressed bytes** and **decompressed bytes** to prevent decompression bombs.
3. Never feed compressed bytes directly into the JSON parser.
4. Never let a proxy decompress once and the app decompress again inconsistently.
5. Reject unsupported encodings per contract; `415` can apply to unsupported content codings, and some apps include `Accept-Encoding` in responses per standard/scope.

**Note:** A client's `Accept-Encoding` indicates desired codings for the **response**; never use it to decide whether the request body is compressed.

### 2.4. `Content-Type` is not filename, extension, or body sniffing

A filename `invoice.json` does not prove the contents are JSON. Magic bytes or detectors help recognize certain file formats, yet **do not replace** HTTP endpoint `Content-Type` checks, parsers, and schemas.

In multipart uploads, the outer `Content-Type` is `multipart/form-data`, while individual parts carry their own `Content-Type`. Never compare `req.headers["content-type"] === "image/png"` to validate an image upload because the outer representation is not a raw image.

## 3. Threat model: where do servers go wrong trusting `Content-Type`?

### 3.1. Endpoints "supporting every format" for convenience

A controller tries:

```text
if JSON parsing fails -> try XML
if XML parsing fails -> try YAML
if YAML parsing fails -> try form
```

Each parser has its own grammar, types, resource behaviors, and risks. Falling back based on bytes instead of contract opens unintended paths:

- XML with DTD/entity resolution if the parser is unhardened.
- YAML with object tags/constructors if the loader is unsafe.
- Form decoders with distinct semantics for duplicate keys and array/object notation.
- Another parser coercing data into unexpected types, bypassing validation at another layer.
- A parser causing side effects before failing over to the next parser.

**Right approach:** each endpoint declares the exact media types it supports, mapping each type to **one configured parser** and specific schema; never try alternate parsers sequentially on syntax errors.

### 3.2. Gateway and application see different headers

Reverse proxies, API gateways, WAFs, CDNs, and application frameworks may:

- Merge, drop, or reject duplicate `Content-Type` headers.
- Normalize casing differently.
- Parse parameters, whitespace, and quoted strings differently.
- Decompress bodies or rewrite headers before forwarding.
- Run body-parser middleware in a different order than custom validation.

If the gateway sees `text/plain` while the app parses it as JSON, **two control layers disagree on representation**. This risk is broadly called *parser differential* or *parser confusion*. It is distinct from HTTP request smuggling (which primarily involves message framing disagreement), though HTTP-layer discrepancies can compound.

### 3.3. "Valid `Content-Type`" still does not protect injection sinks

Even with:

```http
Content-Type: application/json
```

and valid JSON:

```json
{"search":"name' OR '1'='1"}
```

the resolver/database layer **must still use parameterized queries**. Content-Type validation does not make strings SQL-safe, HTML-safe, shell-safe, or prompt-safe.

### 3.4. Mass assignment, type confusion, and polyglot data

An application may receive a JSON object with unexpected fields:

```json
{
  "displayName": "Mai",
  "isAdmin": true,
  "tenantId": "other-tenant"
}
```

There is no Content-Type flaw here. The vulnerability occurs if code **mass-assigns** the object onto a model holding privileged fields or omits schema/projection validation. Content-Type sits only at the outermost layer of the pipeline.

### 3.5. `Content-Type` is not authentication or authorization

If a user is authorized to POST JSON yet not authorized to update records in another tenant, **a valid Content-Type does not grant permission**. Authenticate callers, verify object-level authorization, and check per-field/action rights.

## 4. Define contracts per endpoint, not for "any JSON"

### 4.1. Appropriate media-type matrix

| Endpoint | Allowed request media types | Selected parser/schema |
|---|---|---|
| `POST /api/orders` | `application/json` | JSON parser + CreateOrder DTO |
| `PATCH /api/profile` | `application/merge-patch+json` if designed as JSON Merge Patch | Merge Patch semantics + per-field authorization |
| `PATCH /api/documents/:id` | `application/json-patch+json` if supporting JSON Patch | Operation list, path/op allowlist, authz |
| `POST /api/attachments` | `multipart/form-data` | Multipart parser, part/byte/filename/file-type limits |
| `POST /api/webhook/provider-x` | Media type specified by partner contract | Raw-bytes HMAC verification + matching parser/schema |
| `POST /api/graphql` | `application/json` and intentionally enabled transports | GraphQL request DTO + operation validation/cost budget |
| `POST /api/events/raw` | `application/octet-stream` **only if** business genuinely needs binary | Bounded byte parser + dedicated signature/schema |

Never accept `application/octet-stream` on a JSON endpoint just because "any bytes can be attempted as JSON".

### 4.2. Distinguish "JSON syntax" from "JSON semantics"

`application/merge-patch+json` and `application/json-patch+json` can both be parsed by a JSON parser, yet they **do not share data types or actions**:

- Merge Patch distinguishes absent properties from `null` per patch semantics.
- JSON Patch contains operations like `add`, `remove`, `replace` with `path`; without allowlisting field paths, clients can modify unauthorized fields.
- An order-creation API expects an object matching CreateOrder schema, never a JSON Patch operation array.

**Identical parser syntax does not imply identical endpoint contracts.**

### 4.3. Vendor `+json` media types

Structured syntax suffix `+json` indicates a JSON-based representation, such as `application/vnd.example.order+json`. Yet that **does not prove an API supports the semantics of every subtype ending in `+json`**.

Safe policy:

- Accept `application/json` when contracted.
- Add vendor media types **only by explicit enumeration** when supported by the API.
- Never write `if (subtype.endsWith("+json")) accept all` merely because they share a JSON parser.
- When supporting a `+json` family intentionally, enforce explicit validation and schema mapping rather than treating them all as equivalent to CreateOrder.

### 4.4. Endpoints without a request body

Some `GET` or `DELETE` endpoints take no body. A safe rule is **never inferring body presence from `Content-Type`**, and instead specifying clearly:

- Is a body permitted by contract?
- If not, requests carrying bodies are rejected per policy or handled deterministically per framework semantics.
- Never try parsing JSON based solely on `Content-Type` when no body exists.
- When a body is required, return a contract error on empty bodies after checking media type / body requirement.

HTTP messages can carry `Content-Type` with an empty payload; **never assume header presence implies non-empty bytes**.

## 5. Parsing `Content-Type` syntactically and consistently

### 5.1. Media types compare case-insensitively

Per media-type rules, type/subtype and parameter names are generally **case-insensitive**:

```http
Content-Type: Application/JSON
Content-Type: application/json
Content-Type: application/json; charset=UTF-8
```

These are **three distinct representations across three example requests**, not three simultaneous headers. If the contract permits UTF-8 JSON, treat them equivalently on media type—using a proper media-type parser rather than DIY splitting that mishandles quoted parameters or whitespace.

### 5.2. Never compare raw headers with plain string equality

```js
// INSUFFICIENT for an API allowing a charset parameter.
if (req.headers["content-type"] !== "application/json") {
  return res.status(415).end();
}
```

A client sending `application/json; charset=utf-8` may be valid under API policy yet get rejected above. Conversely, `includes("json")` accidentally accepts non-JSON types or malformed headers.

Parse `Content-Type` into:

```text
mediaType = application/json
parameters = { charset: "utf-8" }
```

Then validate against the **media-type allowlist** and **endpoint-supported parameters**.

### 5.3. Avoid `startsWith("application/json")`

```js
// DO NOT:
if (header.startsWith("application/json")) {
  parseAsJson(body);
}
```

This can match unregistered suffixes and mishandles casing, quoted parameters, and malformed syntax. Manual text checks easily diverge between middleware and the real parser.

**Good pattern:** use a library/framework media-type parser, compare parsed type/subtype, and enforce policies per parameter.

### 5.4. JSON and `charset`

JSON exchanged outside closed ecosystems must use **UTF-8** per current JSON specs. The `application/json` media-type registration **does not define a `charset` parameter to pick arbitrary encodings** the way some other media types do.

For legacy compatibility, some clients send:

```http
Content-Type: application/json; charset=utf-8
```

An API may choose to **allow solely `charset=utf-8`** or allow only parameterless headers, then decode UTF-8 JSON. What matters is **stating and testing the policy**, never switching to Latin-1/UTF-16 merely because a client sent an arbitrary `charset`.

If a client sends `charset=iso-8859-1`, a UTF-8 JSON API should reject with 415 per contract. For UTF-8 BOMs, enforce consistent acceptance/rejection: JSON generators must omit BOMs; parsers vary, so never assume all parsers agree.

### 5.5. Unexpected, malformed, or duplicate parameters

Cases to test:

```text
application/json; profile="https://example.invalid/schema"
application/json; charset=utf-8; charset=utf-16
application/json; boundary=abc
application/json; charset="UTF-8"
application/json; charset=
application/json; nonsense
```

Never split via `header.split(";")` and guess parameter values, because quoted strings can contain semicolons or escapes. A media-type parser must enforce proper grammar and fail on malformed input.

For strict JSON APIs, policy can:

- Permit no parameters or solely `charset=utf-8`.
- Reject conflicting, duplicated, or unrecognized parameters.
- Reject malformed media-type syntax.
- Never treat `boundary` on `application/json` as a multipart directive.
- Support `profile` or `version` only when contracted; never select dynamic parsers from client values.

**Note:** malformed headers may yield 400 or 415 depending on API/gateway taxonomy; what matters is **never selecting another parser to proceed**.

### 5.6. Duplicate `Content-Type` headers

An HTTP message should declare **one unambiguous representation** for its request body. Example with conflicting `Content-Type` headers:

```http
POST /api/orders
Content-Type: application/json
Content-Type: application/x-www-form-urlencoded

{"productId":"p-1001","quantity":2}
```

Proxies and frameworks may reject this, keep one value, or fold them into a comma-separated string. If the gateway checks value A while the app reads value B, policy is **bypassed by differential interpretation**.

Conservative handling:

1. Configure the edge/proxy to reject duplicate or ambiguous headers.
2. Inspect raw header occurrences **before folding/normalization where possible**.
3. Never adopt rules like "WAF reads first, app reads last".
4. Never treat `application/json, text/plain` as a valid media type simply because it is a single string.
5. Test the exact request **across the full HTTP path**, including behind the reverse proxy rather than unit testing parsers alone.

If the HTTP library collapses duplicates before application code runs, enforcement must sit at the **gateway/ingress layer**; application middleware alone cannot recover discarded header copies.

## 6. HTTP statuses and error taxonomy

Clear error mapping helps clients fix mistakes while avoiding exception leaks or sensitive reflections.

| Situation | Typical status | Rationale |
|---|---|---|
| `Content-Type` not in endpoint allowlist with a body | **415** | Unsupported Media Type |
| Declared JSON is malformed | **400** | Request body syntax error |
| Valid JSON fails schema/value rules | **422** or **400** per contract | Validation failed |
| Request body exceeds byte cap | **413** | Content/Payload Too Large |
| Malformed/inconsistent `Content-Type` header | **400** or **415** per API policy | Refuse ambiguous parser selection |
| Unsupported content coding | **415** per content-coding policy | Cannot process active representation |
| `Accept` disallows available server response types | **406** if API enforces strict negotiation | Not Acceptable |
| Missing or invalid authentication | **401** where appropriate | Unauthenticated |
| Actor lacks permission on resource | **403** or **404** per policy | Authorization |
| Unexpected body on bodyless endpoint | Per API contract (e.g., 400) | Unexpected body |
| Server parser/config error | **5xx**, fail closed | Never fall back to a weaker parser |

HTTP status is **part of the contract**, not proof of zero side effects. Returning 400 after a parser or resolver already touched the DB is an architectural bug when contracts demand rejecting before side effects.

### 6.1. Public error messages

Minimal problem-details response example:

```json
{
  "type": "https://example.invalid/problems/unsupported-media-type",
  "title": "Request content type is not supported",
  "status": 415,
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "requestId": "req-demo-001"
}
```

`example.invalid` is an illustrative domain, not a live endpoint. Never return raw client-supplied `Content-Type` strings, parser stack traces, internal configs, or file paths in responses.

### 6.2. Avoid leaks in logs

Emit bounded metadata:

```json
{
  "event": "api_input_rejected",
  "requestId": "req-demo-001",
  "route": "POST /api/orders",
  "phase": "content_type",
  "code": "UNSUPPORTED_MEDIA_TYPE",
  "accepted": false
}
```

Never put client-chosen header values into unbounded-cardinality metric labels, and never log full request bodies or authorization tokens for "debugging". To track media types, map them into a **finite enum/bucket**, never storing arbitrary raw values.

### 6.3. Order checks consistently

A request can fail media type, authentication, and body size simultaneously. **Response precedence** depends on threat model/API/framework; typically:

- Edge enforces byte/framing limits before unbounded allocation.
- AuthN / rate limits may execute very early.
- Media type is validated before the matching parser runs.
- Parser and schema validation precede business actions.
- Object/field authz precedes sensitive reads/writes/execution.

Never execute a side-effecting parser before returning 415 for wrong media type. Conversely, avoid leaking "which formats this API supports" on endpoints requiring authentication if your security policy hides endpoint capabilities.

## 7. Harden the JSON parser after `Content-Type` passes

Once `Content-Type` passes, the next boundary is **bytes → JSON syntax tree**.

### 7.1. JSON does not have to be an object

Syntactically valid JSON values include:

```json
null
```

```json
[1, 2, 3]
```

```json
"hello"
```

If `POST /orders` expects a root object, enforce a runtime check rejecting null, arrays, and scalars. A JSON parser "succeeding" does not prove the request fits the schema.

### 7.2. Duplicate JSON keys

Example:

```json
{"role":"user","role":"admin"}
```

JSON allows repeated property names in raw text, yet parsers handle duplicates differently. Many keep the last value, some keep the first, and some reject/expose duplicates. If gateway/security validators and the application use **conflicting rules**, bypasses arise.

- For sensitive threat models, use a **JSON parser rejecting duplicate keys** or a verified pre-parse pass.
- Never inspect objects **after** the parser already collapsed duplicates and claim no duplicates existed.
- Use consistent parser behavior across validation and execution; test on your real runtime.
- Never fold keys differing only by case into "one key" unless explicitly contracted.

### 7.3. Prototype pollution and special keys

In JavaScript, `JSON.parse` produces plain data; a `"__proto__"` key in JSON does not by itself prove prototypes were modified. Yet passing raw objects through **unsafe recursive merges or property setters** can cause prototype pollution or mass assignment.

Prefer:

1. Runtime schemas rejecting unknown keys or building fresh DTOs from allowlisted fields.
2. Never calling `Object.assign`/deep merge with raw objects onto sensitive prototypes or capability-bearing objects.
3. Ensuring merge/validation libraries are security-patched.
4. Never letting input dictate method/class/template/source names.

`Content-Type` validation **does not fix** this class of bug; it only selects the initial parser.

### 7.4. Bound depth, collection sizes, and string lengths

Moderately sized JSON bodies can hide deep nesting, while large bodies burn CPU/RAM prior to validation. Combine:

- Max request bytes.
- JSON parser depth/token/node limits where supported.
- Schema validation on item counts, text lengths, and value ranges.
- Request timeouts, concurrency limits, and rate limits.
- Never instantiating arbitrary object graphs/classes during deserialization.
- Never logging raw bodies on failure.

### 7.5. Never "fix" charsets by transcoding bytes arbitrarily

Avoid pipelines like:

```text
Content-Type: application/json; charset=latin-1
  → arbitrary decode
  → re-encode UTF-8
  → JSON.parse
```

unless the endpoint explicitly contracts transcoding. Multi-layer decoding/canonicalization causes **validation to inspect a different representation than execution**. For ordinary JSON web APIs, enforcing UTF-8 consistently is far safer and easier to audit.

## 8. Node.js/Express: checking `Content-Type` before the JSON parser

Example using `express`, `content-type` for header parsing, and `zod` for DTO validation. Written in CommonJS, illustrating **only the request validation pipeline**, without full DB persistence or authentication.

### 8.1. Never write an "accept anything" parser

```js
// DO NOT:
// If JSON fails, try XML/YAML/form and continue.
function parseAnything(raw) {
  return tryJson(raw) || tryXml(raw) || tryYaml(raw);
}
```

Each parser brings distinct grammar and risks. Bind each endpoint to an explicit allowlist.

### 8.2. Media-type enforcement middleware

```js
const express = require("express");
const mediaType = require("content-type");
const { z } = require("zod");

const app = express();

function reject(res, status, code) {
  return res.status(status).json({
    code,
    message: "Invalid request.",
  });
}

function enforceJsonType(req, res, next) {
  // Duplicate headers must be blocked at the edge if proxies
  // fold/drop values before reaching Node.
  let count = 0;
  for (let i = 0; i < req.rawHeaders.length; i += 2) {
    if (req.rawHeaders[i].toLowerCase() === "content-type") {
      count += 1;
    }
  }
  if (count > 1) {
    return reject(res, 400, "AMBIGUOUS_CONTENT_TYPE");
  }

  const raw = req.headers["content-type"];
  if (typeof raw !== "string" || raw.length === 0) {
    return reject(res, 415, "UNSUPPORTED_MEDIA_TYPE");
  }

  let parsed;
  try {
    parsed = mediaType.parse(raw);
  } catch {
    return reject(res, 400, "INVALID_CONTENT_TYPE");
  }

  if (parsed.type.toLowerCase() !== "application/json") {
    return reject(res, 415, "UNSUPPORTED_MEDIA_TYPE");
  }

  const keys = Object.keys(parsed.parameters);
  if (keys.length > 1 ||
      keys.some((key) => key.toLowerCase() !== "charset")) {
    return reject(res, 415, "UNSUPPORTED_MEDIA_PARAMETER");
  }
  if (keys.length === 1 &&
      String(parsed.parameters[keys[0]]).toLowerCase() !== "utf-8") {
    return reject(res, 415, "UNSUPPORTED_CHARSET");
  }

  // Demo endpoint accepts only identity Content-Encoding.
  const coding = req.headers["content-encoding"];
  if (coding && String(coding).toLowerCase() !== "identity") {
    return reject(res, 415, "UNSUPPORTED_CONTENT_CODING");
  }

  next();
}

const orderSchema = z.object({
  productId: z.string().min(1).max(80),
  quantity: z.number().int().min(1).max(100),
}).strict();

app.post(
  "/api/orders",
  enforceJsonType,
  express.json({
    type: "application/json",
    strict: true,
    inflate: false,
    limit: "64kb",
  }),
  (req, res) => {
    const input = orderSchema.safeParse(req.body);
    if (!input.success) {
      return reject(res, 422, "INVALID_ORDER_SCHEMA");
    }

    // Demo: no DB writes. Production needs authentication,
    // tenant/product authorization, rate limits, and transactions.
    return res.status(200).json({
      accepted: true,
      productId: input.data.productId,
      quantity: input.data.quantity,
    });
  }
);

app.use((err, req, res, next) => {
  if (err?.type === "entity.too.large") {
    return reject(res, 413, "REQUEST_BODY_TOO_LARGE");
  }
  if (err?.type === "entity.parse.failed") {
    return reject(res, 400, "MALFORMED_JSON");
  }
  if (err?.type === "charset.unsupported" ||
      err?.type === "encoding.unsupported") {
    return reject(res, 415, "UNSUPPORTED_BODY_ENCODING");
  }
  return next(err); // Global 5xx handler must not leak stack traces.
});
```

### 8.3. Reading the exact protective scope of this example

- `Content-Type` is parsed by a library rather than raw string comparison. Policy allows only `application/json`; `application/*+json` is not accepted automatically.
- Parameters may only be `charset=utf-8` or none; others are rejected per the **example API contract**.
- `express.json` runs **after** `enforceJsonType`, with byte caps and decompression disabled; production needs earlier byte caps at the gateway and tests for parser syntax/duplicate parameters.
- Express's `strict: true` limits top-level JSON values per parser behavior, while `orderSchema` enforces the exact DTO and field types.
- `req.rawHeaders` reflects headers **after upstream hops**. If a proxy folds duplicate `Content-Type` headers into one string before forwarding to Node, only the proxy/edge sees the original duplicates.
- If the codebase registers global middleware like `app.use(express.text({ type: "*/*" }))` **before** routes, this check runs too late. Audit middleware ordering.
- This snippet omits authentication, authorization, and database operations; do not deploy verbatim without them.

### 8.4. Never accidentally re-parse as a different format

Dangerous pattern:

```js
// DO NOT:
// JSON parse failed -> try urlencoded -> continue operation.
try {
  req.input = JSON.parse(rawBody);
} catch {
  req.input = parseQuerystring(rawBody);
}
```

Malformed JSON must return a JSON syntax error, never fall back to form parsing. If an endpoint genuinely accepts both, declare **both media types in the allowlist**, pick the parser strictly from the header, and validate schemas independently.

## 9. Python/FastAPI: checking headers and validating JSON strictly

FastAPI makes Pydantic models convenient, yet strict `Content-Type` enforcement must be **verified on your exact framework version**. When you must guarantee `text/plain` carrying JSON is rejected, check headers explicitly before `request.json()`.

### 9.1. JSON-only endpoint example

```python
import json
from email.message import Message

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

app = FastAPI()
MAX_BODY_BYTES = 64 * 1024

class OrderInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    productId: str = Field(min_length=1, max_length=80)
    quantity: int = Field(strict=True, ge=1, le=100)

def no_nonstandard_number(raw: str):
    # json.loads by default accepts NaN/Infinity.
    raise ValueError("Nonstandard JSON number")

def no_duplicate_keys(pairs):
    data = {}
    for key, value in pairs:
        if key in data:
            raise ValueError("Duplicate JSON key")
        data[key] = value
    return data

def enforce_json_type(request: Request):
    headers = [
        value.decode("latin-1")
        for key, value in request.scope["headers"]
        if key.lower() == b"content-type"
    ]
    if len(headers) != 1:
        raise HTTPException(
            400 if len(headers) > 1 else 415,
            "INVALID_OR_MISSING_CONTENT_TYPE"
        )

    raw = headers[0]
    if "\r" in raw or "\n" in raw:
        raise HTTPException(400, "INVALID_CONTENT_TYPE")

    parsed = Message()
    parsed["Content-Type"] = raw
    parts = parsed.get_params(
        header="content-type", failobj=[], unquote=True
    )
    if not parts or parts[0][0].lower() != "application/json":
        raise HTTPException(415, "UNSUPPORTED_MEDIA_TYPE")

    params = parts[1:]
    if len(params) > 1:
        raise HTTPException(415, "UNSUPPORTED_MEDIA_PARAMETER")
    if params and (
        params[0][0].lower() != "charset" or
        str(params[0][1]).lower() != "utf-8"
    ):
        raise HTTPException(415, "UNSUPPORTED_CHARSET")

    coding = request.headers.get("content-encoding")
    if coding and coding.lower() != "identity":
        raise HTTPException(415, "UNSUPPORTED_CONTENT_CODING")

@app.post("/api/orders")
async def create_order(request: Request):
    enforce_json_type(request)

    chunks = []
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_BODY_BYTES:
            raise HTTPException(413, "REQUEST_BODY_TOO_LARGE")
        chunks.append(chunk)

    try:
        text = b"".join(chunks).decode("utf-8", "strict")
        data = json.loads(
            text,
            parse_constant=no_nonstandard_number,
            object_pairs_hook=no_duplicate_keys,
        )
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(400, "MALFORMED_JSON")

    try:
        order = OrderInput.model_validate(data)
    except ValidationError:
        raise HTTPException(422, "INVALID_ORDER_SCHEMA")

    # Demo performs no database writes.
    # Post-validation still needs authentication and authz.
    return {
        "accepted": True,
        "productId": order.productId,
        "quantity": order.quantity,
    }
```

### 9.2. Explicit limitations to note

- `request.scope["headers"]` preserves headers received by the ASGI server, not duplicates already dropped/merged by an upstream proxy.
- `email.message.Message` is an email/MIME parser that can be **lenient on malformed syntax**; this example illustrates parameter extraction, whereas production should use a strict HTTP media-type parser, cap raw header length, and reject malformed/duplicate parameters at the gateway or appropriate layer.
- `request.stream()` bounds bytes read at the application layer; edge/reverse proxies must still cap bodies before buffering. Never call `await request.body()` first and check size afterward expecting to prevent large allocations.
- Python's `json.loads` accepts `NaN`/`Infinity` by default; `parse_constant` rejects them here. `object_pairs_hook` catches duplicate keys **before collapse**.
- `Pydantic` validates object/field types, lengths, and unknown fields; it still does not replace product/tenant authorization.
- This snippet permits only `identity` encoding and causes no side effects; if supporting gzip or streaming JSON, build a dedicated pipeline with compressed/decompressed budgets.
- A FastAPI route declaring `OrderInput` directly as a parameter triggers framework auto-parsing with its own media-type behavior; never assume strict `Content-Type` enforcement solely from Pydantic annotations.

## 10. Java/Spring: `consumes`, message converters, and DTO validation

Spring MVC/Spring Boot selects handlers and `HttpMessageConverter`s using HTTP method/path, `Content-Type`, target parameter type, and framework settings. For JSON-only APIs, declare `consumes` explicitly on the route:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record CreateOrder(
    @NotBlank String productId,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}

record OrderAccepted(
    boolean accepted,
    String productId,
    int quantity
) {}

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public OrderAccepted create(@Valid @RequestBody CreateOrder input) {
        // Demo: does not create a real order. Production needs
        // authentication, tenant/product authorization,
        // rate limits, transactions, and auditing.
        return new OrderAccepted(
            true, input.productId(), input.quantity()
        );
    }
}
```

### 10.1. `consumes` and `produces` do not replace each other

- `consumes` constrains the **request media type** so routes/converters never accept arbitrary body types.
- `produces` describes **response representation**, tied to the client's `Accept` header.
- `@Valid` runs schema/constraint validation **after** message conversion.
- Deserializing JSON into a DTO still requires authorization and must never trigger side effects in constructors, setters, or custom deserializers.

If a client sends `application/xml` to a JSON-only route, Spring typically returns **415**, though you must test your exact deployed config, converters, and version.

### 10.2. Do not assume unknown fields are rejected automatically

Defaults and handling for unknown JSON properties depend on Jackson mapper/Boot settings. When unknown fields must be rejected, configure the mapper used by the HTTP converter—for instance, in applicable Spring Boot versions:

```properties
spring.jackson.deserialization.fail-on-unknown-properties=true
```

Verify the setting actually applies to the endpoint's active mapper; custom converters or `ObjectMapper` beans may differ. Never assume a DTO containing only `productId`/`quantity` guarantees a raw `isAdmin` key will be rejected.

### 10.3. Map parser/validation errors to safe responses

Design sketch for Spring Framework 6+:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiInputErrors {
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    ProblemDetail unsupportedMedia() {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.UNSUPPORTED_MEDIA_TYPE);
        pd.setTitle("Unsupported request media type");
        return pd;
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ProblemDetail malformedJson() {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        pd.setTitle("Malformed request body");
        return pd;
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ProblemDetail invalidFields() {
        ProblemDetail pd =
            ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_ENTITY);
        pd.setTitle("Invalid request schema");
        return pd;
    }
}
```

This merely illustrates Spring 6+ error mapping, not a mandate to use 422; many APIs use 400 for validation. Never return raw `exception.getMessage()`, stack traces, SQL, or request bodies in public responses. Add request IDs via your service correlation mechanism where needed.

### 10.4. Audit actual converters and middleware

A service may register XML converters, form converters, custom serializers, or mappers with polymorphic default typing. Inventory the **entire body-parsing pipeline**, not just controller methods. Test duplicates, malformed headers, charsets, byte limits, and unknown JSON fields against the real embedded server and reverse proxy.

## 11. Webhooks: raw-body verification and `Content-Type`

Webhooks are typically authenticated using provider-generated HMACs/signatures over a **specific byte representation**. Example:

```http
POST /webhooks/provider-x
Content-Type: application/json
X-Webhook-Signature: <signature-value>

{"event":"order.paid","orderId":"ord-1001"}
```

### 11.1. Avoid parsing and re-serializing before signature verification

A dangerous pipeline:

```text
raw request bytes
  → JSON.parse
  → JSON.stringify (alters whitespace, key order, Unicode escaping)
  → verify signature on re-serialized bytes
```

If the provider signed raw bytes, re-serialized bytes may no longer match the signed payload. Follow the **provider's exact contract**:

```text
bounded raw body + required media type/content coding
  → verify signature/timestamp/replay policy
  → parse per supported media type
  → validate event type/schema version
  → object/tenant authorization + idempotency
  → execute action
```

If the provider signs **decompressed bytes** or a specific canonical form, match that contract rather than assuming all webhooks sign at the exact same layer.

### 11.2. Express raw parser ordering

A webhook route may need `express.raw({type:"application/json"})` and signature verification middleware before `JSON.parse`. Do not let a global `express.json()` consume the body before the signature verifier inspects raw bytes. Bound payload sizes at both proxy and route, and enforce Content-Encoding, media-type syntax, and replay rules.

### 11.3. Signatures do not authorize every action

A request with a valid signature can still carry a malformed event, an out-of-scope object ID, a duplicate delivery, or string injection aimed at downstream databases or templates. **`Content-Type`, signatures, schemas, authz, and idempotency** are independent barriers.

## 12. Multipart: outer media type and part metadata

Upload example:

```http
POST /api/attachments
Content-Type: multipart/form-data; boundary=demo-boundary
```

A file part may declare:

```http
Content-Disposition: form-data; name="file"; filename="invoice.pdf"
Content-Type: application/pdf
```

- The outer `multipart/form-data` selects the **multipart parser**.
- `boundary` is used by the parser to split parts; malformed/missing boundaries must be rejected.
- Part `Content-Type` and `filename` are **client-declared metadata**, proving neither that the bytes are PDF nor that the caller may pick storage paths.
- File payloads still require byte caps, content-type/decoding validation, and security scanning per threat model.

### 12.1. Controlled upload pipeline

```text
Authentication + transport body limit
  → allowlist multipart media type
  → parse multipart with part-count/byte-size quotas
  → validate part names and part schemas
  → inspect file type + contents per contract
  → generate server-side private storage key
  → verify permissions + scan + transaction
  → persist metadata and audit
```

Never use raw `filename` to open or write files. For XML/SVG/Office/PDF uploads, downstream processors also need limits on external resources, depth/size, URI loading, and sandboxing where needed; blocking path traversal or checking `Content-Type` **does not resolve downstream parser vulnerabilities**.

### 12.2. JSON inside a multipart part

If a file upload includes a `metadata` JSON part:

1. Accept only declared part names.
2. Cap metadata length/bytes.
3. Verify the part `Content-Type` and invoke a single contract-defined JSON parser.
4. Validate metadata schema, role/tenant, and reject unknown privileged fields.
5. Never allow clients to override `storageKey`, `tenantId`, `isAdmin`, or file paths.
6. Commit file/DB records only after all validation, scanning, and authz checks pass.

### 12.3. Valid MIME does not prove safe file content

A file labeled `image/png` may not be a valid PNG; a file with valid magic bytes can still contain dangerous metadata or polyglot payloads. For binary uploads, perform decoder/format validation, enforce resource limits, scan for malware where needed, store privately, and serve with safe response headers.

## 13. `Content-Type`, CORS, and CSRF: never conflate them

### 13.1. Why falling back to `text/plain` can expose a CSRF path

Browsers can issue certain cross-origin **simple requests** without a CORS preflight when using safelisted `Content-Type` values, which under specific rules include form types and `text/plain`.

If a server treats `text/plain` carrying JSON-like bytes as valid JSON, a cookie/session-authenticated API can inadvertently accept cross-origin requests that developers assumed browsers would preflight for `application/json`.

**Never accept `text/plain` as JSON just to avoid CORS preflight.** Fix your CORS policy for allowed origins, credentials, methods, and headers while keeping the API contract intact.

### 13.2. `Content-Type` validation is not CSRF protection

You still need:

- Anti-CSRF tokens or equivalent defenses per threat model when using cookie authentication.
- Appropriate `SameSite` cookie attributes.
- Origin/Referer verification where appropriate for sensitive actions.
- Preventing credentials from being sent/accepted across unapproved origins.
- Object/action authorization independent of origin.

CORS primarily governs **browser script access to responses and certain request-sending preconditions**, not user authentication or full CSRF protection.

### 13.3. Never rely on request `Content-Type` to verify origin

`Content-Type: application/json` can be sent by any HTTP client, not only your official frontend. It provides **zero authentication** of caller origin or resource permissions. Any attacker using an HTTP tool can set arbitrary headers.

## 14. Compressed requests, body framing, and parser consistency

### 14.1. Cap both compressed and decompressed bytes

```http
POST /api/import
Content-Type: application/json
Content-Encoding: gzip
```

When gzip is supported, a tiny compressed body can inflate into massive payloads. Capping compressed `Content-Length` alone is insufficient.

Enforce:

- **Compressed bytes** cap before decompression.
- **Decompressed bytes** cap incrementally during decompression.
- CPU, time, concurrency, and compression-ratio limits per threat model.
- Avoiding double decompression between proxy and middleware due to mismatched `Content-Encoding`.
- Verifying webhook signatures on the exact bytes specified by the provider contract.
- **Failing closed** on invalid gzip/coding rather than trying another parser/decoder.
- Rejecting unsupported content codings and disabling auto-inflation when gzip is unneeded.

### 14.2. `Content-Length`/`Transfer-Encoding` operate at a different layer

`Content-Length` and `Transfer-Encoding` define HTTP message framing, **not** media types. Validating `Content-Type` alone does not prevent HTTP request smuggling/desync when gateway and backend disagree on message boundaries.

Run updated HTTP servers/proxies, reject conflicting framing per standard, evaluate HTTP/2 → HTTP/1.1 translation, and test at the edge. **Media-type validation governs parser selection only**, never replacing HTTP framing hardening.

### 14.3. Nested parsing creates a new trust boundary

Example of a form field carrying a JSON string:

```text
outer request: application/x-www-form-urlencoded
  -> form parser
  -> field "payload" contains JSON text
  -> JSON.parse(field)
  -> business action
```

If an API intentionally supports "JSON inside a form field", enforce schemas, byte limits, and a dedicated parser for the inner field, followed by authz. Never accidentally let clients "pivot" into another parser simply because a field looks like JSON.

### 14.4. Test missing `Content-Type` explicitly

Some frameworks still parse JSON when the header is missing or the body looks like JSON. If your contract mandates declaring a JSON media type, **missing headers must be rejected** by middleware. Never rely solely on how the official frontend client behaves.

## 15. Response `Content-Type` and `nosniff`

So far we focused on **request** `Content-Type`. **Response** `Content-Type` also matters because browsers interpret responses in HTML/script/style contexts.

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff
Cache-Control: private, no-store

{"accepted":true}
```

`X-Content-Type-Options: nosniff` curbs browser MIME sniffing in certain contexts (especially scripts/stylesheets), **yet does not validate request `Content-Type`** and does not replace XSS defenses.

If the server reflects user-supplied content under `Content-Type: text/html`, browsers can execute markup/scripts. When plain text is intended, serve `text/plain`; for file downloads, use `Content-Disposition: attachment` and isolated storage/origins; for real HTML, apply **contextual output encoding/sanitization**.

Never confuse request `Content-Type` with response `Accept`. A JSON POST can include `Accept: application/problem+json` requesting problem-details errors without turning the request into JSON Patch or XML.

## 16. JSON Patch, GraphQL, forms, and protocol-specific semantics

### 16.1. JSON Patch is not CreateOrder JSON

```http
PATCH /api/profile
Content-Type: application/json-patch+json

[
  {"op":"replace","path":"/displayName","value":"Mai"}
]
```

JSON Patch carries operation names and JSON Pointer paths. Allowlist `op` and `path`, block edits to `/isAdmin`, `/tenantId`, or unauthorized fields, cap operation counts, ensure transaction/atomicity, and validate schemas. **An ordinary JSON parser does not automatically enforce patch semantics.**

### 16.2. JSON Merge Patch has distinct semantics

```http
PATCH /api/profile
Content-Type: application/merge-patch+json

{"displayName":null}
```

`null` and omitted fields carry distinct meanings in JSON Merge Patch. Never treat all `+json` subtypes as having the same business contract merely because they parse as JSON.

### 16.3. GraphQL inside JSON transport

```http
POST /graphql
Content-Type: application/json

{"query":"query Viewer { viewer { id } }"}
```

Here `Content-Type` picks the JSON parser for the HTTP envelope; the `query` field holds **GraphQL syntax** requiring GraphQL syntax/schema validation, depth/complexity/alias/variable budgets, and field/object authorization. Do not blindly enable arbitrary vendor types or `application/graphql` if your transport does not harden them.

### 16.4. Form-urlencoded differs substantially from JSON

```http
POST /api/login
Content-Type: application/x-www-form-urlencoded

username=demo&password=example
```

When supporting forms, define rules for duplicate keys, library nested-bracket notation, percent-decoding, charset, parameter counts, and CSRF. Never use a form parser as a fallback for malformed JSON.

### 16.5. Other parsers bring their own boundaries

- **XML:** block external entities/DTDs/resource loading when unneeded.
- **YAML:** use safe loaders forbidding arbitrary object constructors.
- **CSV:** enforce dialect/quoting, size, and schema; spreadsheet exports also risk formula injection.
- **JSON:** prevent polymorphic `@class`/`$type` from picking arbitrary runtime classes.
- **All:** parsed values must still be protected for SQL/NoSQL, LDAP, XPath, shell, templates, or HTML at every sink.

## 17. Case study: ordering API mishandling JSON

A system exposes:

```http
POST /api/orders
Content-Type: application/json

{"productId":"p-1001","quantity":2}
```

When an older client failed, a developer added a fallback:

```js
// UNSAFE: parser fallback independent of media type.
let data;
try {
  data = JSON.parse(rawBody);
} catch {
  data = parseForm(rawBody);
}
createOrder(data);
```

**Problems:** malformed JSON gets parsed as form data; `text/plain` gets sniffed as JSON; parsers differ on duplicate keys and numeric coercion; schemas/authz can be applied inconsistently.

### 17.1. Safer replacement flow

```mermaid
flowchart TD
    A["Incoming HTTP"] --> B["Gateway: bytes/rate/framing"]
    B --> C["Authn"]
    C --> D{"Request Content-Type?"}
    D -->|"application/json"| E["Bounded JSON parser"]
    D -->|"Other/missing"| X["415/400 reject"]
    E --> F{"Valid JSON?"}
    F -->|"No"| Y["400 reject"]
    F -->|"Yes"| G["Typed CreateOrder schema"]
    G --> H{"Field/type validation?"}
    H -->|"No"| Z["422/400 reject"]
    H -->|"Yes"| I["Product/tenant authz"]
    I --> J["Transaction + business limits"]
```

If form clients are genuinely needed, provide a **separate route** or explicitly allowlist both media types—each mapped to its own parser and schema before converting to a shared DTO—never falling back on parse failure.

### 17.2. Verify zero side effects

For requests failing media type, syntax, or schema checks, tests must confirm **zero DB writes, payment requests, queue publishes, or emails** occur. Returning `415` after enqueueing an order is a bug even though the HTTP status matches.

Counters like `dbWrites=0`, `paymentCalls=0`, and `queuePublishes=0` matter only when measured via real instrumentation, not hardcoded in mock logs.

### 17.3. Upload flow in the same system

Endpoint `POST /api/orders/:id/attachments` accepts solely multipart, where an `application/pdf` file part still requires byte inspection, file limits, and server-generated storage keys; the JSON metadata part must never override authenticated `tenantId`, `isAdmin`, or `orderId`.

**Conclusion:** every endpoint defines an independent media-type, parser, schema, and permission contract; data triggers business actions **only after every required boundary passes**.

## 18. Content-type validation test matrix

Each test must inspect the **HTTP response**, **selected parser**, **side effects**, and **actual behavior behind gateways/frameworks**. Never rely solely on testing an isolated header-parsing helper.

| Case | Illustrative request | Expected for JSON-only `POST /api/orders` |
|---|---|---|
| Standard header | `Content-Type: application/json` + valid JSON | Parse JSON, validate DTO, proceed to authz. |
| Case variation | `Application/JSON` | Handled per case-insensitive media-type policy. |
| UTF-8 charset | `application/json; charset=utf-8` | Accepted if permitted by contract. |
| Quoted charset | `charset="UTF-8"` | Parse parameter properly; accept if permitted. |
| Unsupported charset | `charset=iso-8859-1` | 415; never transcode arbitrarily. |
| Unexpected parameter | `application/json; boundary=abc` | Reject per strict contract. |
| Duplicate parameters | `charset=utf-8; charset=utf-16` | Never pick one ambiguously. |
| Malformed `Content-Type` | Missing subtype or broken quotes | 400/415 per contract, no fallback parsing. |
| Duplicate `Content-Type` | Two conflicting headers | Reject at edge/gateway or app while preserved. |
| Missing header | JSON bytes with no `Content-Type` | Reject when endpoint requires media type. |
| `text/plain` media type | JSON-looking bytes | 415; never sniff as JSON. |
| `application/xml` media type | XML bytes | 415; XML parser never invoked. |
| Form-urlencoded | `productId=p&quantity=2` | 415; form parser never invoked. |
| Multipart | `multipart/form-data` | 415 on JSON-only endpoint. |
| Unknown vendor JSON | `application/vnd.unknown+json` | 415 unless explicitly allowlisted. |
| JSON Patch type | `application/json-patch+json` | 415 on CreateOrder; patch processor never runs. |
| Problem JSON type | `application/problem+json` | 415 on CreateOrder if unsupported for requests. |
| Octet stream | `application/octet-stream` | 415; never guess JSON from bytes. |
| Malformed JSON syntax | `application/json` + `{` | 400; never retry form/XML parsers. |
| JSON root array | `[]` | 422/400 schema error per contract. |
| JSON root null | `null` | 422/400 schema error, never create object. |
| Wrong field type | `quantity: "2"` | Reject if schema requires strict integer. |
| Unknown JSON field | `isAdmin: true` | Reject per DTO policy; never mass-assign. |
| Duplicate JSON key | Two differing `quantity` values | Reject if parser policy requires; never silently collapse. |
| Nonstandard JSON token | `NaN` or `Infinity` | Reject per strict JSON parser. |
| Invalid UTF-8 JSON | Invalid UTF-8 bytes | 400; never fall back to Latin-1. |
| JSON UTF-8 BOM | Leading BOM | Explicit documented & tested behavior, never guesswork. |
| Empty body | `Content-Type: application/json` with 0 bytes | Missing/invalid body error when route requires body. |
| Oversized body | Exceeds request byte quota | 413; no unbounded allocation. |
| Deep JSON nesting | Excessively nested arrays/objects | Bounded by depth/node/time/resource limits. |
| Unsupported gzip | `Content-Encoding: gzip` | 415; never auto-inflate. |
| Supported gzip | Valid compressed bytes | Enforce compressed/decompressed caps, parse post-decode. |
| Small compression bomb test | Inflated size breaches low quota | Rejected before memory blowup. |
| Proxy folded headers | Upstream duplicates normalized | Edge rejects; app never sees altered intent. |
| Conflicting HTTP framing | Bad `Content-Length`/framing | Rejected by HTTP server/gateway per protocol. |
| Webhook signature | Provider signs raw bytes | Signature verified over exact representation. |
| PDF upload part | Part `Content-Type: application/pdf` | Independent file-byte/type validation. |
| Cross-origin `text/plain` | Client sends JSON-like body | Does not open CSRF bypass via sniffing. |
| Cross-tenant resource | Valid JSON with another tenant's ID | Authz denies; zero DB writes. |
| SQL injection in field | JSON string containing SQL syntax | Database query stays parameterized. |
| Error message | Sensitive data in header/body | Never leaks raw body, stacks, or paths. |
| Parser upgrade | Framework/plugin changes semantics | Regression tests across full HTTP path. |

### 18.1. Split tests across multiple tiers

**Unit:** media-type parser, charset/parameter allowlists, Pydantic/Zod/Jackson schemas, JSON duplicate-key behavior.

**Integration:** send requests through the real HTTP adapter; inspect responses and assert parsers/controllers/DB were never invoked on invalid media types or JSON syntax.

**End-to-end:** send requests through the actual running gateway/CDN/reverse proxy; test duplicate headers, content codings, body size, CORS, request auth, response `Content-Type`, and monitoring.

A unit test asserting `"APPLICATION/JSON".toLowerCase() === "application/json"` does not prove the app rejects duplicate `Content-Type` headers at the proxy.

## 19. Python tests: media type, JSON syntax, and schema

Using the FastAPI `/api/orders` route from Section 9. These `pytest` and `TestClient` examples illustrate test design and **are not executed while authoring this document**.

### 19.1. Valid requests and unsupported media types

```python
import pytest
from fastapi.testclient import TestClient

from app import app, MAX_BODY_BYTES

client = TestClient(app)

VALID = b'{"productId":"p-1001","quantity":2}'

@pytest.mark.parametrize(
    "content_type,expected",
    [
        ("application/json", 200),
        ("Application/JSON", 200),
        ("application/json; charset=utf-8", 200),
        ("text/plain", 415),
        ("application/xml", 415),
        ("application/octet-stream", 415),
        ("application/problem+json", 415),
        ("application/json-patch+json", 415),
        ("application/json; charset=iso-8859-1", 415),
        ("application/json; boundary=abc", 415),
    ],
)
def test_media_type_policy(content_type, expected):
    response = client.post(
        "/api/orders",
        content=VALID,
        headers={"Content-Type": content_type},
    )
    assert response.status_code == expected

def test_missing_content_type_rejected():
    response = client.post(
        "/api/orders",
        content=VALID,
    )
    assert response.status_code == 415
```

**Note:** `TestClient`/HTTP clients may auto-populate headers depending on how `data`/`json` are passed; use `content=bytes` and verify actual outgoing headers when testing missing headers. For end-to-end tests, use raw HTTP fixtures or runners that do not auto-inject media types.

### 19.2. Malformed JSON, duplicate keys, and schemas

```python
@pytest.mark.parametrize(
    "body,expected",
    [
        (b"{", 400),
        (b"", 400),
        (b"not json", 400),
        (b'{"productId":"p-1","quantity":NaN}', 400),
        (b'{"productId":"p-1","quantity":2,"quantity":3}', 400),
        (b'{"productId":"p-1","quantity":"2"}', 422),
        (b'{"productId":"p-1","quantity":2,"isAdmin":true}', 422),
        (b"[]", 422),
        (b"null", 422),
    ],
)
def test_invalid_json_or_schema(body, expected):
    response = client.post(
        "/api/orders",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == expected

def test_invalid_utf8_is_not_transcoded():
    response = client.post(
        "/api/orders",
        content=b"\xff",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400

def test_body_limit():
    response = client.post(
        "/api/orders",
        content=b" " * (MAX_BODY_BYTES + 1),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
```

These tests verify the **body parser + schema policy** on the sample endpoint. Libraries with differing default duplicate/nonstandard-number behaviors must be configured properly before expecting assertions to pass; never weaken expected statuses just to make tests green without reviewing the threat model.

### 19.3. Zero side effects on rejection

In a real service, instrument fake DB/payment/queue counters:

```python
# Integration test pseudocode; requires a real test harness:
response = send_request(
    content_type="text/plain",
    body=b'{"productId":"p-1","quantity":2}',
)

assert response.status_code == 415
assert fake_db.write_count == 0
assert fake_payment.call_count == 0
assert fake_queue.publish_count == 0
```

An HTTP 415 alone **does not prove** earlier middleware skipped DB writes. Place instrumentation at downstream business actions and exercise the full route.

### 19.4. Integration tests for duplicate headers and HTTP framing

High-level HTTP clients may normalize or merge headers, making it **impossible to construct true duplicate `Content-Type` headers** in unit tests. In authorized test environments, use raw HTTP fixtures or proxy test harnesses to verify how the edge handles them and what reaches the backend.

The goal is proving **rejection or consistent representation**; never run request smuggling exploits against production. For framing ambiguities, run safe protocol suites in staging and consult vendor guidance for your HTTP server/proxy.

### 19.5. Dedicated webhook tests

- Valid signatures on raw bytes differing in whitespace or key order.
- Invalid signatures or expired timestamps.
- Duplicate event IDs / retry deliveries.
- Gzip/content coding per provider contract.
- `Content-Type` outside the partner's published list.
- Malformed body/schema causing zero DB/queue side effects.
- Zero logging of raw secrets, signatures, or PII payloads.

## 20. Observability and operations

A dashboard can separate:

| Metric | Meaning |
|---|---|
| `api_requests_total{route,result}` | Request count and outcome per route. |
| `api_input_rejected_total{code}` | Rejected requests by normalized error code. |
| `api_media_type_rejected_total{route}` | Rate of clients sending wrong media types. |
| `api_json_parse_error_total` | Frequency of malformed JSON. |
| `api_body_too_large_total` | Requests exceeding byte quotas. |
| `api_request_body_bytes` | Input size distribution. |
| `api_decompression_rejected_total` | Compressed/decompressed budget rejections. |
| `api_schema_rejected_total` | Post-parse schema failures. |
| `api_parser_configuration_failure_total` | Parser/hook security configuration failures. |

Never put raw `Content-Type`, `Content-Disposition`, arbitrary filenames, exception strings, or request bodies into metric labels, as that causes high cardinality and data leaks.

### 20.1. When 415 errors spike after a deploy

- Check whether official clients began sending `charset` or a new vendor media type.
- Check whether a proxy rewrote headers or middleware ordering changed.
- Compare against the published **media type contract**.
- Expand the allowlist **only if the business genuinely supports the corresponding parser and schema**.
- Never enable sniffing/fallbacks just to "turn the dashboard green".
- If a parser feature lacks required security configs, **fail closed** and alert.

### 20.2. When JSON parse errors spike

- Check encoding and charset policies; avoid arbitrary auto-conversion.
- Check whether clients are sending form/XML labeled as JSON.
- Check body limits and request framing.
- Never log full raw payloads for debugging; log metadata/correlation IDs and reproduce with synthetic samples in test environments.
- Never infinitely retry malformed JSON in queues; separate permanent input errors from transient infrastructure errors.

## 21. Common misconceptions

### "Header `application/json` proves the body is safe"

No. Headers are client declarations. JSON may be malformed, invalid UTF-8, off-schema at root, contain duplicate keys, or carry injection payloads targeting downstream SQL/templates/shells.

### "`Accept: application/json` validates JSON requests"

No. `Accept` applies to responses. `Content-Type` describes the request representation; `Content-Encoding` describes codings such as gzip.

### "Parsing with a JSON parser is enough"

No. Valid JSON can be `null`, an array, a number, or a string rather than the expected DTO. An object can contain unknown privileged keys or cross-tenant IDs.

### "Checking `Content-Length` bounds body bytes"

No. Chunked requests, gateway buffering, and gzip decompression can still exhaust memory and CPU. Bound bytes while reading and during decompression.

### "We can accept any `+json` subtype"

No. JSON syntax does not guarantee identical semantics: JSON Patch, Merge Patch, and vendor documents trigger different actions.

### "Adding a `text/plain` fallback just improves UX"

No. It creates content-type bypasses, parser differentials, and in cookie-authenticated browser APIs widens CSRF exposure via simple requests.

### "Pydantic/Jackson/Express automatically enforce strict `Content-Type`"

Not necessarily. Audit framework/converter media-type handling and middleware order, especially when headers are omitted or alternate parsers are active.

### "CORS or `nosniff` replaces `Content-Type` validation"

No. CORS governs browser cross-origin behavior and `nosniff` governs response sniffing; neither is a request parser allowlist.

### "Webhook HMAC means data is valid and authorized"

No. Signatures verify origin/integrity per protocol, not schemas, object permissions, rate limits, or replay protection.

### "Returning 415 guarantees zero side effects"

Never assume so without measuring. Earlier middleware might already have parsed or touched the DB before routing returned 415. Test right at side-effect boundaries.

## 22. Self-assessment exercises

### Exercise A — JSON bytes under `text/plain`

```http
POST /api/orders
Content-Type: text/plain

{"productId":"p-1","quantity":2}
```

**Question:** What should a JSON-only endpoint do?

**Answer:** Reject with `415`; never sniff bytes and treat them as JSON. Supporting `text/plain` requires its own explicit contract, parser, and schema.

### Exercise B — UTF-8 with parameter

```http
Content-Type: Application/JSON; charset="UTF-8"
```

**Answer:** This header can be valid when policy allows `charset=utf-8`. Media type/subtype are case-insensitive; quoted parameters must be parsed properly. Never use naive raw string equality.

### Exercise C — Two conflicting `Content-Type` headers

A request carries two lines: one `application/json` and one `application/x-www-form-urlencoded`; proxy and backend see different values.

**Answer:** Reject ambiguous headers at the edge, align parser/normalization rules across tiers, and test through the real HTTP path. Never let tiers independently "pick first vs. pick last".

### Exercise D — JSON Patch sent to CreateOrder

```http
POST /api/orders
Content-Type: application/json-patch+json

[{"op":"replace","path":"/isAdmin","value":true}]
```

**Answer:** CreateOrder accepts only `application/json`, so reject this media type. When JSON Patch is used on PATCH endpoints, enforce operation/path allowlists, resource authorization, and atomicity.

### Exercise E — Multipart PDF

A part declares `Content-Type: application/pdf` and `filename="invoice.pdf"`.

**Answer:** Both are untrusted client metadata. Validate actual file bytes/format, cap bytes, generate server-side storage keys, and never use filenames as paths or permissions.

### Exercise F — Raw-body signed webhook

The server parses JSON and re-serializes it before HMAC verification.

**Answer:** Bytes may have changed. Verify signatures on the exact bytes/representation specified by the provider contract, then parse, validate events, and check replay, idempotency, and permissions.

### Exercise G — Gzip and byte quotas

A 40 KB gzip body expands to several MB, yet the gateway enforces only a 100 KB compressed quota.

**Answer:** Add a **decompressed bytes quota enforced during inflation**, CPU/time/concurrency budgets, and prevent double decompression.

### Exercise H — Valid JSON carrying a SQL injection string

```json
{"search":"name' OR '1'='1"}
```

**Answer:** Content-Type validation and JSON parsing do not replace parameterized SQL. Resolvers must bind values and enforce query structure and tenant scope.

### Exercise I — Missing header yet framework still parses

A FastAPI endpoint using a model annotation accepts JSON even when requests lack `Content-Type`, violating the published contract.

**Answer:** Add an explicit media-type guard before parsing, test on the real framework/runtime, and never assume behavior solely from official frontend clients.

### Exercise J — Cross-tenant data

A caller sends a valid JSON body with an `orderId` belonging to another tenant.

**Answer:** Reject via object-level authorization. Valid `Content-Type` grants no permissions.

## 23. Code review checklist: Content-type validation

### Header contract

- [ ] Does every endpoint declare its own media-type allowlist instead of relying on `*/*`?
- [ ] Are request `Content-Type`, response `Accept`, and request `Content-Encoding` distinguished?
- [ ] Is a vetted media-type parser used instead of raw substring/`startsWith` checks?
- [ ] Are case-insensitive types/subtypes and quoted parameters handled per contract?
- [ ] Is `charset=utf-8` policy explicit without arbitrary transcoding?
- [ ] Are vendor `+json` types supported only with dedicated schemas and semantics?
- [ ] Are missing, malformed, and duplicate headers rejected consistently at edge and app?
- [ ] Do proxies and frameworks select the exact same parser for any given request?
- [ ] Do bodyless/empty-body requests have explicit contracts?
- [ ] Are form/XML/YAML fallbacks forbidden when JSON syntax fails?

### Parsers, schemas, and authorization

- [ ] Is JSON validated for syntax, UTF-8, root type, DTO fields, and constraints?
- [ ] Are duplicate keys, nonstandard numbers, and unknown properties covered by policy and tests?
- [ ] Is raw JSON prevented from mass-assigning into models with privileged fields?
- [ ] Is metadata like `@class`/`$type` blocked from picking arbitrary object constructors?
- [ ] Are XML/YAML/multipart/file parsers hardened and resource-bounded?
- [ ] Are requests authenticated, with object/field/action authorization enforced before side effects?
- [ ] Are webhook signatures verified on exact contract bytes, with replay/idempotency protections?
- [ ] Is parsed data protected per sink when entering SQL/NoSQL/LDAP/XPath/shell/template/HTML/AI?

### HTTP and operations

- [ ] Are byte caps enforced at both gateway and application, never relying solely on `Content-Length`?
- [ ] When supporting gzip, are compressed/decompressed/time/CPU quotas enforced?
- [ ] Are HTTP framing, duplicate headers, and proxy upgrades explicitly tested?
- [ ] Is CORS fixed properly rather than accepting `text/plain` as JSON?
- [ ] Is CSRF protection present whenever cookie-based authentication is used?
- [ ] Do responses set exact `Content-Type` plus `nosniff`/download headers where needed?
- [ ] Do upload part metadata checks sit alongside content validation, storage confinement, and authz?
- [ ] Do error responses return stable codes without leaking exceptions, bodies, or stack traces?
- [ ] Do metrics use stable enums/codes instead of raw `Content-Type` or user-controlled labels?

### Testing and change management

- [ ] Do unit tests cover media-type casing, charset, parameters, missing, and unknown types?
- [ ] Do integration tests cover JSON/form/multipart/unknown parser selection?
- [ ] Do tests cover malformed JSON, duplicate keys, invalid UTF-8, wrong types, and oversized bodies?
- [ ] Do tests cover `Content-Encoding` mismatches and compressed/decompressed limits?
- [ ] Do tests cover authenticated/unauthenticated callers and cross-tenant permissions?
- [ ] Do tests confirm rejected requests cause zero DB/queue/payment/network side effects?
- [ ] Are full-path tests run through the reverse proxy, gateway/CDN, and supported client transports?
- [ ] Are content-type/security regressions re-run when upgrading frameworks, converters, or proxies?
- [ ] Are checks kept enabled rather than relaxed just to suppress 415 errors without reviewing client needs and parser exposure?

## 24. Phased rollout plan

1. **Inventory:** catalog endpoints, business actions, body formats, parser middleware, gateways, and active clients.
2. **Define contracts:** for each route, lock down media-type allowlists, charset/parameters, encodings, body requirements, and response taxonomy.
3. **Enforce at the edge:** request size caps, duplicate rejection, framing, timeouts/rates, TLS, and proxy policies.
4. **Enforce in the application:** check `Content-Type` before parsers, select strictly one parser per endpoint, and ban sniffing/fallbacks.
5. **Validation:** strict JSON/schemas, unknown keys, field bounds, nested formats, and object authorization.
6. **Resource protection:** compressed/decompressed quotas, parser depth/node/part limits, connection/CPU budgets.
7. **Full-path testing:** malformed bodies, wrong media types, absent/duplicate headers, compression, parser mismatches, and side effects.
8. **Client migration:** fix official clients or offer separate controlled versioned endpoints rather than loosening wildcard parsers.

```text
HTTP framing + body/rate limits
  -> authentication where required
  -> Content-Type / Content-Encoding allowlist
  -> parser selected strictly by media type
  -> schema/business validation
  -> object/field/action authorization
  -> transaction/side effects
  -> response output encoding + audit
```

The ordering between authentication and media-type checks can vary by threat model, yet **never allow parsers with dangerous capabilities or business side effects to execute prior to required protections**.

## Key takeaways

**Content-type validation restricts input to the API's declared representation contract.** `Content-Type` is a client claim about the body, **proving neither valid bytes nor safe data**. A JSON endpoint should send bodies to the JSON parser only after checking headers/media types, never sniffing or falling back to XML/YAML/form parsers on errors.

Distinguish request `Content-Type` from response `Accept` and body `Content-Encoding`; enforce charset, vendor `+json`, duplicate headers, and compression rules consistently across gateways and frameworks. `nosniff` supplements response policies; CORS and CSRF remain separate boundaries.

**After `Content-Type` passes, you still need JSON/schema validation, authentication, object-level authorization, parameterized downstream operations, and resource quotas.** Webhook signatures, multipart metadata, and file MIME types each require protocol-specific controls.

**Testable invariant:** a request with an unsupported media type or invalid body **must never invoke an unintended parser, trigger side effects, bypass authorization, or turn untrusted data into executable syntax.**
