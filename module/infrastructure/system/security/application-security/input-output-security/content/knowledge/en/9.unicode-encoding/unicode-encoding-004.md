# Decode Once at the Boundary

In the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` module, data decoding must be performed deliberately at the protocol or format boundary responsible for that encoding layer. When multiple layers decode the same value, the data's meaning can change after it has already been validated. A proxy may inspect an encoded string, the framework decodes it once, and then a service decodes it again—producing separators, control characters, or syntax that earlier layers never saw. This is a common root cause of double decoding, parser differentials, and validation bypasses.

The "decode once at the boundary" principle means each encoding layer is decoded exactly once by the component that owns that layer, according to a defined contract. It does not mean an entire payload undergoes only a single decode operation regardless of format. A request may validly contain multiple layers such as HTTP transfer/content coding, UTF-8, URL percent-encoding, and JSON escapes; each layer requires its own processing step, in the right order, using the right parser, with bounded limits. The application must not re-decode the same layer simply because a value still contains `%`, `\\u`, or encoding-like substrings.

## 1. Where Encoding and Decoding Sit in the Data Flow

Encoding represents data under a rule for transmission or embedding inside another format. Decoding restores the data under the corresponding rule. Common layers include:

| Layer | Format example | Responsible boundary |
|---|---|---|
| Byte stream → characters | UTF-8 in HTTP body | HTTP/framework parser per contract-supported charset |
| URL component | Percent-encoding in path/query | URL/router/form parser per protocol rules |
| Form body | `application/x-www-form-urlencoded` | Form parser; handles `+` under form rules |
| JSON | Escapes such as `\\n`, `\\uXXXX` | JSON parser/serializer |
| HTML | Character references such as `&amp;` | Browser HTML parser or dedicated HTML parser |
| Base64 | String encoding bytes | Component receiving the defined Base64 field |
| Compression | gzip, br, or other compression formats | HTTP stack or configured decompressor |

Not every string that resembles an encoding needs decoding. A username field may legitimately contain `%`, `+`, `&`, or slashes as literal data. Decode only when the protocol or schema specifies that the field carries the corresponding encoding.

```mermaid
flowchart TD
    A[Bytes from network] --> B[HTTP stack: framing and content coding]
    B --> C[Decode charset per contract]
    C --> D[URL, form, or JSON parser]
    D --> E[Canonicalize per data domain]
    E --> F[Validate schema, value range, and business rules]
    F --> G[Domain and service]
    G --> H[Output encode per sink]
```

Each layer must know how far the data it receives has already been processed by upstream parsers. A layer should not guess encoding state by scanning for `%` or `\\u` and decoding further.

## 2. Why Double Decoding Is Dangerous

Double decoding occurs when the same encoding layer is decoded multiple times. After the first decode, the resulting string may still contain a valid representation in that encoding; a second decode continues altering the data.

Illustrative example with percent-encoding:

| State | Illustrative value | Meaning |
|---|---|---|
| URL input | `%252e%252e` | Each `%25` represents a literal `%` |
| After first decode | `%2e%2e` | Still looks like a percent-encoded string |
| After second decode | `..` | Has become a parent-directory component |

If a gateway validates the result after the first decode while a service decodes it again before constructing a filesystem path, the service sees a component that the gateway never inspected. The same applies to `%252F` turning into `%2F` and then `/`, or control characters represented across multiple layers.

The risk is not limited to path traversal. Double decoding can:

- Introduce separators, dots, NUL bytes, or control characters after validation has already run.
- Alter parameter names, JSON keys, identifiers, or field boundaries.
- Cause WAFs, proxies, routers, and applications to interpret the request differently.
- Skew cache keys, signatures, audit logs, or authorization rules because layers operate on different representations.
- Turn data intended strictly as text into syntax interpreted by a downstream parser.

The solution is to identify which parser owns each encoding layer, let only that parser decode it, and pass the parsed value forward in an explicit type/representation. If post-decode data still contains encoding-like sequences, treat them as literal data unless the schema defines a distinct nested encoding layer.

## 3. Distinguishing Common Encoding Types

### Percent-Encoding in URLs

Percent-encoding represents bytes as `%HH` within a URL component. Distinguish between path, query, fragment, and form encoding. In queries following `application/x-www-form-urlencoded`, `+` typically represents a space; in a URL path, `+` is normally a literal plus sign. Do not apply a single generic decode function to every part of a URL.

Use a URL parser/framework to parse the URL and extract components. Verify whether the framework returns paths/queries in raw or decoded form. Avoid calling `decodeURIComponent` or equivalent on values already decoded by the router/query parser. For inputs containing encoded separators like `%2F` or `%5C`, establish a uniform policy across proxy, router, and application; reject when layers cannot guarantee identical interpretation.

Node.js example: `URLSearchParams` already parses and decodes form-style query parameters. The returned value is already parsed—do not call `decodeURIComponent` again:

```javascript
const url = new URL(request.url, "https://service.example");
const parsedQueryValue = url.searchParams.get("q");

// parsedQueryValue has already been parsed by URLSearchParams under query rules.
// Do not call decodeURIComponent(parsedQueryValue) again.
const query = validateSearchText(parsedQueryValue ?? "");
```

`parsedQueryValue` has already been processed by the parser according to `URLSearchParams` rules; it is no longer a raw query string from the request. Naming variables to reflect parsed state helps prevent downstream layers from accidentally re-decoding them.

### Form URL-Encoded

For `application/x-www-form-urlencoded`, the parser handles `+` according to form rules and percent-decodes values. Do not use a URL path decoder to parse form bodies or vice versa. Validate `Content-Type`, supported charset, field count, and body size before processing. If the framework already populates a map of fields, do not decode individual values a second time.

### JSON Escapes

A JSON parser processes escape sequences such as `\\n`, `\\t`, `\\"`, and `\\uXXXX` when constructing strings. After `JSON.parse` or an equivalent parser, values are already Unicode strings in memory. Do not run another pass of JSON unescaping on individual fields.

```javascript
const body = JSON.parse(requestBodyText);
const displayName = validateDisplayName(body.displayName);

// body.displayName has already had escapes decoded by the JSON parser.
// Do not call unescapeJson(body.displayName).
```

If a JSON field is defined to contain another JSON document as a string, that is a separate nested format layer. Parse a second time only when the schema defines that field as JSON text, apply size/depth limits, and use a standard JSON parser. Do not infer this merely because a string happens to start with `{` or `[`.

### Charset and Unicode

Charset decoding converts bytes into characters. For HTTP bodies, the application must define supported charsets by contract; UTF-8 is typically the right default for modern APIs. If a byte sequence is invalid, reject it instead of silently substituting replacement characters and running validation on altered data.

After UTF-8 decoding, strings in the runtime are already Unicode. Do not attempt to UTF-8 decode them again as if they were still raw bytes. If a field genuinely carries Base64 or another byte representation, the schema must state so explicitly and the corresponding decoder must be called once at that field's boundary.

Unicode normalization (such as NFC) is a canonicalization step distinct from charset decoding. Normalize only when field semantics allow it, and do so before validation/lookup under the same rules across every component. Never use normalization to "fix" invalid byte sequences or replace strict decoding.

### HTML Character References

HTML parsers interpret character references such as `&amp;` inside HTML documents. Applications should generally not HTML-decode user data before storing or validating it. If the content is plain text, store the contract-parsed value and output-encode it when rendering into an HTML text/attribute context. If the product permits rich HTML, use a dedicated allowlist sanitizer and still render appropriately per context.

Do not use HTML entity decoding as a generic normalization step for URLs, JSON, or domain data. The same string can carry different meanings in HTML versus other formats.

### Base64 and Compression

Base64 is merely a textual representation of bytes; it does not authenticate the source, make data safe, or prove inner contents are valid. Decode Base64 only for fields defined in the schema as Base64, validate alphabet/padding, enforce input and output size limits, and validate the resulting byte format.

Compression is also a separate layer. The HTTP stack may decompress content coding before handing the body to the framework. Do not decompress the same gzip/br layer again if the framework already supplies decompressed content. Always limit decompressed size, expansion ratio, time, and memory to prevent decompression bombs.

## 4. Choosing the Right Boundary to Own Decoding

The boundary is the component that understands the protocol or schema carrying the encoding. Examples:

| Data | Component that should own decoding | What to do after decoding |
|---|---|---|
| HTTP body bytes | HTTP server/framework per configured charset and Content-Encoding | Bound body size, parse media type, reject malformed byte sequences |
| URL path/query | URL/router parser | Validate parsed components; avoid manual re-decoding |
| Form body | Form parser | Check field count, types, lengths, and value ranges |
| JSON body | JSON parser | Schema validation on parsed object; limit depth/size |
| Base64 field in JSON | Schema field decoder at application boundary | Bound output bytes, validate format and contents |
| Archive entry | Archive library inside an isolated worker | Canonicalize paths, check containment, and bound extraction |
| HTML output | HTML serializer/template engine at sink | Encode per text/attribute context; sanitize if rich HTML is required |

If multiple services receive an already-decoded field, define the internal contract explicitly: what parsed types the source service sends, which encodings still remain, and whether the receiving service must parse a nested layer. Avoid passing strings that are "maybe already decoded" without an explicit definition.

## 5. Safe Processing Order

A practical pipeline should follow a clear order suited to each protocol:

1. **Receive bytes and bound early:** enforce request/header/body limits, timeouts, field counts, and file sizes before unbounded allocation.
2. **Process protocol layers:** handle HTTP framing, transfer/content coding, and configured charsets; reject unsupported or malformed forms.
3. **Parse by format:** use the appropriate URL, form, JSON, multipart, or file parser. Do not split complex syntax with regex/substring.
4. **Do not decode repeatedly:** track which layers parsers have already handled; do not re-run a decoder for the same layer on the same value.
5. **Canonicalize when needed:** normalize Unicode, paths, or identifiers according to domain rules without altering semantics outside the contract.
6. **Validate:** verify types, schemas, allowlists, lengths, value ranges, and business invariants on the exact representation the application will use.
7. **Authorize:** verify the actor is allowed to act on the specific resource; validation does not grant authorization.
8. **Use safe APIs:** use prepared statements, path APIs, argument arrays, serializers, and typed objects instead of string concatenation.
9. **Encode at the sink:** when emitting HTML, JavaScript, URLs, JSON, or logs, encode for the exact final context.

Do not move output encoding upstream to input as a substitute for validation. HTML-encoding an input prior to storage can cause double-encoded output on display or lead to decoding elsewhere. Store data in its domain meaning; encode when placing it into a target context.

## 6. Avoiding Parser Differentials Across Proxies, Frameworks, and Services

Double decoding often co-occurs with parser differentials: components disagree on how far a request has been parsed. For example, a proxy leaves the path encoded, a router decodes once, middleware decodes further, and a controller receives a third value. One layer may enforce an allowlist on the first string while a downstream layer uses a different string.

Required mitigations:

- Document in the architecture which component parses HTTP, URLs, forms, and bodies; avoid two libraries parsing the same raw field under different configurations.
- Align rules on encoded slashes/backslashes, duplicate query parameters, malformed percent sequences, charsets, and duplicate JSON keys.
- Reject malformed or ambiguous requests rather than letting layers recover in different ways.
- Do not rely on WAF/gateway validation as a reason to skip validation in the consuming service.
- Pass typed objects/values across internal layers after parsing rather than forwarding raw request strings across multiple services.
- When raw bytes are needed to verify a webhook signature, keep the raw body separate for signature verification; parse the content once after verification per protocol. Never treat the raw body as a validated object.

For signatures, ordering may depend on the protocol. Some webhooks require verifying signatures over the exact raw bytes before JSON parsing; never parse and re-serialize assuming the resulting bytes match the original. Even after a valid signature, the payload still requires schema validation, authorization, and safe handling.

## 7. Example: URL Paths and File Download Controls

Suppose an API exposes a file download endpoint. An error-prone design accepts a path string, decodes it in middleware, validates it, and then decodes it again in the controller before joining it with a storage directory.

Safer design:

1. The router parses the URL under a single configured rule and provides parsed parameters.
2. The endpoint accepts only a `fileId` matching a strict schema/allowlist, not an arbitrary filesystem path.
3. The service looks up metadata by `fileId` and checks tenant and access permissions.
4. The storage layer retrieves a server-managed object key, resolves it against a fixed root, and uses safe file APIs.
5. The response sets appropriate `Content-Type`/`Content-Disposition`; the original filename is treated as untrusted text and encoded per header/UI context.

If a feature genuinely must accept relative paths, parse and canonicalize exactly once per contract, reject absolute/drive/UNC/device paths, verify containment by path components, handle symlinks/TOCTOU, and open the exact validated object. Do not apply extra percent-decoding after the router has supplied parsed components.

## 8. Example: JSON Fields Containing Nested Data

Suppose an API accepts a JSON event with a `payloadText` field. The contract may define it as plain text; in that case, the JSON parser has already handled JSON escapes and the application keeps `payloadText` as a string. Do not parse or unescape it further.

If an API version defines `payloadText` as a JSON document embedded as a string, that is an intentional nested format. The application needs to:

- Bound the length of `payloadText` before the second parse.
- Parse using a standard JSON parser solely because the field schema defines it as JSON text.
- Enforce depth, element count, and parse time limits.
- Validate the nested document's schema/version.
- Never use a generic decoder to auto-detect whether arbitrary strings "look like JSON".

The distinguishing rule is that each parse must correspond to a format layer explicitly declared by the contract, not an attempt to make strings "cleaner".

## 9. Common Mistakes

- Calling `decodeURIComponent` on query parameters already parsed/decoded by the framework.
- Decoding URL paths with a form decoder, causing `+` or separators to be misinterpreted.
- Decoding `%25` multiple times, causing `%2F`, `%2E`, or structural characters to appear after validation.
- Parsing JSON and then unescaping `\\uXXXX` or `\\n` on individual fields.
- Decoding HTML entities on input even though the data is plain text.
- Using one universal decode function for URLs, HTML, JSON, Unicode, Base64, and form bodies.
- Guessing charsets automatically or silently replacing invalid bytes with replacement characters.
- Decoding Base64 or decompressing without output size, CPU, and memory limits.
- Validating raw input prior to decoding while consuming a different decoded value afterward.
- Treating a WAF or gateway as the sole validation layer while downstream workers/services keep processing the data.
- Logging only one decoded form, hindering investigations, or logging raw payloads containing secrets and sensitive data.

## 10. Logging and Observability

During investigations, knowing both the original request and the post-parse value can be useful, yet logs must be designed not to introduce new risks. Never log entire raw bodies, cookies, tokens, or files merely to preserve encoding traces.

- Log request ID, parser/route, media type, charset, parse outcome, and error category.
- When encoding analysis is needed, record length, hash, or a redacted representation; retain minimal data samples only when permitted by policy.
- Avoid logging the same content across multiple layers under different decodings without clear labels; that can confuse investigators.
- Escape CR/LF and control characters according to log format to prevent log injection.
- Set proper access controls and retention periods; avoid shipping sensitive raw inputs to third-party dashboards unnecessarily.
- Monitor rates of malformed encodings, decode errors, rejected requests, and discrepancies between parsers/gateways.

If a request exhibits anomalous encoding, preserve evidence under a defined incident response procedure with restricted access. Do not build an automated loop that recursively decodes suspicious payloads "all the way down".

## 11. Testing Decode-Once Behavior

Tests must prove that the parser handles exactly one encoding layer, downstream layers do not re-decode, and all validation decisions operate on the final value.

| Test category | Cases to cover | Expected result |
|---|---|---|
| Percent-encoding | Normal values, encoded characters, encoded separators, and strings still containing `%HH` after one decode | Parser handles component accurately; no second decode pass |
| Malformed URL encoding | `%` without sufficient hex bytes, invalid byte sequences | Rejected per parser policy; no ambiguous auto-repair |
| Form semantics | `+`, `%2B`, duplicate keys, multiple fields | `+` interpreted under form parser; explicit duplicate policy |
| JSON escapes | `\\n`, `\\uXXXX`, quotes, and strings retaining literal backslashes | JSON parser resolves escapes once; no manual unescaping |
| Charset | Valid UTF-8, malformed byte sequences, unsupported charsets | Valid data accepted; invalid/unsupported encodings rejected |
| Unicode normalization | NFC/NFD and policy-equivalent characters | Consistent canonicalization; identifiers unchanged outside contract |
| Nested format | JSON string containing JSON when declared in schema | Only the declared nested layer is parsed, within limits |
| Proxy/router/service | Same request traversing all layers | Every layer sees the identical parsed value or rejects consistently |
| Output | Values with special characters entering HTML/URL/JSON/logs | Encoded/serialized properly at sink; no input decoding as substitute |
| Resource limits | Large bodies, many fields, nested JSON, Base64/compression expansion | Aborts within budget before resource exhaustion |

Include regression tests for discovered bugs. For URLs, verify the raw request, the parser-returned value, and the value actually used by the service. For signed webhooks, test signature verification over exact raw bytes per protocol prior to payload parsing. For proxy and framework layers, run integration tests over production-like paths rather than testing isolated decoder helpers alone.

## 12. Design Checklist

- [ ] Every encoding layer in the protocol and field schema has been enumerated.
- [ ] Each encoding layer has one owning parser/decoder and a clear boundary.
- [ ] Charsets and `Content-Encoding` are explicitly configured; invalid or unsupported byte sequences are handled consistently.
- [ ] URL paths, queries, and form bodies use the right parser/semantics; no arbitrary shared decoder.
- [ ] The JSON parser handles JSON escapes; strings are not unescaped again after parsing.
- [ ] Base64 fields or nested formats are decoded/parsed only when defined by schema, with size and depth limits.
- [ ] Canonicalization is kept distinct from decoding and applied strictly under domain rules.
- [ ] Validation executes on the exact representation the service will consume; never validate raw and consume a different decoded value.
- [ ] Proxy, router, framework, and worker agree on handling malformed encodings, duplicate fields, and encoded separators.
- [ ] Internal data flows as typed values/objects post-parse, avoiding re-decoding raw strings.
- [ ] Output encoding happens at the sink; inputs are not HTML/URL/JSON encoded or decoded as a substitute for validation.
- [ ] Limits exist for body size, field count, depth, post-decode/decompression size, and processing time.
- [ ] Logs capture enough metadata for investigation without exposing raw payloads or secrets.
- [ ] Regression/integration tests verify decode-once behavior across all boundaries.

Decoding once at the boundary ensures every layer in the application operates on the same data interpretation. Let the protocol-owning parser handle its encoding layer, reject malformed or ambiguous representations, canonicalize according to field semantics, and validate before use. Each nested format layer is parsed only when explicitly declared by the contract; outputs are encoded separately at the sink. This separation reduces double decoding, parser differentials, path traversal, and injection bugs caused by components interpreting data differently.
