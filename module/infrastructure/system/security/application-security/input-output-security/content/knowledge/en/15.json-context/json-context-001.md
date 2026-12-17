# Content-Type application/json and Appropriate Charset

## Objectives and Scope

JSON APIs exchange data as bytes over HTTP. For both sides to interpret the same content, the server must declare the correct media type in `Content-Type`, produce the body using the protocol-mandated encoding, and let the client parse it with a JSON parser. A header claiming `application/json` cannot turn bytes with the wrong encoding into valid JSON; conversely, a valid JSON body declared as `text/html` or `text/plain` may be processed unexpectedly by frameworks, proxies, or browsers.

This lesson belongs to the **JSON context** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain focuses on designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. Configuring `Content-Type` and the charset correctly is part of the data boundary: it helps parsers choose the right interpretation, reduces transcoding errors, prevents certain content-sniffing scenarios, and maintains consistency across gateways, applications, and clients.

In this lesson, it is important to distinguish:

- **Media type**: the type of content being sent, such as `application/json`.
- **Character encoding**: how characters are represented as bytes. JSON exchanged between systems must use UTF-8.
- **Content-Type**: HTTP metadata describing the actual content type of the message body, which may include the media type and parameters defined for that media type.
- **Accept**: a header sent by the client to state which response types it can receive; it does not describe the encoding or type of the request body.
- **Content-Encoding**: how the body is represented at the content-coding layer, such as gzip; this is not a charset.

An important standards point: the `application/json` media type registration does not define a `charset` parameter. RFC 8259 specifies that JSON exchanged between systems must be encoded in UTF-8; adding `charset` to `application/json` does not alter how a standards-compliant recipient interprets it. Some frameworks still emit `application/json; charset=utf-8` for compatibility or implementation convention. What ultimately matters is that the actual body bytes must be UTF-8 and both sides must share a consistent contract.

## 1. JSON Is Text Transmitted as Bytes

JSON defines data syntax such as objects, arrays, strings, numbers, booleans, and `null`. When sent over HTTP, that content becomes bytes. Before a JSON parser reads the syntax, the bytes must be decoded into text using the appropriate encoding.

Example JSON text:

```json
{
  "displayName": "Nguyễn An",
  "active": true,
  "count": 3
}
```

The string `Nguyễn An` contains non-ASCII characters. If the producer encodes it in UTF-8, the Vietnamese characters are represented as UTF-8 bytes. If the producer instead converts to a legacy code page while the header and client still assume UTF-8, the string may suffer garbled diacritics, be rejected, or be interpreted as different content.

Two representations in JSON must be distinguished:

- **UTF-8 bytes**: the encoding of the entire JSON text when transmitted over HTTP.
- **JSON escape**: syntax inside a JSON string, such as `\u00E9`, representing a code point with six ASCII characters inside the JSON text.

A JSON escape is not a charset. A JSON document can represent a character directly using UTF-8 bytes or using the corresponding JSON escape; both are still JSON text transmitted in UTF-8. There is no need to escape all Vietnamese characters into `\uXXXX` to "change the charset".

## 2. Content-Type: Declaring the Correct Media Type

`Content-Type` describes the format of the message body. For an API returning JSON, responses typically declare:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"message":"Xin chào"}
```

For a JSON request, the client should also send the appropriate media type:

```http
POST /api/profiles HTTP/1.1
Content-Type: application/json
Accept: application/json

{"displayName":"Nguyễn An"}
```

Do not declare a JSON body as `text/plain`, `text/html`, or `application/x-www-form-urlencoded` just because the body is sent as bytes or is readable as a string. The media type must describe the actual content so middleware and parsers apply the right rules.

### 2.1. Content-Type vs. Accept

| Header | Direction | Meaning | Example |
| --- | --- | --- | --- |
| `Content-Type` | Describes the body of the current message | What type is this body actually? | Request body is `application/json`; response body is `application/json`. |
| `Accept` | Client to server | What response types can the client receive? | `Accept: application/json`. |

`Accept: application/json` does not turn a request body into JSON, nor does it tell the server the charset of the request. A request can send JSON and expect a JSON response, so both headers may be present. If the server does not support the media type requested by the client, it may return `406 Not Acceptable` according to its content negotiation policy. If the server does not support the media type of the request body, the appropriate response is typically `415 Unsupported Media Type`.

### 2.2. application/json and Related Media Types

`application/json` is the standard media type for JSON. Some APIs use media types with the `+json` structured syntax suffix, for example:

- `application/problem+json` for errors following the Problem Details format.
- `application/vnd.example.profile+json` for a vendor-specific JSON format.

Do not validate the header using a substring search such as `contentType.includes("json")`. Parse the media type and perform an exact comparison against the endpoint policy. If an endpoint supports a set of JSON media types, explicitly list the allowed types, including `+json` subtypes if they are genuinely supported.

Do not automatically accept every media type just because its name contains `json`. An endpoint that only accepts `application/json` can reject `text/json` or custom types outside the contract.

### 2.3. Handling Missing, Incorrect, or Ambiguous Headers

At the API boundary:

- Specify whether the endpoint requires `Content-Type`. For endpoints accepting JSON, a supported JSON media type should generally be required.
- Parse headers according to HTTP syntax; media types are case-insensitive, but avoid uncontrolled raw string matching.
- Reject unsupported media types with `415` before invoking the JSON parser.
- Explicitly handle unsupported parameters. If the contract only accepts UTF-8, do not allow the client to pick a legacy charset.
- Reject duplicate or conflicting `Content-Type` headers if proxies and the application could interpret them differently.
- Do not guess the media type from the body content or file extension when the endpoint has a fixed contract.

If an endpoint accepts multiple body types, use a dedicated parser per media type and enable only the types actually needed. Do not try JSON, XML, form, and text sequentially until one parser succeeds; arbitrary fallback can create discrepancies across layers.

## 3. Charset for application/json

### 3.1. UTF-8 Is the Encoding for Exchanged JSON

RFC 8259 specifies that JSON exchanged between systems must be encoded in UTF-8. Therefore:

- Producers must serialize JSON into UTF-8 bytes.
- Consumers must read JSON as UTF-8, without depending on the OS default encoding or locale.
- Do not use `ISO-8859-1`, Windows-1252, Shift_JIS, or arbitrary charsets for inter-system JSON APIs.
- Do not guess the encoding by trying multiple code pages until the text looks readable.

The JSON format can represent Unicode characters directly or with `\uXXXX` escapes; that does not change the wire encoding requirement for JSON text. A JSON document containing only ASCII due to escaping all Unicode characters should still be transmitted under the UTF-8 contract.

### 3.2. Should You Add charset=utf-8 to Content-Type?

The `application/json` registration does not define a `charset` parameter. Under RFC 8259, adding this parameter has no effect on a standards-compliant recipient. Thus, a concise and contract-compliant response can simply be:

```http
Content-Type: application/json
```

Many frameworks or legacy systems emit:

```http
Content-Type: application/json; charset=utf-8
```

This is a common compatibility convention, but this parameter must not be used to allow a JSON API to switch to another encoding. If a framework automatically adds `charset=utf-8`, verify that the body is genuinely UTF-8 and that clients handle it reliably. When designing a new API, prefer the `application/json` media type and clearly document that the body uses UTF-8.

If a client sends `charset=iso-8859-1` while the endpoint requires UTF-8 JSON, do not convert bytes to Latin-1 just to follow the header. Enforce a consistent contract: you may reject unsupported parameters or accept the UTF-8 parameter as a compatibility convention; never let one layer use UTF-8 while another layer uses a different charset.

### 3.3. JSON Charset Differs from HTML Charset

HTML typically declares encoding in the HTTP `Content-Type` or in the HTML document's metadata, such as `text/html; charset=utf-8`. HTML charset rules should not be applied mechanically to `application/json`.

For example:

```http
Content-Type: text/html; charset=utf-8
```

is a meaningful declaration for HTML. A JSON API, however, should use `application/json` with UTF-8 bytes. Do not use `text/html; charset=utf-8` to send JSON just because the content contains Vietnamese diacritics; browsers may process the body as HTML and introduce additional rendering risks.

## 4. BOM and Invalid Byte Sequences

### 4.1. UTF-8 BOM

The UTF-8 BOM is the three bytes `EF BB BF` at the start of a file. RFC 8259 specifies that generators must not add a BOM to JSON text transmitted over a network. Parsers may ignore a BOM for interoperability, but applications should not rely on every parser behaving the same way.

For JSON APIs:

- Serializers should emit UTF-8 JSON without a BOM.
- Consumers should use a standards-compliant JSON parser or decoder; do not blindly strip the first three bytes of every payload.
- If a system must accept a BOM from legacy file imports, do so only in an import flow with an explicit contract and clear tests; do not generalize that rule to network APIs.

### 4.2. Invalid UTF-8

Byte sequences that are invalid in UTF-8 do not form valid JSON text under the required encoding. For example, truncated sequences, standalone continuation bytes, overlong encodings, or bytes representing surrogates must be handled explicitly.

For JSON requests, invalid UTF-8 data should be rejected rather than silently replaced with `U+FFFD` before continuing validation or writing data. Replacement can cause two different byte payloads to become the same string, creating discrepancies in account names, keys, paths, or logs.

Do not use arbitrary charset fallbacks. If the decoder reports an error, return a structured request error, write a redacted log, and do not expose stack traces or raw payload bytes to the client.

### 4.3. Distinguishing Encoding Errors from JSON Errors

These are two separate steps:

1. **Decode bytes**: convert UTF-8 bytes into Unicode text. If the bytes are invalid, this is an encoding error.
2. **Parse JSON**: verify whether the text conforms to JSON syntax. If brackets, quotes, or tokens are invalid, this is a JSON error.

For example, a body with valid UTF-8 bytes containing `{name: 'An'}` is a JSON syntax error because the key name and string use single quotes. Conversely, a body with JSON-looking bytes containing an invalid UTF-8 sequence must be rejected at the decode step before the JSON parser processes it.

Distinguishing these errors helps the API return appropriate error codes, gives telemetry clear root causes, and ensures tests properly cover the parser boundary.

## 5. Content-Encoding Is Not a Charset

HTTP has the `Content-Encoding` header to describe the content coding applied to the body, such as gzip or br. This is a payload compression/transformation layer, distinct from character encoding.

For example:

```http
Content-Type: application/json
Content-Encoding: gzip
```

The body is compressed with gzip, yet the content after decompression is still UTF-8 JSON. The general processing flow is:

```text
HTTP bytes
   │
   ▼
Decode content coding (gzip/br) if present
   │
   ▼
UTF-8 JSON bytes
   │
   ▼
Strict UTF-8 decode
   │
   ▼
JSON parse
   │
   ▼
Schema validation + authorization
```

Setting `charset=utf-8` does not decompress gzip; `Content-Encoding: gzip` does not change the charset either. Do not confuse the two headers.

Compression also creates resource risks: a small compressed body can decompress into a massive payload. Limit both the transfer size, decompressed size, processing time, and JSON structural depth/size. Do not rely solely on the `Content-Length` of the compressed body.

## 6. Handling JSON Requests Safely

A JSON ingestion pipeline should have a clear order and limits:

1. **Gateway/server limits**: limit total bytes, read rate, timeout, and decompressed size.
2. **Media type check**: confirm `Content-Type` belongs to the JSON set supported by the endpoint.
3. **Content coding handling**: decompress only supported codings and bound the output size.
4. **UTF-8 decode**: use a strict decoder or framework parser that guarantees equivalent behavior.
5. **JSON parse**: reject invalid syntax, excessive nesting depth, or oversized payloads.
6. **Schema validation**: verify types, required fields, extra fields, lengths, value ranges, and cross-field relationships.
7. **Authorization**: verify that the authenticated actor has permission to act on the target resource and tenant.
8. **Business logic**: write only permitted fields via DTOs/parameterized queries and appropriate transactions.

Illustrative Express/Node.js example:

```ts
app.post("/api/profiles", async (req, res) => {
  // Middleware before the route must bound the body and parse UTF-8 JSON properly.
  if (!req.is("application/json")) {
    return res.status(415).json({ error: "unsupported_media_type" });
  }

  const actor = requireAuthenticatedPrincipal(req);
  const input = validateProfileRequest(req.body);
  await authorize(actor, "profile:update", input.profileId);

  const result = await updateProfile(actor, input);
  return res.status(200).type("application/json").json(result);
});
```

`req.is()` and body parser middleware depend on the Express version/configuration; this is an illustration of the flow, not a complete parser configuration. In production, configure the parser to accept only JSON, enforce `limit`, verify UTF-8 according to parser behavior, and handle parse errors in error middleware. Do not let middleware read the same body using different charsets.

### 6.1. Error Codes and Responses

The API can distinguish boundary errors:

| Scenario | Typical Response | Meaning |
| --- | --- | --- |
| Unsupported media type | `415 Unsupported Media Type` | The endpoint does not accept the sent body type. |
| Body too large | `413 Content Too Large` | The request exceeds size limits. |
| Invalid UTF-8 or malformed JSON syntax | `400 Bad Request` | The body cannot be parsed under the contract. |
| Valid JSON but invalid schema | `400` or `422` per API contract | Structure/values violate endpoint rules. |
| Unauthorized actor | `403 Forbidden` or resource-hiding response per policy | Valid data does not mean the operation is allowed. |

Do not return the raw body, invalid bytes, internal file paths, stack traces, or parser internals to the client. Use stable error codes and write redacted detail logs.

## 7. Producing JSON Responses Safely

The server should use the framework's JSON serializer rather than manual string concatenation. The serializer generates JSON text; the response layer must emit UTF-8 bytes and declare the correct `Content-Type`.

```ts
res
  .status(200)
  .set("Content-Type", "application/json")
  .set("X-Content-Type-Options", "nosniff")
  .send(JSON.stringify({ message: "Xin chào", active: true }));
```

This example uses `JSON.stringify()` for illustration; in real applications, prefer `res.json()` or the official response serializer to keep headers, encoding, and serialization errors consistent. Verify that the framework does not transcode the body to another charset.

For JSON responses:

- Serialize only DTOs containing publicly allowed fields; do not directly serialize sessions, ORM entities, or internal objects.
- Emit `Content-Type: application/json` and UTF-8 bytes.
- Do not HTML-escape the entire JSON before serialization.
- Do not concatenate JSON strings or use JSONP to bypass CORS.
- Set an appropriate cache policy; responses containing personal or per-user data typically need `Cache-Control: private` or `no-store` depending on business requirements.
- Consider `X-Content-Type-Options: nosniff` to reduce the chance of browsers interpreting the response as another type.
- If error responses use `application/problem+json`, declare that exact media type and serialize using the same UTF-8 rules.

`nosniff` is an additional defense layer for how browsers handle content; it does not fix an incorrectly encoded body, does not validate JSON, and does not replace authorization or output encoding.

### 7.1. A JSON Response Is Not HTML

Do not return JSON with `Content-Type: text/html` just to make it easier to view in a browser. When a response is declared as HTML, the browser can parse the content as markup. If users need to inspect JSON, use a viewer or a client that parses JSON; do not change the media type for debugging convenience.

Conversely, do not assume `Content-Type: application/json` makes data safe when the application takes a field and assigns it to `innerHTML`. JSON only defines the response format; when data is used in the DOM, JavaScript, URLs, SQL, or logs, that sink still needs its own safe API.

### 7.2. JSON Embedded in HTML Is a Different Case

A standalone JSON API response is normally not processed by an HTML parser as an HTML document. However, if the server inserts JSON text directly into a `script` tag inside HTML, the HTML parser processes the document first and can recognize `</script>` right inside a JSON string.

For bootstrap data embedded in HTML, script-safe JSON serialization is required to escape characters that can close the script element; `Content-Type: application/json` on a separate endpoint does not address the inline script case. Prefer a separate JSON API, or use a serialization helper specifically designed for the script context.

## 8. Clients Sending and Receiving JSON

Clients should declare `Content-Type` when sending a JSON body and `Accept` when expecting JSON:

```js
const response = await fetch("/api/profiles", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/json"
  },
  body: JSON.stringify({ displayName: "Nguyễn An" })
});

if (!response.ok) {
  throw new Error(`API request failed: ${response.status}`);
}

const profile = await response.json();
```

`fetch()` does not automatically add `Content-Type: application/json` just because the body is a JSON string. Set the header explicitly. If the body is `FormData`, let the browser set the multipart boundary automatically; do not attach `application/json` to form data.

`response.json()` parses the response body according to Fetch rules. If the API returns the wrong media type or byte encoding, the client may fail to parse or behave differently across environments. The client can inspect `Content-Type` to detect contract mismatches, though the server remains responsible for ensuring the response is correct.

Do not read `response.text()`, guess a charset by locale, and manually decode across multiple code pages. If an API complies with JSON, the response body must be UTF-8. For APIs that need to support other formats, use separate endpoints/media types with separate parsers and contracts.

## 9. Content-Type, Browsers, and Security Controls

### 9.1. Content Sniffing

Some clients or browsers may attempt to guess the content format when headers are missing or ambiguous. Incorrect guessing can cause content to be processed in unintended ways. APIs must emit the correct `Content-Type`; browser-facing responses can add `X-Content-Type-Options: nosniff` to instruct browsers not to sniff in standardized contexts.

Do not rely on `nosniff` to tolerate incorrect headers. If the body is JSON, declare JSON. If the body is HTML, declare HTML. If an endpoint does not accept a media type, reject it before parsing.

### 9.2. CORS and CSRF Are Separate Controls

`Content-Type: application/json` can affect whether a cross-origin request requires a CORS preflight, but it is not an authentication or authorization mechanism. CORS controls whether browsers allow JavaScript on another origin to read the response; it does not replace CSRF defenses for cookie-authenticated endpoints.

For cookie-authenticated endpoints, enforce an appropriate CSRF policy, SameSite, allowlisted Origin checks, and tokens when needed. For bearer tokens, protect the token, verify audience/scope, and enforce server-side authorization. Do not allow all origins or trust `Origin` as an identity.

### 9.3. Do Not Use Media Type to Make Access Decisions

Clients can set `Content-Type` and `Accept` themselves. These headers describe format; they do not prove who sent the request. Do not rely on `Content-Type: application/json`, `Accept: application/json`, or a custom header to grant access. Authentication and authorization must be based on verified credentials and server-side policy.

## 10. Testing Content-Type and Charset

Testing should cover headers, body bytes, parsers, and final responses. A suggested test suite:

| Request/response | Expected outcome |
| --- | --- |
| `Content-Type: application/json`, valid UTF-8 body | JSON parses successfully. |
| `Content-Type: application/json; charset=utf-8`, valid UTF-8 body | Accepted if contract/framework supports the compatibility parameter; body must still be UTF-8. |
| Legacy declared charset such as `iso-8859-1` | Rejected under UTF-8 API policy; do not switch decoder based on that header. |
| Missing `Content-Type` on a JSON-only endpoint | Returns media type error per contract, typically `415`. |
| `Content-Type: text/plain` with a JSON-looking body | Do not auto-parse as JSON if the endpoint does not support text/plain. |
| JSON text with invalid UTF-8 bytes | Rejected, not silently replaced with `U+FFFD`. |
| Malformed JSON syntax with valid UTF-8 bytes | Returns JSON parse error. |
| JSON body with BOM | Producer tests must emit no BOM; consumers handle according to consistent parser policy. |
| Gzip body containing UTF-8 JSON after decompression | Decompress per supported coding, bound output, then parse UTF-8. |
| JSON response | Accurate `Content-Type` header, UTF-8 body, and only permitted DTO fields. |

### 10.1. Testing Actual Bytes

Do not only construct tests from strings in source code and assume wire encoding has been tested. Runtimes typically encode strings into UTF-8 automatically before sending. To test the decoder, construct explicit byte arrays:

```ts
const validUtf8 = new Uint8Array([
  0x7B, 0x22, 0x6E, 0x61, 0x6D, 0x65, 0x22, 0x3A,
  0x22, 0xE1, 0xBA, 0xBF, 0x22, 0x7D
]);

const invalidUtf8 = new Uint8Array([
  0x7B, 0x22, 0x6E, 0x61, 0x6D, 0x65, 0x22, 0x3A,
  0x22, 0xC0, 0xAF, 0x22, 0x7D
]);

const decoder = new TextDecoder("utf-8", { fatal: true });
const validText = decoder.decode(validUtf8);
// invalidUtf8 must cause the decoder to throw an error.
```

The valid byte sequence illustrates JSON containing the character `ế` in UTF-8. The bytes `C0 AF` in the second example form an overlong sequence, which a strict decoder must reject. In integration tests, send those bytes using an HTTP client capable of transmitting a raw body to verify that gateways and frameworks do not alter the data before the parser.

### 10.2. Testing Consistency Across Layers

Test the same request through the CDN/gateway, reverse proxy, framework, and service:

- Do all layers interpret media types and parameters the same way?
- Are duplicate or conflicting headers rejected?
- Does any layer automatically fall back to a default charset?
- Does any layer decompress the body without bounding the decompressed size?
- Do the gateway and backend produce the same outcome on BOM, invalid UTF-8, or malformed JSON syntax?
- Do error responses declare the proper media type and avoid leaking request content?

## 11. Common Implementation Mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Sending UTF-8 JSON but declaring `text/html` | Browsers or middleware may process the body as HTML. | Declare `application/json`. |
| Declaring `application/json` while encoding body in a legacy charset | Non-ASCII characters are corrupted or layers interpret them differently. | Serialize UTF-8; do not rely on arbitrary charsets. |
| Thinking `charset=utf-8` converts the body to UTF-8 | Headers do not convert bytes. | Configure the serializer/encoder to actually emit UTF-8. |
| Using `Accept` instead of `Content-Type` | The server does not know the exact media type of the request body. | Send `Content-Type` for the body and `Accept` for the desired response. |
| Parsing the header with `includes("json")` | Erroneously accepts unsupported media types or parameters. | Parse the media type and compare against an exact allowlist. |
| Falling back to Windows-1252 when UTF-8 fails | Can turn invalid bytes into different values across systems. | Use strict UTF-8 decoding and reject invalid input. |
| Adding a BOM to JSON APIs | Incompatible with network JSON requirements; parsers may behave differently. | Ensure producers do not emit a BOM. |
| Ignoring Content-Encoding | Compressed JSON is parsed as malformed text or processed out of order. | Decode content coding first, then decode UTF-8 and parse JSON. |
| Not bounding decompressed body size | Small compressed payloads can expand enormously. | Limit transfer bytes, decompressed bytes, time, and structure. |
| Trusting Content-Type to grant permissions | Clients can set headers themselves and spoof them. | Perform independent server-side authentication/authorization. |
| Returning JSON as `text/html` for easy viewing | May trigger HTML parsing or content sniffing. | Keep the accurate media type and use a JSON viewer tool. |

## 12. Review Checklist

- [ ] Endpoints specify permitted media types and emit/accept the exact `application/json` or supported `+json` subtype.
- [ ] `Content-Type` is used to describe the body; `Accept` is used for content negotiation, without confusing the two headers.
- [ ] JSON bodies are serialized into UTF-8 bytes; they do not depend on machine locale or default charset.
- [ ] Legacy charsets are not used for exchanged JSON; the `charset` parameter is not treated as a way to alter JSON encoding.
- [ ] If a framework emits `charset=utf-8`, the actual body bytes are still UTF-8 and clients are compatible.
- [ ] Producers do not add a UTF-8 BOM to JSON network bodies.
- [ ] Invalid UTF-8 is rejected at the boundary; no automatic fallback or silent character replacement in business data.
- [ ] UTF-8 decoding and JSON parsing are separate steps with distinct errors/telemetry.
- [ ] Missing or wrong media types are handled before the parser; no arbitrary sniffing or trying multiple parsers.
- [ ] Content-Encoding is handled separately from charset; decompressed size limits are enforced.
- [ ] Body size, JSON depth, element count, parse time, and field count are bounded.
- [ ] Responses use a JSON serializer, DTO allowlist, accurate `Content-Type`, and UTF-8 bytes.
- [ ] `X-Content-Type-Options: nosniff` is considered; it is not treated as a substitute for accurate headers or validation.
- [ ] CORS, CSRF, authentication, and authorization are configured independently of media type.
- [ ] Tests exist for valid/invalid UTF-8, BOM, charset parameter, missing/wrong media type, compressed bodies, duplicate headers, and JSON responses.

## Conclusion

`Content-Type: application/json` indicates that the body is JSON; it does not automatically convert bytes or validate data. JSON exchanged between systems must be transmitted in UTF-8. The `application/json` registration does not define a `charset` parameter, so `charset=utf-8` is merely a compatibility convention in some frameworks and does not replace producing actual UTF-8 bytes. Distinguish `Content-Type`, `Accept`, and `Content-Encoding`; reject unsupported media types, decode UTF-8 strictly, parse JSON, and then perform schema validation and authorization. Responses require a JSON serializer, DTO allowlists, and accurate headers; `nosniff`, CORS, and CSRF are separate layers that must be configured for their specific purposes.
