# Content-Type and Corresponding Body Parsers

`Content-Type` indicates the data format of an HTTP message body. The server uses this information to choose how to read and interpret the body: JSON, URL-encoded form, multipart, XML, plain text, or binary bytes. If an endpoint uses the wrong parser, accepts overly broad media types, or guesses the format from content, different layers of the system can interpret the same request differently.

In controlling untrusted data entering an application, `Content-Type` is part of the API contract. An application must declare upfront which body types an endpoint accepts, select the corresponding parser, bound resources while reading, and validate structure after parsing. A client-sent header is not proof that the payload actually matches the declared format.

## 1. What Role Does Content-Type Play?

An HTTP request typically includes a header describing the representation carried in the body, for example:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Content-Type: application/json; charset=utf-8
Content-Length: 40

{"displayName":"An","notifications":true}
~~~

`Content-Type` contains a media type and optional parameters such as `charset` or `boundary`. A media type has the form `type/subtype`; parameters provide additional information on how to interpret the representation.

| Media type | Body Structure | Appropriate Parser |
|---|---|---|
| `application/json` | JSON object, array, string, number, boolean, or null | JSON parser |
| `application/x-www-form-urlencoded` | Key/value pairs following form encoding rules | URL-encoded form parser |
| `multipart/form-data` | Multiple boundary-delimited parts, each with its own headers and content | Multipart parser / upload middleware |
| `text/plain` | Plain text | Text decoder per accepted charset |
| `application/xml` or `text/xml` | XML document | Hardened XML parser |
| `application/octet-stream` | Bytes with no assumed text structure | Raw/binary stream handler |
| `application/vnd.example+json` | JSON using a custom API vendor media type | JSON parser only when the endpoint allows this media type |

The parser must match the format declared by the endpoint. Never use a single catch-all parser for every body, and never fall back to a different parser simply because the first parser returned an error.

## 2. Distinguishing Content-Type, Accept, and Content-Encoding

These three headers serve distinct purposes:

- **`Content-Type`:** describes the representation format currently carried in the request or response body.
- **`Accept`:** allows the client to advertise which response formats it can receive. This header does not determine the parser for the request body.
- **`Content-Encoding`:** describes how the representation is encoded or compressed at the transport/coding layer, such as `gzip` or `br`; it does not replace the media type.

For example, a request may carry `Content-Type: application/json` and `Content-Encoding: gzip`. The server must decompress per `Content-Encoding` and then parse the decompressed payload with a JSON parser. Limit both incoming compressed bytes and decompressed size; a small compressed body can expand massively.

Do not confuse `Transfer-Encoding: chunked` with `Content-Encoding`. `Transfer-Encoding` governs how the message body is framed over the HTTP connection; `Content-Encoding` describes encoding of the representation. `Content-Type` describes the data type after transport-layer encodings are unwrapped.

## 3. Selecting Parsers by Endpoint Contract

Each endpoint should clearly declare its supported body types. For example:

| Endpoint | Accepted Content-Type | Processing |
|---|---|---|
| `POST /api/profile` | `application/json` | JSON parser, schema validation |
| `POST /login` | `application/x-www-form-urlencoded` | Form parser, parameter count and field length limits |
| `POST /documents` | `multipart/form-data` | Multipart parser, file/field/part limits |
| `POST /webhooks/provider` | Per webhook contract, e.g., `application/json` | Preserve raw bytes for signature verification, then parse JSON |
| `POST /imports/xml` | `application/xml` | Byte limits, XML parser with DTD/external entities disabled |
| `PUT /objects/{id}` | `application/octet-stream` | Streaming binary handler and quotas |

Never accept `*/*` on endpoints expecting structured data. Likewise, do not configure every endpoint to automatically accept JSON, form data, and plain text purely for convenience. Each format carries its own parsing rules, duplicate-field semantics, and risks.

If vendor media types such as `application/vnd.example.profile+json` must be supported, explicitly list accepted types or enforce controlled `+json` suffix matching. Never accept arbitrary subtypes or all of `application/*` and assume everything is JSON.

## 4. Content-Type Is Untrusted Input

Clients can set the `Content-Type` header arbitrarily. Thus, the header is only a declaration from the sender, not proof that the body conforms to that format. A request might declare JSON while sending malformed data, declare plain text while sending binary bytes, or declare multipart without a boundary.

The server should perform these steps:

1. Check whether the endpoint expects a body.
2. Check that `Content-Type` is present when required by the contract.
3. Parse the media type and parameters using a standard library; never split strings with naive regex.
4. Match against the endpoint's media type allowlist.
5. Validate required parameters such as multipart `boundary` and contract-mandated `charset`.
6. Invoke the exact parser with limits on bytes, fields, parts, nesting depth, and execution time.
7. Reject parse errors; never fall back to another parser or guess the format.
8. Validate schema and business rules after parsing.

If a parser skips processing the body because `Content-Type` did not match, some frameworks leave `req.body` as `undefined`. Never interpret that state as a valid empty body when the endpoint requires data. Check media types upfront and return a clear error.

## 5. Handling JSON

JSON suits APIs exchanging structured objects and lists. Use a JSON parser on JSON-only endpoints, enforce body limits, and validate the schema after parsing.

Example with Express:

~~~js
import express from 'express';

const app = express();

app.post(
  '/api/profile',
  (req, res, next) => {
    if (!req.is('application/json')) {
      return res.status(415).json({ error: 'Unsupported media type' });
    }
    next();
  },
  express.json({
    type: 'application/json',
    limit: '256kb',
    strict: true
  }),
  (req, res) => {
    const profile = validateProfileSchema(req.body);
    return res.json({ ok: true, profile });
  }
);
~~~

This example scopes the parser to the route and accepts only `application/json`. `req.is()` checks the request's media type; real applications must also explicitly handle empty bodies and charset requirements per contract. `validateProfileSchema` represents type checking, allowed fields, lengths, array sizes, and business rules.

The `strict: true` option in the Express example restricts top-level JSON to objects or arrays. That reflects this endpoint's contract; if an API needs to accept any valid top-level JSON value, configure the parser and schema accordingly.

Never treat successful JSON parsing as validation. JSON can contain unexpected fields, deeply nested objects, huge arrays, or out-of-domain values. Avoid merging untrusted objects directly into configuration or privileged objects; handle special keys such as `__proto__`, `constructor`, and `prototype` according to your chosen library and schema.

If an endpoint supports vendor JSON, enumerate the specific media types and bind the parser only to those types. Never enable the parser for `*/*` or arbitrary text types.

## 6. Handling URL-Encoded Forms

`application/x-www-form-urlencoded` is commonly used by traditional HTML forms. Fields are encoded as key/value pairs; `+` typically represents a space under form encoding rules, whereas a literal plus sign is percent-encoded.

The parser must bound:

- Total body bytes.
- Parameter count.
- Field name and value lengths.
- Duplicate key handling.
- Object nesting depth if the parser supports nested field syntax.

Example:

~~~js
app.post(
  '/login',
  (req, res, next) => {
    if (!req.is('application/x-www-form-urlencoded')) {
      return res.status(415).end();
    }
    next();
  },
  express.urlencoded({
    extended: false,
    limit: '32kb',
    parameterLimit: 50
  }),
  (req, res) => {
    const credentials = validateLoginFields(req.body);
    // Process login per authentication policy.
    res.sendStatus(204);
  }
);
~~~

`parameterLimit` caps the number of parameters accepted by the parser; it does not replace body byte limits or per-field length bounds. If duplicate keys are allowed, explicitly define whether they are rejected or collected into an array. Never let proxies, parsers, and business logic pick different values.

## 7. Handling Multipart/Form-Data and File Uploads

`multipart/form-data` consists of multiple parts separated by a boundary. Each part may be a text field or a file, accompanied by its own headers. This is not JSON and must never be processed by a JSON parser.

The multipart parser must bound total body size, part count, field count, file count, per-field size, and per-file size. Limit field name length, part header size, and data transfer time.

Example with Multer:

~~~js
import multer from 'multer';
import crypto from 'node:crypto';

const upload = multer({
  storage: multer.diskStorage({
    destination: '/srv/app/quarantine',
    filename: (_req, _file, callback) => {
      callback(null, crypto.randomUUID());
    }
  }),
  limits: {
    fileSize: 10 * 1024 * 1024,
    files: 3,
    fields: 10,
    parts: 13,
    fieldNameSize: 100,
    fieldSize: 16 * 1024
  }
});

app.post('/documents', upload.single('document'), (req, res) => {
  // Continue verifying permissions, content, and file type.
  res.sendStatus(202);
});
~~~

This example assumes the route is protected by authentication and authorization middleware. The quarantine directory requires restricted permissions, quotas, and temporary file cleanup jobs. Stored filenames are server-generated; never use client-supplied filenames directly as filesystem paths.

Per-part MIME types and filenames are client-declared and therefore are not proof of actual file format. Verify file signatures/magic bytes, parse with appropriate libraries, cap decompressed/converted sizes, and serve files under an isolated policy. `Content-Type: multipart/form-data` describes only the container structure, not the safety of the embedded files.

### Boundaries Must Be Parsed Strictly

Multipart requires a `boundary` parameter to delimit parts. If the boundary is missing, malformed, or the body does not conform to the boundary, the parser must reject the request. Never split the body manually by searching for boundary strings in a buffer, because file contents can contain identical sequences and multipart syntax has strict framing rules.

## 8. Handling XML and Plain Text

For XML, use a securely configured XML parser. Never pass XML through a JSON or text parser and manipulate entities with regex. If an endpoint accepts XML, limit bytes prior to parsing, disable DTDs/external entities, and block resolvers from accessing local files or networks; then validate the root element, namespaces, and business schema.

Example route capturing raw XML bytes before passing to a hardened XML parser:

~~~js
app.post(
  '/imports/xml',
  express.raw({
    type: 'application/xml',
    limit: '256kb',
    inflate: false
  }),
  async (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.status(415).end();
    }

    const result = await parseXmlWithSecureSettings(req.body);
    validateImportSchema(result);
    res.sendStatus(202);
  }
);
~~~

`parseXmlWithSecureSettings` represents an XML library configured with DTDs/external entities disabled and resource limits enabled. The example sets `inflate: false` to reject compressed bodies at this parser; if the endpoint requires compression, enable it intentionally and cap the decompressed size as well.

For `text/plain`, use a text parser with an allowed charset and body size limit. For `application/octet-stream`, use a raw parser or stream handler. Never guess JSON from plain text merely because content starts with `{` or `[`.

## 9. Raw Body and Webhook Signature Verification

Many webhooks sign the exact original body bytes. If a JSON parser runs first, it decodes and parses the payload, losing the original byte representation; re-serializing the object does not guarantee reproducing the exact signed bytes.

For webhook endpoints, preserve the raw body to verify the signature first, then parse JSON:

~~~js
app.post(
  '/webhooks/provider',
  express.raw({
    type: 'application/json',
    limit: '1mb',
    inflate: false
  }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.status(415).end();
    }

    if (!verifyWebhookSignature(req.body, req.get('x-signature'))) {
      return res.sendStatus(401);
    }

    let event;
    try {
      const jsonText = new TextDecoder('utf-8', { fatal: true }).decode(req.body);
      event = JSON.parse(jsonText);
    } catch {
      return res.status(400).end();
    }

    validateWebhookSchema(event);
    return res.sendStatus(202);
  }
);
~~~

Register the raw-body route before any global JSON middleware so earlier middleware does not consume the stream. This example rejects compressed bodies to preserve the exact byte representation signed by the provider; if the provider specifies compression rules, follow the signature specification and verify the exact required bytes. In practice, verify signatures using constant-time comparison and the provider's specified algorithm, enforce timestamp/replay protection, and bound payload size. `TextDecoder` in `fatal` mode rejects malformed UTF-8 rather than silently replacing invalid bytes. Never log raw bodies or signatures containing sensitive data.

## 10. Middleware Ordering and Route-Specific Parsers

An HTTP request body is typically a read-once stream. If an earlier middleware drains the stream, downstream middleware loses access to raw bytes or cannot parse it under another format.

Guidelines:

- Register parsers per route or route group sharing the same contract.
- Place raw-body webhook routes before global JSON parsers.
- Do not mount a global JSON parser on upload or binary endpoints unnecessarily.
- Avoid running competing parsers on the same stream.
- When signature verification middleware is used, guarantee it receives the exact raw bytes specified by the protocol.
- Validate parser output before accessing `req.body`; never treat `undefined` as an empty object.

A global setup such as `express.json()` may work for a pure JSON API, but once an application handles multipart, XML, raw webhooks, or binary uploads, use route-specific parsers to avoid out-of-order body consumption.

## 11. Charset, Encoding, and Content-Encoding

A media type may include a `charset` parameter. Modern JSON APIs typically mandate UTF-8 by contract. Servers must declare accepted charsets, reject unsupported charsets or malformed byte sequences, and prevent proxies and applications from decoding payloads differently.

Do not measure decoded character length as a substitute for a byte limit. Enforce byte limits while receiving the body, then decode according to the allowed charset. If field limits by code point or grapheme are needed, enforce them post-parse as a separate rule.

`Content-Encoding` operates at a layer separate from `charset`. If `gzip`/`deflate`/`br` are allowed, cap decompressed size, CPU, and processing time. If an endpoint does not require compressed request bodies, reject any `Content-Encoding` other than `identity` to reduce attack surface.

Never automatically retry multiple charsets or multiple parsers until one succeeds. Fallback parsing easily creates parser differentials, causing WAFs, proxies, and applications to interpret the same request differently.

## 12. Parser Mismatches and Security Risks

Parser mismatch occurs when the gateway, WAF, framework, and business logic disagree on how a body is interpreted. For instance, a gateway inspects only JSON while the application accepts forms; or middleware skips an unexpected `Content-Type` and downstream logic defaults to an empty object.

Common risks:

- **Validation bypass:** an inspection layer validates one format, while a downstream parser interprets the body as another.
- **Duplicate field ambiguity:** form or multipart parsers select the first or last value differently from business logic.
- **Mass assignment:** a JSON object containing out-of-contract fields gets bound directly into a model.
- **Prototype pollution:** special keys in JSON/forms get merged into objects with prototypes.
- **Resource exhaustion:** oversized bodies, excessive parameters/parts, deep nesting, or decompression bombs.
- **Signature mismatch:** raw bytes get parsed or altered before signature verification.
- **File type confusion:** uploaded `Content-Type` does not match actual file contents.

To prevent mismatches, define a single contract covering media type, charset, duplicate fields, parser selection, and schema. Gateways and applications must align on limits and rejection behavior. Never let parsers guess or fall back to alternative formats.

## 13. Parser Limits and Error Handling

Every parser must enforce appropriate bounds:

| Parser | Limits to Consider |
|---|---|
| JSON | Body bytes, nesting depth, field count, array length, string length, parse timeout |
| URL-encoded | Body bytes, parameter count, field name/value length, nesting depth |
| Multipart | Total bytes, file size, file count, field count/size, part count, header size |
| XML | Body bytes, DTD/entity policy, depth, node/event count, text size, CPU/time |
| Text | Body bytes, charset, string length, and allowed control characters per contract |
| Binary | Stream bytes, quotas, duration, concurrent connections, and post-upload processing |

Status codes should be consistent:

- `415 Unsupported Media Type`: media type or content encoding is not supported by the endpoint.
- `400 Bad Request`: malformed media type header, unparseable body, or invalid boundary/charset.
- `413 Content Too Large`: body exceeds byte or upload limits.
- `422 Unprocessable Content`: body parsed cleanly but violates schema or business rules.

Never return the full body or stack traces in errors. Log the error type, endpoint, request ID, size, and selected parser; avoid logging tokens, passwords, personal data, or uploaded files.

## 14. Common Implementation Mistakes

| Anti-pattern | Risk | Proper Handling |
|---|---|---|
| Using one parser for all endpoints | Bodies may be interpreted in the wrong format | Select parsers per route contract |
| Accepting `*/*` or all `application/*` | Expands accepted input types beyond design | Allowlist specific media types |
| Trusting `Content-Type` to validate files | Client-declared header can be spoofed | Check signatures/content and parse safely |
| Falling back to another parser on failure | Layers may interpret the request differently | Reject mismatched media types or malformed bodies |
| Running JSON parser before webhook verification | Destroys raw bytes required for verification | Use a raw parser and verify before parsing |
| Not checking `req.body` after parser | Type mismatches can yield `undefined` or default fallbacks | Guard `Content-Type` and inspect parse results |
| Limiting only `Content-Length` | Chunked streams or compressed bodies can bypass it | Count actual bytes and cap decompressed size |
| Checking only upload MIME type | Files can spoof content types | Check magic bytes, decode/parse, and bound processing |
| Ignoring duplicate form fields | Proxy, parser, and business logic may pick different values | Reject or define uniform semantics |

## 15. Endpoint Design Checklist

- [ ] Every endpoint explicitly declares accepted media types.
- [ ] `Content-Type`, `Accept`, `Content-Encoding`, and `Transfer-Encoding` are clearly distinguished.
- [ ] Missing, malformed, or non-allowlisted `Content-Type` is rejected when a body is required.
- [ ] Media types and parameters are parsed with standard libraries; no custom regex parsing.
- [ ] Appropriate JSON, URL-encoded, multipart, XML, text, or raw parser is selected.
- [ ] No fallback to another parser on parse failure or media type mismatch.
- [ ] Parsers are scoped per route; raw bodies are preserved for webhook signature verification.
- [ ] Body bytes, fields, parameters, parts, files, depth, duration, and decompressed size are bounded.
- [ ] Charset and boundary are validated per contract.
- [ ] Schema, allowed fields, duplicate keys, and business authorization are validated post-parse.
- [ ] For uploads, client-sent MIME types and filenames are treated as untrusted; actual file contents are inspected.
- [ ] Parsing behavior and limits are synchronized across gateway, WAF, proxy, and application.
- [ ] `400`/`413`/`415`/`422` are returned appropriately without reflecting sensitive payloads.
- [ ] Logs capture parser/error type/size with redaction; raw bodies are not logged unnecessarily.
- [ ] Tests cover missing, wrong, duplicate `Content-Type`, vendor types, charsets, body mismatches, duplicate fields, malformed JSON, invalid boundaries, and compressed bodies.

A secure endpoint knows exactly which representations it accepts and applies the matching parser. `Content-Type` is client-declared data and must be validated; parsers must be bounded and never fall back; and parsed data still requires schema validation and authorization. When gateways, frameworks, and applications share a clear body contract, the system minimizes parser mismatches, injection vectors, and resource exhaustion bugs.
