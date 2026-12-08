# JSON MIME: declaring and handling JSON data safely over HTTP

JSON is a ubiquitous data interchange format across browsers, frontends, and APIs. In HTTP, the standard media type for general JSON is `application/json`. The `Content-Type` header declares what data type the body carries; `Accept` indicates which data types the client wants to receive.

Declaring the right JSON MIME helps components interpret bodies consistently, supports content negotiation, and reduces certain risks from browsers guessing content incorrectly. However, `application/json` does not validate data by itself, does not prevent XSS/CSRF, does not replace CORS or authorization, and does not make JSON safe when concatenated into HTML.

This lesson explains how to use JSON MIME in requests and responses, handle UTF-8, distinguish JSON from JavaScript/JSONP, configure `X-Content-Type-Options: nosniff`, protect JSON endpoints, parse and validate untrusted data, prevent JSON hijacking/XSSI, and verify real-world behavior.

## Learning Objectives

After this lesson, you can:

- Explain the meaning of `application/json` and the `Content-Type` header.
- Distinguish `Content-Type`, `Accept`, and `Content-Encoding`.
- Understand UTF-8 rules and why `charset` is unnecessary in JSON MIME.
- Recognize media types with the `+json` suffix.
- Distinguish JSON data from JavaScript source and JSONP.
- Understand the limitations of MIME sniffing and `nosniff`.
- Build JSON APIs with proper content negotiation and status codes.
- Combine JSON MIME with CORS, CSRF, and cookie authentication.
- Prevent JSON hijacking/XSSI in environments requiring support.
- Parse JSON safely and validate schemas, data types, sizes, and nesting depth.
- Avoid prototype pollution, duplicate-key ambiguity, and numeric precision loss.
- Embed JSON into HTML without creating opportunities to break document structure.
- Test response headers, malformed JSON, CORS, and cache behavior.

## 1. What is JSON MIME in HTTP?

A media type describes the format of a representation sent in an HTTP message. For standard JSON, the standard media type is:

~~~http
Content-Type: application/json
~~~

Example API response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Content-Type-Options: nosniff

{
  "id": "user-42",
  "displayName": "Lan",
  "active": true
}
~~~

Browsers or HTTP clients can use `Content-Type` to know how to process the body. Frameworks can also use this header to select the appropriate parser or serializer.

`application/json` describes JSON data syntax. It does not state whether the data is trustworthy or whether the caller is authorized to access it.

### 1.1 Why should text/plain or text/html not be used for JSON?

If the body is JSON while the server declares:

~~~http
Content-Type: text/html
~~~

browsers and middleware may treat it as HTML, causing inconsistent parsing or risks when content is rendered. If it declares:

~~~http
Content-Type: text/plain
~~~

clients may treat the body as ordinary text and some libraries will not automatically choose a JSON parser.

Declare the media type that accurately reflects the representation. Do not rely on browsers or proxies to guess the format.

### 1.2 JSON MIME is not JavaScript MIME

JSON is data. JavaScript is executable code.

| Media type | Purpose |
|---|---|
| `application/json` | JSON data |
| `text/javascript` | JavaScript source |
| `application/javascript` | Legacy JavaScript source declaration, still seen in systems |
| `text/plain` | Plain text |
| `text/html` | HTML document |

Do not return JSON APIs as `text/javascript` merely so responses can be embedded via a `<script>` tag. That blurs the boundary between data and executable code.

## 2. Content-Type, Accept, and Content-Encoding

These three headers answer three distinct questions.

| Header | Meaning | Example |
|---|---|---|
| `Content-Type` | In what format is the current body represented? | `application/json` |
| `Accept` | Which media types can the client receive? | `application/json, application/problem+json` |
| `Content-Encoding` | How is the representation compressed? | `gzip` or `br` |

Example request:

~~~http
POST /api/users HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json
Content-Encoding: gzip

{"displayName":"Lan"}
~~~

In real usage, the body after decompression must be valid JSON. `Content-Encoding` does not replace `Content-Type`: `gzip` indicates how to decompress, whereas `application/json` indicates the data format after decompression.

### 2.1 Request Content-Type

Clients sending JSON in a body should declare:

~~~http
Content-Type: application/json
~~~

The server can reject unsupported media types with:

~~~http
HTTP/1.1 415 Unsupported Media Type
Content-Type: application/problem+json
~~~

Do not attempt to parse every request body as JSON regardless of `Content-Type`. Doing so gives the endpoint ambiguous behavior and can create bypasses around validation or CSRF controls.

### 2.2 Request Accept

Clients can request JSON responses:

~~~http
Accept: application/json
~~~

If the API only supports representations different from what the client accepts, the server can return `406 Not Acceptable`. Many simple APIs always return JSON and ignore `Accept`; if doing so, document the contract clearly.

### 2.3 Vary when responses depend on Accept

If the server returns HTML or JSON depending on `Accept`, response caches need to know which headers the representation depends on:

~~~http
Vary: Accept
~~~

Omitting `Vary: Accept` can cause shared caches to serve a representation generated for a different request.

If the response also depends on `Origin` in CORS, configure `Vary: Origin` when CORS headers are generated per request origin.

## 3. application/json and UTF-8

RFC 8259 registers the `application/json` media type. JSON exchanged between systems must use UTF-8 for interoperability.

Example:

~~~http
Content-Type: application/json
~~~

JSON MIME does not define a `charset` parameter. Some systems still send `application/json; charset=utf-8` out of habit or for compatibility; parsers may accept it, but applications should not rely on that parameter to determine encoding.

### 3.1 UTF-8 and Unicode

JSON can contain Unicode characters directly:

~~~json
{
  "message": "Xin chào, thế giới",
  "city": "Thành phố Hồ Chí Minh"
}
~~~

Or represent characters via escapes:

~~~json
{
  "message": "Xin ch\u00e0o"
}
~~~

Both forms can represent the exact same value after parsing.

### 3.2 BOM

JSON generators must not emit a UTF-8 BOM at the beginning of JSON text. Parsers may ignore a BOM to support interoperability, yet new JSON outputs must not contain a BOM.

If an API receives JSON from an external system and the parser fails on the very first character, check encoding/BOM rather than arbitrarily stripping leading bytes without understanding the data source.

### 3.3 Do not guess encodings

Do not rely on inspecting content to guess the charset. Agree on UTF-8 in the API contract and verify that both client and server decode using the same encoding.

## 4. Media types with the +json suffix

Some media types use the structured syntax suffix `+json` to indicate that the representation uses JSON syntax while carrying distinct semantics.

Examples:

| Media type | Purpose |
|---|---|
| `application/json` | Standard JSON |
| `application/problem+json` | HTTP error details per Problem Details |
| `application/ld+json` | JSON-LD |
| `application/hal+json` | JSON-based Hypertext Application Language |
| `application/vnd.example.resource+json` | JSON representation using a vendor media type |

The `+json` suffix lets tools identify general JSON syntax, yet does not give these media types identical semantics.

### 4.1 application/problem+json

RFC 9457 defines Problem Details for HTTP APIs. Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-input",
  "title": "Invalid input",
  "status": 400,
  "detail": "The email field has an invalid format",
  "instance": "/requests/req-123"
}
~~~

Clients can parse this representation as JSON while interpreting fields according to the Problem Details contract. Never put stack traces, SQL queries, secrets, or internal details into `detail`.

### 4.2 Vendor media types and versioning

APIs can use vendor media types such as:

~~~http
Content-Type: application/vnd.example.orders+json
Accept: application/vnd.example.orders+json; version=2
~~~

If the version lives in a media type parameter, the server must handle negotiation and `Vary` accordingly. Avoid building complex versioning schemes if a version in the URL or a dedicated header is already clear enough.
## 5. JSON is not JavaScript

JSON has stricter syntax than JavaScript object literals.

Valid JSON example:

~~~json
{
  "name": "Lan",
  "enabled": true,
  "count": 3,
  "items": null
}
~~~

JavaScript object literal that is not valid JSON:

~~~js
const objectLiteral = {
  name: 'Lan',
  enabled: true,
  count: 3,
  callback: () => {}
};
~~~

Key differences:

- JSON requires property names in double quotes.
- JSON strings use double quotes, not single quotes.
- JSON does not support comments.
- JSON has no `undefined`, functions, symbols, or BigInt.
- JSON does not permit `NaN` or `Infinity`.
- JSON does not permit trailing commas.

### 5.1 Do not use eval to parse JSON

Do not do:

~~~js
const data = eval("(" + responseText + ")");
~~~

`eval` executes JavaScript. If the input is attacker-controlled, it can run code in the application's context.

Use:

~~~js
const data = JSON.parse(responseText);
~~~

`JSON.parse` parses JSON syntax and does not execute JavaScript functions or expressions. However, successful parsing does not mean the data is business-valid or trustworthy.

### 5.2 JSONP is a legacy technique

JSONP wraps data in a callback invocation:

~~~js
handleData({
  "name": "Lan"
});
~~~

The browser loads JSONP via a `<script>` tag, so the response is executable JavaScript rather than pure JSON. If the callback name or payload is improperly constrained, JSONP can introduce injection or data exposure.

Do not use JSONP for new APIs. Use Fetch/XHR with explicitly configured CORS. If maintaining legacy JSONP is unavoidable, restrict callback syntax, disallow arbitrary callbacks, and plan for deprecation.

## 6. MIME sniffing and X-Content-Type-Options

Browsers can use heuristics to guess content types in certain situations. If the server declares the wrong MIME type, browsers or intermediaries may interpret content differently than expected.

Example JSON response:

~~~http
Content-Type: application/json
X-Content-Type-Options: nosniff
~~~

`X-Content-Type-Options: nosniff` instructs the browser not to perform certain MIME sniffing behaviors. In particular, it matters when loading scripts and stylesheets with wrong MIME types.

### 6.1 nosniff is not a JSON filter

`nosniff` does not:

- Validate JSON.
- Verify schemas.
- Block all ways browsers display JSON during direct navigation.
- Replace CSP.
- Replace CORS or CSRF protection.
- Prevent XSS in the frontend when the application inserts JSON data into HTML unsafely.

Use accurate MIME types, `nosniff`, and protections tailored to each threat model.

### 6.2 Do not serve JSON under the wrong MIME

An endpoint returning JSON should not declare `text/html` or `text/javascript` just to work around a client bug. Fix the client parser or API contract instead of falsifying the media type.

## 7. Fetch API and handling JSON responses

`response.json()` reads the body and parses it into a JavaScript value. This method does not automatically guarantee that the server declared the right `Content-Type`.

Example:

~~~js
async function loadProfile() {
  const response = await fetch("/api/profile", {
    headers: {
      Accept: "application/json"
    },
    credentials: "same-origin"
  });

  if (!response.ok) {
    throw new Error("API request failed: " + response.status);
  }

  const contentType = response.headers.get("content-type") || "";
  const mediaType = contentType.split(";")[0].trim().toLowerCase();

  if (
    mediaType !== "application/json" &&
    !mediaType.endsWith("+json")
  ) {
    throw new Error("Unexpected response media type");
  }

  return response.json();
}
~~~

The example accepts `application/json` and media types ending in `+json`. An application can enforce a narrower allowlist if the API is only allowed to return a specific representation.

### 7.1 Check status before parsing

Never assume every response carries a JSON body. `204 No Content`, `304 Not Modified`, or error responses from proxies may lack the JSON the client expects.

Define the API contract for every status code and handle bodies accordingly. When parsing fails, distinguish network errors, HTTP errors, and JSON syntax errors.

### 7.2 A parse pass is not a validation pass

`JSON.parse` can succeed even when the schema is wrong:

~~~json
{
  "age": "not a number",
  "role": "admin",
  "unexpected": true
}
~~~

If the API expects `age` to be an integer within a range and `role` is server-determined, separate schema validation and authorization are required. Never trust client-supplied roles, tenant IDs, or permissions.

### 7.3 Limit response size

Do not read unbounded JSON responses from untrusted endpoints. Enforce payload limits on the server, use pagination/streaming for large datasets, and set appropriate timeouts. `response.json()` typically materializes the body to parse it, so huge payloads can consume excessive memory.

## 8. JSON MIME, CORS, and CSRF

JSON MIME relates to CORS preflight, yet it is not a complete CSRF defense.

### 8.1 application/json can trigger preflight

A cross-origin Fetch request with:

~~~http
Content-Type: application/json
~~~

is not a CORS-safelisted `Content-Type`. Browsers normally send an `OPTIONS` preflight before the actual request:

~~~http
OPTIONS /api/update HTTP/1.1
Origin: https://client.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
~~~

The server may reply:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://client.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Vary: Origin
~~~

The browser sends the actual request only if the preflight succeeds under the CORS protocol.

### 8.2 CORS does not replace CSRF protection

HTML forms can send certain cross-origin simple requests with content types such as:

- `application/x-www-form-urlencoded`
- `multipart/form-data`
- `text/plain`

CORS primarily controls whether scripts can read responses and the preflight flow for non-simple requests. It does not prevent all cross-site requests from reaching the server.

If an endpoint relies on automatically sent cookies and mutates state, appropriate CSRF protections are still needed: anti-CSRF tokens, `Origin`/`Referer` checks, `SameSite` cookies, and strict method/`Content-Type` contracts.

### 8.3 Do not accept JSON via text/plain for convenience

Some endpoints accept `text/plain` and parse the body as JSON. This can open the door to simple form requests and weaken preflight assumptions.

If an API expects JSON, enforce `Content-Type: application/json` and reject other media types. Continue enforcing CSRF controls whenever authentication relies on cookies.

### 8.4 CORS credentials

If a cross-origin API requires cookies:

~~~http
Access-Control-Allow-Origin: https://client.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Credentialed CORS cannot be combined with wildcard `Access-Control-Allow-Origin: *`. Allowlist exact origins only, verify `Origin` server-side, and never treat CORS as authorization.
## 9. JSON hijacking and XSSI

JSON hijacking/XSSI refers to risks where another page tries to make the browser load or observe data from a JSON endpoint in an unexpected context.

### 9.1 What is JSON hijacking?

In older browsers, techniques existed to exploit JSON responses loaded via `<script>` tags, especially top-level arrays and cookie-authenticated endpoints. Some historical techniques leveraged JavaScript execution behavior or side effects to exfiltrate data.

Modern browsers include numerous mitigations, yet applications must still protect data and should never assume a JSON response cannot be embedded elsewhere.

### 9.2 Defenses

- Never expose sensitive data via GET endpoints without proper authorization.
- Never return JSONP.
- Use `Content-Type: application/json` and `X-Content-Type-Options: nosniff`.
- Configure CORS allowlists.
- Protect cookie-authenticated endpoints from CSRF.
- Avoid allowing sensitive responses to be loaded as scripts.
- Consider anti-XSSI prefixes for legacy systems if required by your threat model.

### 9.3 Anti-XSSI prefixes

Some systems prepend a prefix such as:

~~~text
)]}',
{"account":"private"}
~~~

The prefix ensures the response is no longer valid pure JSON for older JavaScript parsers or `<script>` elements to evaluate directly as an expression. Clients aware of the protocol strip the prefix before parsing.

This is an application convention, not standard JSON. Do not add prefixes arbitrarily to public JSON APIs because standard clients will fail to parse them. If used, standardize the contract and test all clients.

### 9.4 Do not use prefixes instead of authorization

An anti-XSSI prefix does not replace permission checks. If an attacker calls a legitimate endpoint using their own credentials, the prefix does not stop them from reading the response. The server must still authenticate the user, check permissions, and scope returned data.

## 10. Parsing and validating JSON safely

JSON bodies arriving from browsers, mobile clients, integrations, or external systems are untrusted input.

The workflow should include:

1. Limiting body size.
2. Checking `Content-Type`.
3. Parsing with a standard parser.
4. Validating schema and data types.
5. Checking authorization per field/resource.
6. Normalizing data according to domain rules.
7. Handling errors without leaking internals.

### 10.1 JSON.parse does not execute JavaScript

`JSON.parse` is safer than `eval` because it only parses the JSON grammar. However, the resulting object still holds sender-controlled data.

Never render strings from JSON using `innerHTML`. Use `textContent` or framework bindings with output encoding.

### 10.2 Prototype pollution

JSON can contain special keys such as:

~~~json
{
  "__proto__": {
    "isAdmin": true
  },
  "name": "Lan"
}
~~~

`JSON.parse` does not automatically mutate an object's prototype merely because the `__proto__` key appears. Risks typically arise when an application recursively merges an untrusted object into another object or uses an unsafe merge library.

Defenses:

- Use schema allowlists.
- Strip `__proto__`, `prototype`, and `constructor` keys in structures that do not need them.
- Avoid arbitrary recursive merges with untrusted objects.
- Use `Object.create(null)` for dictionaries where appropriate.
- Keep merge libraries updated and monitor prototype pollution advisories.

### 10.3 Duplicate JSON keys

Example:

~~~json
{
  "role": "user",
  "role": "admin"
}
~~~

Member names inside a JSON object should be unique. When keys repeat, parsers may keep the first value, the last value, or handle them inconsistently, creating ambiguity across components.

For sensitive data or digital signatures, use a parser capable of detecting duplicate keys and rejecting ambiguous payloads. Do not assume standard `JSON.parse` will throw on duplicate keys.

### 10.4 Numeric precision

JavaScript uses `Number` for JSON numbers. Integers exceeding the safe limit `Number.MAX_SAFE_INTEGER` can lose precision.

For example, 64-bit numeric IDs or monetary values can be rounded during parsing. Use strings for large identifiers or decimals requiring exact precision; convert using a decimal/bigint library after validation.

Do not pass `BigInt` directly to `JSON.stringify` because JSON lacks a standard BigInt type.

### 10.5 Limiting depth and complexity

Oversized or deeply nested JSON payloads can exhaust CPU/memory or overload parsers/validators.

Enforce:

- Body size limits.
- Maximum nesting depth via parser/schema if supported.
- Maximum array length and object property count.
- Request timeouts.
- Rate limits.
- A cap on the number of validation errors returned.

Do not limit byte count alone; a small payload with complex structure can still cause resource exhaustion during post-parse processing.
## 11. JSON in HTML and script boundaries

Some applications embed JSON data into HTML to bootstrap the frontend:

~~~html
<script id="bootstrap-data" type="application/json">
{"displayName":"Lan"}
</script>
~~~

`type="application/json"` turns the script element into a data block rather than executable JavaScript in standard usage. However, the HTML parser still processes `<script>` tags using raw-text rules; the sequence `</script>` inside the data can close the element even when inside a JSON string.

### 11.1 Safe serialization for HTML context

Do not inject raw user data into HTML templates. Use a dedicated serializer or escape characters capable of breaking out of the script element, especially the less-than sign `<`. A common approach is converting it into the JSON escape sequence `\u003c` before placing the JSON inside the script element.

Illustrative example:

~~~js
function serializeJsonForScriptElement(value) {
  return JSON.stringify(value).replace(/</g, "\\u003c");
}
~~~

This example illustrates preventing raw HTML tag-opening strings from appearing in a script data block. In production, use a tested helper/template engine that handles additional characters per HTML context. Never reuse the exact same encoder across every HTML context.

### 11.2 Reading the data block

The frontend can read:

~~~js
const element = document.getElementById("bootstrap-data");
const data = JSON.parse(element.textContent);
~~~

`textContent` reads the text inside the data block. Never use `innerHTML` to read or insert data into the DOM unnecessarily.

### 11.3 CSP still plays a role

CSP can restrict script sources and mitigate the impact of certain XSS bugs. However, CSP does not automatically make JSON serialization safe. Encode properly for the HTML context first, then rely on CSP as a supplementary defense layer.
## 12. Building JSON APIs on the server

The server must define media types, status codes, body limits, validation, and access controls.

### 12.1 Express JSON parser

Node.js/Express example:

~~~js
import express from "express";

const app = express();

app.use(express.json({
  type: "application/json",
  limit: "1mb"
}));

function requireJsonContentType(req, res, next) {
  if (!req.is("application/json")) {
    return res.status(415).type("application/problem+json").send(JSON.stringify({
      type: "https://api.example.test/problems/unsupported-media-type",
      title: "Unsupported media type",
      status: 415
    }));
  }
  next();
}

app.post("/api/profile", authenticate, requireJsonContentType, async (req, res) => {
  const result = validateProfileInput(req.body);

  if (!result.ok) {
    return res.status(422).type("application/problem+json").send(JSON.stringify({
      type: "https://api.example.test/problems/validation",
      title: "Invalid input",
      status: 422
    }));
  }

  const profile = await updateProfile(req.user.id, result.value);

  res
    .status(200)
    .type("application/json")
    .set("X-Content-Type-Options", "nosniff")
    .send(JSON.stringify(profile));
});
~~~

This example assumes `authenticate` verifies session/token credentials and `validateProfileInput` validates schema and field-level permissions. Body parsers do not replace validation and authorization.

In real applications, place media type verification middleware ahead of the parser or configure an error handler so every invalid media type request receives a consistent response.

### 12.2 Reject unsupported media types

If an endpoint only accepts JSON, verify `Content-Type` and return `415` when requests do not comply. Do not fall back to parsing `text/plain` or form bodies as JSON if the API contract forbids it.

### 12.3 Do not return internal objects directly

Never serialize an entire database model if it contains:

- Password hashes.
- Reset tokens.
- Internal flags.
- Permission metadata.
- Secret keys.
- Internal paths or debug fields.

Construct a response DTO/allowlist containing strictly the fields the client is authorized to receive.

### 12.4 Error responses

Use meaningful status codes:

| Status | Scenario |
|---|---|
| `400` | Invalid JSON syntax or malformed request |
| `401` | Missing or invalid credentials |
| `403` | Authenticated but lacking permissions |
| `404` | Resource does not exist or may not be disclosed |
| `406` | No representation matches `Accept` |
| `413` | Body too large |
| `415` | Unsupported `Content-Type` |
| `422` | JSON parsed, but data failed validation |
| `429` | Rate limit exceeded |
| `5xx` | Internal server error |

Never return stack traces, SQL errors, or secrets in production JSON error bodies.
## 13. Caching and JSON with sensitive data

JSON APIs can return public data, user-specific data, or secrets. Cache policies must match the data classification.

### 13.1 Sensitive responses

Example:

~~~http
Cache-Control: private, no-store
Content-Type: application/json
X-Content-Type-Options: nosniff
~~~

`private` restricts shared caches from storing the response; `no-store` instructs caches not to store the response at all. Use this for sensitive data per application policy.

### 13.2 Cacheable public responses

For public and stable data:

~~~http
Cache-Control: public, max-age=300
ETag: "catalog-v42"
Content-Type: application/json
~~~

Caching must account for query parameters, `Accept`, `Origin`, `Authorization`, and other inputs affecting the representation. Never cache user-specific responses in shared caches unless the cache key isolates them safely.

### 13.3 Service Workers

Service Workers can cache Fetch responses into Cache Storage. Never cache token responses, private data, or JSON containing credentials merely because the response has `application/json`.

Allowlist cacheable routes, exclude auth endpoints, and define cache eviction on logout or tenant switches.

## 14. JSON uploads and downloads

### 14.1 JSON request bodies

When sending JSON:

~~~js
await fetch("/api/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/json"
  },
  credentials: "same-origin",
  body: JSON.stringify({
    productId: "sku-42",
    quantity: 2
  })
});
~~~

`JSON.stringify` produces JSON text. It does not validate schemas, escape HTML contexts, or secure secret data.

### 14.2 JSON file downloads

If a user needs to download JSON as a file:

~~~http
Content-Type: application/json
Content-Disposition: attachment; filename="export.json"; filename*=UTF-8''export.json
X-Content-Type-Options: nosniff
~~~

`Content-Disposition` controls how the browser handles the downloaded file. JSON MIME still describes the content. For sensitive data, add authorization and appropriate cache policies.

### 14.3 Do not confuse JSON with multipart

A file upload request can use `multipart/form-data` with separate parts. One part might hold JSON metadata, yet the overall request still has the multipart media type with a boundary.

If an API accepts a raw JSON body, use `application/json`. If it accepts files plus multi-part metadata, use a clear multipart contract and validate each part.
## 15. Testing JSON MIME

Use a lab API you control. Never send real user data or credentials to public test endpoints.

### 15.1 Check response headers

Using `curl`:

~~~bash
curl -i -H "Accept: application/json" https://api.example.test/profile
~~~

Verify:

- Status code.
- `Content-Type` is `application/json` or a media type permitted by the API contract.
- `X-Content-Type-Options` has the value `nosniff`.
- Appropriate `Cache-Control`.
- `Vary` lists request headers affecting the representation.

### 15.2 Check request parser

Send in sequence:

~~~bash
curl -i -X POST https://api.example.test/profile \
  -H "Content-Type: application/json" \
  --data '{"displayName":"Lan"}'
~~~

~~~bash
curl -i -X POST https://api.example.test/profile \
  -H "Content-Type: text/plain" \
  --data '{"displayName":"Lan"}'
~~~

If the endpoint only accepts JSON, the second request must be rejected per contract, typically `415`.

### 15.3 Test malformed JSON

Try:

~~~json
{"name":"Lan",
~~~

The server should return an appropriate client error, avoid crashing, omit stack traces, and not log entire sensitive bodies.

### 15.4 Test CORS and CSRF

- Send a cross-origin Fetch with `Content-Type: application/json` and observe the `OPTIONS` preflight.
- Send `form-urlencoded` or `text/plain` from a different-origin lab page.
- Confirm cookie-authenticated endpoints enforce CSRF protection.
- Verify non-allowlisted origins cannot read responses.
- Verify credentialed CORS does not use a wildcard.

### 15.5 Test JSON parser limits

Send payloads exceeding body size, oversized arrays, deep nesting, and invalid strings. Confirm the server caps resources, returns appropriate status codes, and logs safely.

### 15.6 Test JSON inside HTML

Supply lab values such as `</script><script>...`, `<`, `&`, and `U+2028`/`U+2029` inside bootstrap JSON. Confirm the HTML structure does not break and data parses cleanly after safe serialization.

## 16. Common implementation mistakes

### 16.1 Declaring JSON as text/html

Browsers or middleware may treat the body as HTML. Declare `application/json` accurately.

### 16.2 Using eval to parse

`eval` executes JavaScript. Use `JSON.parse` and validate the schema.

### 16.3 Assuming JSON MIME automatically prevents XSS

JSON data can cause XSS if the frontend inserts it into `innerHTML` or serializes it unsafely inside HTML. Use context-aware output encoding.

### 16.4 Assuming application/json automatically prevents CSRF

Certain cross-origin simple requests can still be sent. Use CSRF tokens, Origin checks, and appropriate `SameSite` settings for cookie-authenticated state changes.

### 16.5 Using JSONP for new APIs

JSONP is executable JavaScript, not pure JSON. Use Fetch/XHR and CORS allowlists.

### 16.6 Accepting text/plain and parsing as JSON

This can weaken preflight assumptions and yield ambiguous endpoint behavior. Enforce the contract's media type.

### 16.7 Not bounding JSON bodies

Large payloads or complex structures can cause DoS. Enforce size, depth, timeout, and rate limits.

### 16.8 Trusting all fields once parsed

Valid JSON syntax does not mean valid data. Validate schema, domain rules, and field-level permissions.

### 16.9 Merging untrusted objects

Recursive merges can lead to prototype pollution. Use allowlists and safe merge logic.

### 16.10 Caching private JSON

Shared caches can leak one user's data to another if cache keys are not isolated. Use `private`/`no-store` for sensitive data.

### 16.11 Returning internal errors in JSON

Stack traces, database queries, and secrets in error responses leak sensitive details. Use safe Problem Details and redacted internal logs.

## 17. JSON MIME review process

Before promoting a JSON API to production:

1. Define media types for every request and response.
2. Use `application/json` for general JSON.
3. Use UTF-8 and emit no BOM.
4. Distinguish `Content-Type`, `Accept`, and `Content-Encoding`.
5. Choose status codes `400`/`406`/`413`/`415`/`422` accurately per error.
6. Use `+json` media types with accurate semantics when APIs have specialized representations.
7. Never use JSONP or `eval`.
8. Set `X-Content-Type-Options: nosniff`.
9. Configure CORS allowlists and `Vary` accurately.
10. Protect cookie-authenticated state changes from CSRF.
11. Limit body size, nesting, array length, and processing time.
12. Parse with standard libraries and validate schema/domain rules.
13. Handle duplicate keys, prototype pollution, and numeric precision where relevant.
14. Escape JSON properly for HTML contexts when embedding into documents.
15. Use DTO allowlists; never serialize database models directly.
16. Set appropriate cache policies and exclude token/private responses from Service Worker caches.
17. Never return stack traces or secrets in error JSON.
18. Test browser, proxy, CDN, CORS, and parser boundaries.

## 18. JSON MIME review checklist

- [ ] JSON responses use `Content-Type: application/json` or a `+json` media type per contract.
- [ ] JSON request bodies declare `application/json`.
- [ ] `Content-Type`, `Accept`, and `Content-Encoding` are handled separately.
- [ ] UTF-8 is used consistently; generators emit no BOM.
- [ ] Not relying on a `charset` parameter undefined by JSON MIME.
- [ ] Not returning JSON under `text/html` or JavaScript MIME.
- [ ] Not using JSONP for new APIs.
- [ ] Not using `eval` or `Function` to parse JSON.
- [ ] `X-Content-Type-Options: nosniff` is present.
- [ ] Understood that `nosniff` does not replace validation/CSP/authorization.
- [ ] CORS allowlists and `Vary` are configured accurately.
- [ ] Cookie-authenticated endpoints enforce CSRF protection.
- [ ] JSON endpoints reject unsupported media types.
- [ ] Body size, nesting, array, and timeout limits are enforced.
- [ ] Parsed JSON still goes through schema/domain validation.
- [ ] Duplicate keys and prototype pollution are handled properly.
- [ ] Large integers/decimals do not lose precision.
- [ ] JSON is never inserted into `innerHTML`.
- [ ] JSON embedded in HTML is serialized safely for script elements.
- [ ] Response DTOs contain no secrets or internal fields.
- [ ] Error responses leak no stack traces.
- [ ] Cache policies do not leak private data.
- [ ] Service Workers do not cache token/private responses.
- [ ] Tested `400`/`406`/`413`/`415`/`422` and malformed JSON.
- [ ] Tested CORS preflights and CSRF simple requests.

## 19. Lab exercises

Perform in an API/browser lab you control.

### Exercise 1: Verify JSON MIME

Create an endpoint returning a JSON object. Use DevTools and `curl` to check `Content-Type`, `nosniff`, and `Cache-Control`.

### Exercise 2: Content-Type and Accept

Create an endpoint accepting and returning JSON. Send requests with right/wrong `Content-Type` and varying `Accept` headers. Confirm `415` and `406` per contract.

### Exercise 3: UTF-8 and BOM

Send Vietnamese strings and Unicode characters. Inspect byte encoding and parsers. Create a fixture with a BOM to observe behavior, ensuring your generator emits UTF-8 without BOM.

### Exercise 4: JSON vs JavaScript

Create a JSON endpoint and a legacy JSONP endpoint in the lab. Compare media types, how browsers load them, and risks when responses are used as scripts. Then remove JSONP.

### Exercise 5: CORS preflight and CSRF

From another lab origin, send an `application/json` Fetch and a `form-urlencoded` submission. Observe the preflight and verify the cookie-authenticated endpoint rejects requests lacking CSRF proof.

### Exercise 6: Prototype pollution and duplicate keys

Use test payloads containing `__proto__`, `constructor`, and duplicate keys. Confirm the validator/merge layer behaves per policy and never mutates prototypes unexpectedly.

### Exercise 7: HTML bootstrap JSON

Embed data containing `</script>`, `<`, `&`, and Unicode separators into a data block. Confirm the serializer does not break HTML and the client parses accurately.

### Exercise 8: Caching and error responses

Verify private data uses `no-store`, public responses have accurate `Vary`/`ETag`, malformed JSON leaks no stack traces, and Service Workers do not cache token responses.

## 20. Self-check questions

**1. What is the standard media type for general JSON?**

`application/json`.

**2. How do Content-Type and Accept differ?**

`Content-Type` describes the body being sent; `Accept` describes the media types the client wants to receive.

**3. Does JSON MIME require charset=utf-8?**

No. JSON MIME defines no `charset` parameter; exchanged JSON uses UTF-8.

**4. How does JSON differ from JavaScript object literals?**

JSON has a strict grammar: keys and strings use double quotes, with no comments, functions, `undefined`, or trailing commas.

**5. Why avoid eval for parsing JSON?**

`eval` executes JavaScript that an attacker can control; `JSON.parse` only parses JSON syntax.

**6. Does application/json automatically prevent CSRF?**

No. Cross-origin simple requests can still be sent; cookie-based endpoints require CSRF protection.

**7. What does nosniff do?**

Restricts certain browser MIME sniffing behaviors, especially when loading scripts/styles; it does not validate JSON or replace CSP.

**8. Why is schema validation needed after JSON.parse?**

Parsing only verifies syntax. Types, ranges, allowed fields, and business permissions must still be checked.

**9. At which step does prototype pollution usually occur?**

Usually when merging/assigning untrusted objects into other objects or via libraries handling special keys unsafely; `JSON.parse` alone does not mutate prototypes merely because `__proto__` appears.

**10. When should application/problem+json be used?**

When an API returns Problem Details per RFC 9457 to describe HTTP errors using structured JSON.

## Key Takeaways

`application/json` declares that a body is JSON data, while `Content-Type`, `Accept`, and `Content-Encoding` each have distinct roles. Use UTF-8, standard parsers, schema validation, and accurate MIME types; combine `nosniff` with CORS, CSRF, CSP, authorization, and appropriate cache policies. Valid JSON remains untrusted input until validated against domain rules and access permissions.

## References

- [RFC 8259: The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259.html)
- [RFC 9110: HTTP Semantics — Content-Type and Accept](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 6839: Additional Media Type Structured Syntax Suffixes](https://www.rfc-editor.org/rfc/rfc6839.html)
- [RFC 9457: Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [Fetch Standard](https://fetch.spec.whatwg.org/)
- [MDN: Content-Type](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Type)
- [MDN: X-Content-Type-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Content-Type-Options)
- [OWASP: Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP: DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html)
- [OWASP: Prototype Pollution Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Prototype_Pollution_Prevention_Cheat_Sheet.html)
