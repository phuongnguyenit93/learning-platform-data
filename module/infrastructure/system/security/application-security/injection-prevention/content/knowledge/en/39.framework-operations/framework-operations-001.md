# Framework default parser: understanding and controlling default data parsers to prevent injection

> **Chapter:** Framework operations  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** *Framework default parser* — the parsers, decoders, type converters, and data mappers provided or automatically activated by a web framework/runtime. The focus is on identifying when untrusted data moves from **HTTP bytes** to an **object/parameter/domain value**, and how to prevent that data from being interpreted as SQL/NoSQL, OS commands, LDAP, XPath, templates, HTML/JavaScript, or executable syntax in a subsequent step.  
> **Scope:** Examples illustrate familiar principles and APIs; **default values depend on the framework, version, middleware, configuration, hosting platform, and adapter**. You must verify the actual version using documentation, configuration, dependency lockfiles, and integration tests before claiming a default is safe.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **framework default parser** is, where it sits in the HTTP request/response pipeline, and how it differs from **validation**, **authorization**, **serialization**, and **output encoding**.
2. List the risk surfaces: Content-Type, charset, JSON body, URL/form encoding, query parameters, multipart upload, route/path, cookies/headers, XML/YAML, HTML templates, and data binding.
3. Identify discrepancies between parsers in a reverse proxy/WAF/API gateway and the application, including **duplicate keys**, multiple representations, percent decoding, charset, and normalization.
4. Identify risks when a parser creates unexpected objects/arrays: type confusion, mass assignment, prototype pollution (in applicable environments), unsafe deserialization, and NoSQL operator injection.
5. Design the boundary **parse → typed schema validation → per-field canonicalization → authorization → safe sink API**.
6. Contrast the approaches of Express/Fastify/NestJS, Flask/Django/FastAPI/Starlette, Spring MVC/Boot, ASP.NET Core, and Rails without assuming identical default values.
7. Build a parser policy: supported media types, bounded body/depth/field/file limits, malformed encoding rejection, unknown/duplicate field handling, error mapping, log redaction, and telemetry.
8. Write unit/integration/security tests to prove parsed data **does not become executable syntax or unintended access**, even when default parsers change across upgrades.
9. Establish an operational checklist, version upgrade plan, monitoring, and case studies of cross-layer parsing discrepancies.

## 1. What is a framework default parser?

A **parser** takes data in one representation — bytes, a token stream, or a string with syntax — and transforms it into a structure the program understands. In a web framework, a “default parser” may be:

- The HTTP server/adapter component handling the HTTP request line, headers, path, and query string.
- Body decoders dispatched by `Content-Type`: JSON, `application/x-www-form-urlencoded`, `multipart/form-data`, text, or XML when configured.
- APIs reading cookies, route parameters, or form fields.
- Object mappers/deserializers mapping JSON/form values into classes or typed DTOs.
- Framework model binders and converters producing primitives, enums, lists, and dates.
- Template parsers/renderers for views when HTML output is generated.

**Not every framework automatically parses every body format.** Some frameworks require middleware or an explicit call; some parse based on route/annotation/type; even the same framework using a different adapter can have different semantics.

### 1.1. “Default” does not mean “safe for every purpose”

A framework can perform **valid JSON parsing** accurately and still produce an object containing fields the client should not decide:

```json
{
  "displayName": "Nguyễn Thị Ánh",
  "isAdmin": true
}
```

The JSON parser is not wrong to create the `isAdmin` field. The mistake is the **business layer** taking all fields and updating the account directly without restricting permissions. This is **mass assignment/over-posting**, not “the JSON parser being exploited”.

Similarly, a parser can return the string `"O'Connor"` completely accurately, yet the application still suffers SQL injection if it subsequently concatenates it into SQL source.

### 1.2. Four key questions

1. Which parser **actually ran**, with what configuration and version?
2. How does it interpret **bytes/encoding/duplicate keys/types**?
3. Are values after the parser **validated and authorized per field/operation**?
4. Are values passed into a **sink** via a safe API, or re-interpreted as syntax?

### 1.3. Distinguishing the layers

| Layer | Primary function | Does not guarantee on its own |
|---|---|---|
| HTTP server/parser | Splits request line, headers, body framing | Does not prove business input is valid |
| URL/query decoder | Converts percent/form encoding into keys/values | Does not prevent parameter pollution by itself |
| JSON/XML parser | Builds data structures per grammar | Does not determine which fields may be modified |
| Model binding | Maps into DTO/class/primitive | Does not always replace object-level authorization |
| Schema validation | Checks types, shape, limits, enums | Does not encode for HTML/SQL/shell by itself |
| Canonicalization | Normalizes representation per contract | Not a multi-context sanitizer |
| Authorization | Determines which actor can act on which object | Does not neutralize injection in a query builder |
| Safe sink APIs | SQL binding, DOM text, fixed argv, template values | Does not compensate for missing permissions or parser mismatch |
| Logging/monitoring | Records provenance, errors, anomalies | Not a prevention control |

**A parser is a representation conversion layer; a secure system must control how the parsed structure is used afterward.**

## 2. Which parsers does a request pass through?

```mermaid
flowchart TD
    A["Client HTTP bytes"] --> B["CDN / reverse proxy / WAF"]
    B --> C["HTTP server / framework adapter"]
    C --> D["Routing + URL/query decode"]
    C --> E["Content-Type / body reader"]
    E --> F["JSON / form / multipart / XML parser"]
    D --> G["Model binding / DTO"]
    F --> G
    G --> H["Schema validation + field policy"]
    H --> I["Authn + object/action authorization"]
    I --> J{"Business operation"}
    J --> K["DB value binding"]
    J --> L["Fixed executable + argv"]
    J --> M["Template values / safe DOM"]
    K --> N["Response serializer"]
    L --> N
    M --> N
```

### 2.1. Same raw request, multiple representations

Suppose a client sends the query:

```text
?q=a%26b
```

A proper parser may return `q = "a&b"`. If the system **decodes it a second time** or concatenates it into another URL without serializing, the `&` can become a parameter separator in a later step.

The difference is not that “`&` is bad”, but that **the next layer forgot it is data**.

### 2.2. The “parse once, consume twice” bug

One security layer inspects `req.query`, while another service reads the raw URL and parses it with a different library. Layers can differ on:

- Duplicate query keys: taking the first/last element, an array, or rejecting.
- The `+` sign: space in form-style encoding, literal plus in other contexts.
- Percent-decoding invalid sequences.
- Encoded slashes and route normalization.
- Whether `;` is treated as a query separator.
- Charset/Unicode normalization.
- Array/object notation such as `a[]=x` or `a[b]=x`.
- Mixed-case headers and duplicate framing headers.

This is a **parser differential**. If the authorization layer and the execution layer interpret the request differently, an attacker can subvert business intent. Tests must use the **real network path from ingress to backend**, not only controller unit tests.

### 2.3. Not every parse error is an injection

Malformed JSON resulting in HTTP 400 may be the right behavior. Rejected duplicate keys are a valid policy. A request that never reaches the controller because it exceeds the body limit does not prove downstream SQL/HTML handling is safe.

Events should be classified into **expected rejection**, **value preserved**, **structure/authorization drift**, **unexpected side effect**, **parser crash/resource exhaustion**, and **inconclusive**.

## 3. Threat model: what structures does the parser create, and who decides?

The critical **trust boundary**: client-sent bytes → framework-produced keys/values → business decisions.

### 3.1. Valid data is still untrusted

For example, a successfully parsed JSON string:

```json
{"title": "Cà phê & Trà"}
```

The backend must preserve Vietnamese diacritics and `&`. However, this string is **not automatically SQL-safe** if concatenated into query source, or HTML-safe if assigned to `innerHTML`.

### 3.2. Type confusion

Suppose the schema requires `userId` to be an opaque string:

```json
{"userId": "user_123"}
```

If the client sends:

```json
{"userId": {"unexpected": "object"}}
```

The JSON parser returns a grammatically valid object. The **schema layer** must reject it. Do not pass this object as a NoSQL filter or coerce it to a string using an ambiguous formatter.

### 3.3. Mass assignment and over-posting

```text
Body input → generic object binder → ORM entity update
```

If a class/entity has sensitive fields such as `role`, `isAdmin`, `ownerId`, `tenantId`, or `price`, a parser/binder may populate client-supplied fields onto the object. Business logic must restrict **editable DTO fields** and use **server-trusted context** for ownership and permissions.

### 3.4. Unsafe deserialization differs from ordinary JSON parsing

Standard JSON parsing creates strings/numbers/arrays/objects and typically **does not automatically instantiate arbitrary executable classes**. However, custom polymorphic deserializers, type metadata, unsafe YAML loaders, or native object serialization frameworks can trigger dynamic class resolution/constructors depending on configuration.

Check:
- Does the object mapper use polymorphic type hints from input?
- Class allowlists and expected DTO types?
- Does the loader instantiate object types or custom tags?
- Does the data path run constructors/hooks outside validation?
- Depth/size/recursion limits?

Do not lump all JSON parsing into “deserialization RCE” when the framework does not have that feature.

### 3.5. Prototype pollution and nested object parsers

In JavaScript ecosystems, some libraries that parse queries/forms into nested objects can handle special key names in ways that affect prototype/property lookup, especially in older libraries or unsafe configurations.

What needs verification is not “every Express parser is vulnerable to prototype pollution”. You must check the **exact parser package/version/options**, object construction, and merge code. Use:

- Key allowlists/schemas; reject unknown/nested structures.
- Avoid recursive merges of untrusted objects into application config/security policies.
- Dependency updates and regression tests for dangerous property names in a sandbox.
- Own-property checks and immutable server-owned policies where appropriate.

### 3.6. Parser resource exhaustion

An input may not exploit injection yet still cause the parser to consume excessive memory/CPU:

- Excessive JSON depth or key count.
- Too many form fields/parameters.
- Multipart with large files, many parts, or nested filenames.
- XML entity expansion/DTD resource loading if not disabled.
- Uncontrolled YAML aliases/anchors/tags or object construction.
- Abnormal charset conversion and output blowup.

**Bounded parsing** is a prerequisite for availability; do not wait for the schema validator before limiting total raw-body size.

## 4. There is no unified “default parser” across all versions

Applications using the same language with different configurations can behave completely differently:

- Express on Node.js combines `express.json()`, `express.urlencoded()`, and query parser settings differently.
- NestJS runs on either the Express or Fastify adapter.
- FastAPI/Starlette performs request parsing and typed validation per route/dependencies.
- Flask and Django implement request form/query/JSON parsing differently.
- Spring MVC/Boot selects `HttpMessageConverter` by media type and binder annotations.
- ASP.NET Core uses input formatters, route/query/form model binding, and a validation pipeline.
- Rails uses Rack request parsing, strong parameters, and Active Record conventions.

**Never conclude “framework X is safe by default” without stating the exact version, middleware order, and route behavior.** A security feature that was once opt-in can become default, or vice versa, across major versions.

### 4.1. How to check defaults in a real project

1. Record the framework, adapter/server, middleware/plugin list, and versions.
2. Identify which parser is activated on which route and for which Content-Type.
3. Create integration tests measuring the **actual parsed object, status, and error** on the running app.
4. Inspect settings for body size, nesting/parameter limits, charset, duplicate keys, and unknown fields.
5. Test the gateway/WAF/cache in front of the app with the same requests.
6. When upgrading versions, run a golden regression corpus before deploying.

### 4.2. Framework documentation is the starting point, not the end

API documentation states intent; production behavior can be affected by:

- Reverse proxy normalization.
- Framework adapters/plugins.
- Custom middleware calling `JSON.parse` or a form parser a second time.
- Auto-binding to domain entities.
- Different downstream serializers/sanitizers.
- Feature flags or environment defaults.
- Driver/ORM options and DB collation.

**Runtime behavior must be observed and verified with tests.**


## 5. Content-Type dispatch: which parser is chosen for the body?

### 5.1. One body, multiple interpretations

An HTTP request body is bytes; the `Content-Type` header typically tells the framework which parser applies. For example:

| Content-Type | Typical parser | Things to check |
|---|---|---|
| `application/json` | JSON parser/message converter | JSON types, depth, size, duplicate keys, object mapping |
| `application/x-www-form-urlencoded` | Form/query decoder | `+`, percent encoding, duplicate fields, nested notation |
| `multipart/form-data` | Multipart parser | Boundary, parts/files count, filename, temp storage |
| `text/plain` | Text decoder | Charset, Unicode validity, byte limits |
| `application/xml` / `text/xml` | XML parser when supported/configured | DTD/XXE, entity expansion, namespaces, size |
| `application/yaml` or API-specific YAML | App-configured YAML loader | Safe loader, type tags/aliases, parser limits |
| `application/octet-stream` | Binary stream | Quota, MIME/content mismatch, magic bytes, storage policy |
| Unknown/unsupported type | Do not parse or reject per route | No silent reinterpretation into “any object” |

“Typical” does not mean a framework supports all of the above by default. **Many frameworks do not automatically parse XML/YAML without a plugin/explicit serializer.**

### 5.2. Parser selection must follow the endpoint contract

A `POST /profiles` API that only accepts JSON should require the corresponding valid Content-Type and may return `415 Unsupported Media Type` for unsupported body types. If JSON is malformed, it typically returns 400; if the schema has wrong types, many systems return 400/422 depending on framework and contract.

**Do not accept a fallback parser that “tries JSON and if it fails tries YAML/XML”** on the same route if business logic does not require it. Fallbacks increase grammar ambiguity and attack surface.

### 5.3. Charset mismatch

A request containing UTF-8 bytes that declares a different charset may be decoded incorrectly, or the parser may ignore/not support the charset. Policy must consistently specify:

- Supported media types and charsets.
- Strict decoding when Unicode scalar text/identity is required.
- Do not convert invalid bytes into replacement characters in secrets/IDs.
- Do not assume pure-ASCII HTTP bytes mean JSON strings contain no Unicode (due to `\u` escapes).
- Do not normalize raw signed webhook bodies before verification.

### 5.4. Content-Type does not prove the payload is safe

`Content-Type: application/json` describes the **representation**, not whether the user is authorized to send `role`, `tenantId`, or a query object. Parsed data must always pass through schema validation and authorization.

### 5.5. Content sniffing and response headers

Response serialization is a separate boundary:

- JSON APIs must use an appropriate serializer and Content-Type.
- HTML pages must encode text/attribute/URL/JS contexts.
- `X-Content-Type-Options: nosniff` can reduce browser MIME-sniffing risks in certain contexts.
- Download/upload MIME types must follow policy, not merely file extensions or client headers.

**A correct body parser does not automatically produce safe output.**

## 6. URL, query, and form parsers: duplicate keys, arrays, nesting

### 6.1. One value versus multiple values

For example:

```text
GET /users?role=user&role=admin
```

Frameworks/parsers may represent `role` as:

- First value.
- Last value.
- Array/multi-value collection.
- Validation error if the route forbids duplicates.

There is no single “correct” handling for every route, but **security and business layers must agree**.

For keys related to authorization, callback URLs, signatures, or transaction amounts, **explicitly specify a duplicate-key policy**, typically rejecting keys that require uniqueness. Avoid using the first value for authorization checks while using the last value for execution.

### 6.2. Nested form/query notation is parser-dependent

```text
user[name]=Alice&user[role]=admin
```

Some parsers treat this as a nested object, some treat it as a literal key name, and some depend on an option. If the controller expects a flat string while middleware creates a nested object, type confusion and mass assignment can occur.

**Do not equate URL encoding with nested-object parsing.** That is a mechanism of a specific library/framework.

### 6.3. The `+` sign and percent encoding

In `application/x-www-form-urlencoded`, plus typically represents a space. In a URL path or JSON string, `+` may be a literal character. Tests must identify which parser is running:

```javascript
const query = new URLSearchParams();
query.set("q", "C++ & Java");

if (query.get("q") !== "C++ & Java") {
  throw new Error("QUERY_ROUND_TRIP_FAILED");
}
```

URLSearchParams preserves the semantic value under form-style encoding; it **does not replace validating the full destination URL, host/scheme, or HTML attribute safety**.

### 6.4. Frameworks may expose multi-value APIs

A route query parser may return:

```text
?tag=blue&tag=green
```

as a list; however, code like `request.args.get("tag")` in a framework might select a single value. If business logic allows multiple tags, use an API that retrieves **all values** and validate the item count. If only one is allowed, check the count and reject duplicates; do not arbitrarily take the first or last value.

### 6.5. Query parameters are never authorization truth

Never take `?tenantId=...` as a trusted tenant context. Even though key names may be handled in multiple ways by parsers, the root risk is **trusting the client on permissions**. Tenant/user identity must come from authenticated server context; route params/resource IDs must still undergo object-level authorization.

## 7. JSON parser: valid syntax does not mean valid schema

### 7.1. JSON value types

JSON has `object`, `array`, `string`, `number`, `boolean`, and `null`. A typed API may allow only:

```json
{
  "displayName": "Nguyễn Thị Ánh",
  "newsletterEnabled": false
}
```

The following JSON bodies are syntactically valid but violate the schema if `displayName` must be a string:

```json
{"displayName": {"unexpected": "object"}}
```

```json
{"displayName": ["Alice", "Bob"]}
```

**The parser only proves syntax.** Validation must check types, required/optional fields, unknown keys, lengths, and constraints.

### 7.2. Duplicate object keys

For example:

```json
{"isAdmin": false, "isAdmin": true}
```

Many JSON implementations accept duplicate names and pick one value, but whether first/last/error is chosen varies by parser and configuration. If a security gateway uses a different parser from the backend, security decisions may diverge.

A robust choice: **define an explicit duplicate-key policy**, especially for signed payloads and security-sensitive keys. Use JSON parser/streaming hooks or middleware that detects duplicates if the contract requires rejection; do not assume `JSON.parse` in JavaScript detects duplicate keys automatically.

### 7.3. Large numbers and precision

```json
{"quantity": 9007199254740993}
```

In JavaScript, ordinary numbers follow IEEE-754 double and **cannot accurately represent every large integer**. Parsers may also handle large/exponential numbers differently depending on runtime or target type.

For money, IDs, or exact counters:

- Choose the appropriate schema (`string`, decimal type, bounded integer) per contract.
- Validate ranges before business actions.
- Do not silently convert floats to integers for permissions/resource IDs.
- Test cross-language serialization/deserialization.
- Do not rely on the default JSON parser to guarantee exact arithmetic.

### 7.4. Nested depth, object count, and memory

A JSON body that is small in bytes yet has many nested arrays can incur heavy parsing/validation cost. Limit:

- HTTP body bytes.
- Object/array depth and element counts when the parser/schema supports them.
- Field lengths and aggregate resource limits.
- CPU/timeouts, concurrency, and backpressure.
- Error responses not echoing the entire body.

Limits at the load balancer do **not** replace limits at the app/parser if routes can be bypassed or ingress configs differ.

### 7.5. Strict UTF-8 and Unicode escapes

The body is bytes, yet a JSON string can contain Unicode via `\u` escapes. A parser may return a string containing a lone surrogate escape in some runtimes even when raw HTTP bytes are pure ASCII.

Field policy may require **Unicode scalar text** and reject invalid representations after parsing. Use corresponding strict decoding/encoding behavior; do not use `errors="ignore"` on credentials, exact IDs, or signed content.

### 7.6. Parse once; do not arbitrarily awaken a second grammar

```js
// RISK: body.search is text but parsed into a query object.
const filter = JSON.parse(req.body.search);

// SAFER: the application defines the query structure.
const filter = { title: validatedSearchString };
```

For NoSQL databases, check that user strings do not become operators/field paths or raw filter documents. For SQL, bind values rather than concatenating into query strings. For templates, do not use raw text as source.

## 8. Form body parsing and model binding

### 8.1. Form parsers do not understand business permissions

A request:

```text
displayName=Alice&role=owner
```

can parse into two fields. If the UI form only displays `displayName`, an attacker can still send `role` using an HTTP client; never trust that “a field is not in the form” means the server will not see it.

The backend must define **editable fields** and verify action/resource authorization.

### 8.2. Multi-valued fields

Form inputs can have repeated fields like `hobby=music&hobby=books`. Determine:

- Is this field single-valued or multi-valued?
- Is every element validated?
- Is there a limit on the number of values?
- Are there aliases/nested key names?
- Which API selects first/last/list in the framework?
- Do CSRF/security middleware and the handler use the same parser behavior?

### 8.3. Checkbox/boolean coercion

Some form binders convert `"true"`, `"on"`, `"1"` into booleans by convention. Test the **exact tokens the framework accepts**, rather than assuming every non-empty string becomes true.

If `isAdmin` or `approved` is a privileged field, it **must not be set from public input** even if the converter parses a boolean successfully.

### 8.4. Arrays, nested fields, and recursion

Some form parsing libraries support nested notation and configurable depth/parameter limits. Enabling high depth allows inputs to create complex objects and resource exhaustion. For ordinary CRUD endpoints, prefer a flat/explicitly typed schema; enable nested parsing only when required by business logic and with limits.

### 8.5. Model binders may ignore or accept unknown fields

Frameworks differ in default handling of unrecognized fields:

- May silently ignore them.
- May attach them to a generic dictionary.
- May reject them under a strict schema.
- May map them onto an entity/class property.

Security policy must specify **unknown-field rejection** for public write endpoints, especially where mass assignment has impact. If backward compatibility requires ignoring them, still ensure **no sensitive field is bound**.

## 9. Multipart parser and upload boundary

### 9.1. Multipart is a multi-part structure

A `multipart/form-data` body contains a `boundary` in the header, multiple parts with their own headers, filenames, and content streams. The parser converts these into form fields/files.

The risk is not merely “a file with a strange extension”:

- Too many parts or header fields causing resource pressure.
- Parts/files exceeding size/quota.
- Filenames containing separators, Unicode, control chars, or normalized path variants.
- Client-declared MIME type not reflecting actual content.
- Temp file storage and cleanup.
- Upload streaming, disk fill, malware/file-format parsers.
- Duplicate multipart field names and duplicate semantics.
- Nested payloads (SVG/XML/Office archives) processed by different downstream parsers.

### 9.2. Filename is untrusted metadata

For example:

```text
filename="invoice 2026 & report.pdf"
```

This is display data and **should not** be a physical file path chosen by the client. Store objects under a **server-generated opaque ID**, enforce permissions, and when downloading use safe Content-Disposition serialization and HTML-safe output.

Do not merely strip `../` and pass the filename into path join: there are still symlinks/hardlinks, race conditions, percent-decoding, platform path differences, and object authorization.

### 9.3. Media type and file content

A multipart part's `Content-Type: image/png` can be forged by the client. If business logic requires an image:

- Validate file size and declared/content format.
- Use a safe decoding library with resource limits.
- Handle SVG/HTML/XML under their own threat model; do not inline arbitrarily.
- Isolate file processing workloads with low privileges.
- Check output links/download headers per context.

### 9.4. Limits must run early

A body parser that reads the entire upload into memory before validation can cause DoS. Streaming/quotas are needed at ingress/parser before saving. “The framework has a default file size limit” is only meaningful when you verify the exact value and behavior on the deployed version.

### 9.5. Testing the multipart parser

| Fixture | Expected outcome |
|---|---|
| Valid file within quota | Stored under server object ID |
| Missing/malformed boundary | Controlled parse error, no partial side effects |
| More parts than limit | Early rejection/cleanup |
| Repeated filename fields | Clear duplicate policy |
| Filename with `'`/`&`/Unicode | Metadata round-trip, does not become path/HTML source |
| Filename with path separators | Does not affect storage path |
| Fake MIME | Content inspection/decoder policy |
| Very large declared/streamed file | Abort/cleanup, no disk fill |
| Interrupted upload | Temp resources released |
| Embedded SVG/XML | Format-specific secure parser policy |


## 10. Policy framework: defaults that must be explicitly checked and configured

A good policy does not just say “use the default framework parser”. It should specify:

| Attribute | Sample question/policy |
|---|---|
| Endpoint + owner | Which routes may receive a body? Who is responsible? |
| Accepted media types | JSON-only, form-only, multipart upload, legacy XML? |
| Charset | UTF-8 per contract, behavior on invalid bytes? |
| Max body bytes | Limits at gateway and app; when is it blocked? |
| Max fields/parts/files | Multipart/form count and size limits |
| Max nesting/depth | JSON/XML/nested form/GraphQL complexity? |
| Duplicate keys | Reject, preserve list, or select per documented policy? |
| Unknown fields | Reject, ignore, or separate extension object? |
| Type coercion | Is string-to-number/boolean/date allowed? |
| DTO allowlist | Which fields may the client modify? |
| Normalization | NFC/NFKC, URL decode, path canonicalization at which layer? |
| Error mapping | 400/413/415/422 per contract; no stack traces? |
| Downstream sinks | SQL/NoSQL, process, template/DOM, LDAP/XPath, file? |
| Authorization | From which trusted context are actor/tenant/resource taken? |
| Audit/telemetry | Parse errors, rejected fields, rates, privacy controls? |
| Versioning | Framework/adapter/parser version, tests, migration? |

### 10.1. Block early without banning valid data

A display name containing `Nguyễn`, `O'Connor`, and `&` can still be valid. Globally blocking special characters often causes **data loss** without fixing query/source concatenation. If a field is an opaque ID requiring a strict grammar, document the rationale and return an appropriate response.

### 10.2. Validation only runs after knowing the type

Do not use `String(input)` on an unvalidated object/array to coerce it into “a single value”; some runtimes produce `[object Object]` or invoke custom conversion behavior.

Correct sequence:

```text
parse request media type
  → validate object shape
  → validate field primitive types
  → apply field-specific canonicalization
  → validate length/range/enum
  → authorize operation and resource
  → use safe sink API
```

Some fields must be normalized **before** grammar checking if the field's contract uses a canonical representation; the exact steps must be defined so that **the validated value is the value actually used**.

### 10.3. Fail closed when the parser or schema reports an error

- Unsupported type → reject with standard error code.
- Malformed encoding/JSON → reject; do not automatically try another parser.
- Unknown privileged field → reject/ignore per documented policy; never assign to entity.
- Duplicate sensitive key → reject per contract.
- Oversize body → stop reading/cleanup.
- Authorization fail → no DB/queue/file/process writes.
- Parse failure → do not echo raw body or secrets in logs.

**Failing closed here does not mean returning 500 or crashing.** You can return a structured 4xx without exposing internal parser details.

## 11. Express.js, Fastify, and NestJS: parsers are configuration/adapters

### 11.1. Express: routes must enable the right middleware

In Express, `express.json()` and `express.urlencoded()` are middleware providing body parsing for their respective media types. What structure `req.body` has on a route depends on **mounted middleware, ordering, and options**.

Small JSON API example:

```js
import express from "express";

const app = express();

app.use(express.json({
  limit: "32kb",
  strict: true,
  type: "application/json",
}));

app.post("/profile", (req, res) => {
  const body = req.body;

  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    return res.status(400).json({ error: "INVALID_BODY" });
  }

  // Strict field allowlist — do not take the whole object to update the entity.
  const allowed = new Set(["displayName"]);
  if (Object.keys(body).some(key => !allowed.has(key))) {
    return res.status(400).json({ error: "UNKNOWN_FIELD" });
  }

  if (typeof body.displayName !== "string" ||
      body.displayName.length === 0 ||
      Buffer.byteLength(body.displayName, "utf8") > 256) {
    return res.status(400).json({ error: "INVALID_NAME" });
  }

  // Production: actor/profile authorization + DB bound parameters.
  return res.json({ displayName: body.displayName });
});
```

**What the code achieves:**

- Enables the JSON body parser and sets a body byte limit.
- Checks that the root object is not an array/null.
- Only accepts the `displayName` field.
- Does not copy `isAdmin` or `tenantId` onto an entity.

**What the code does not yet cover:** authn/authz, persistence, Unicode scalar validity for escaped surrogates, CSRF strategy if using cookie sessions, generic rate limits, duplicate JSON-key rejection, HTTP gateway consistency, and output HTML encoding. Do not call this example a complete production solution.

### 11.2. The `extended` form parser and nested objects

With `express.urlencoded({ extended: ... })`, how nested form fields are parsed **depends on the option/parser implementation**. Do not assume `user[role]=admin` always becomes an object or always remains a literal key. Test on the exact Express version and config.

When a route does not need nested forms, choose a flat schema, cap parameter count/depth according to the middleware's actual capabilities, and reject unknown fields.

### 11.3. Query parser defaults can change across versions

Express query parsing and related settings can differ across major versions or via a custom query parser. Code like:

```js
const userId = req.query.userId;
```

does not guarantee `userId` is a unique string. It may be missing, repeated, or a structure depending on the parser. Check the type explicitly:

```js
if (typeof req.query.userId !== "string") {
  return res.status(400).json({ error: "INVALID_USER_ID" });
}
```

Also enforce a duplicate-key policy by inspecting the raw query/trusted URL parser **if the endpoint requires uniqueness**. A runtime that already collapsed duplicates to the last value can lose evidence of occurrence count, so choose parser/settings or request validation at the right layer.

### 11.4. Prototype pollution is a compositional issue

Some nested-object parsing/merge code can handle keys like `__proto__`, `constructor`, or `prototype` unsafely. The risk depends on libraries, versions, and subsequent object/merge usage.

Defenses:

- Do not merge `req.body` directly into global config/authorization options.
- Validate keys and types; reject unknown fields.
- Use patched parser versions and dependency auditing.
- Use explicit object shapes and own-properties where appropriate.
- Test nested key handling in a sandbox; do not declare any framework vulnerable by default without verification.

### 11.5. Fastify: body parsing and schema validation

Fastify has built-in content-type parsing for common types and supports route schemas/validation. However, **schemas only protect properly defined fields**; a route might register a custom content-type parser or bypass validation by reading the raw body.

Conceptual example:

```js
const createProfileSchema = {
  body: {
    type: "object",
    required: ["displayName"],
    additionalProperties: false,
    properties: {
      displayName: { type: "string", minLength: 1, maxLength: 100 },
    },
  },
};

// Route registered with the schema; authz/persistence omitted.
// fastify.post("/profiles", { schema: createProfileSchema }, handler);
```

Note that schemas and validation/coercion/unknown-properties behavior may depend on **Fastify/Ajv options**; verify actual runtime behavior and do not assume `additionalProperties:false` yields the same error shape in every config.

### 11.6. NestJS adapters and DTO validation

NestJS can use either the Express or Fastify adapter, so raw parser/body/query semantics may differ. `ValidationPipe` with `whitelist`/`forbidNonWhitelisted` and transform settings can help enforce DTO policy **when configured**, but does not replace object-level authorization.

Conceptual example:

```ts
// Application-specific configuration, not a default for every project.
app.useGlobalPipes(new ValidationPipe({
  whitelist: true,
  forbidNonWhitelisted: true,
  transform: true,
}));
```

`transform:true` does not mean every conversion is safe; explicit DTO validators, primitive/array validation, and strict options for security-sensitive fields are still required.

### 11.7. Required tests on Node.js frameworks

- JSON root array/null vs object.
- Wrong/missing Content-Type.
- Duplicate JSON keys and duplicate query params.
- Nested form keys and dangerous property names.
- Unknown fields such as `role`, `tenantId`.
- Boolean/number/string coercion.
- Unicode/lone surrogates, body size/depth.
- Malformed JSON returning structured 4xx.
- Route handler using only authenticated context.
- XSS output and SQL/NoSQL sinks using safe APIs.

## 12. Flask, Django, and FastAPI: parsed values and schema are two layers

### 12.1. Flask: `request.get_json` and `request.args`

Flask/Werkzeug provides APIs to read query, form, and JSON data. `request.get_json()` parses the body under JSON media types according to specific behaviors/configs; which status an error triggers depends on version and options such as silent/force. **Do not use `force=True` as a default** on public endpoints when business logic requires a proper Content-Type, because it bypasses the media-type check.

`request.args` is a multi-value collection; `getlist` may be needed to check duplicate value counts.

Example:

```python
from flask import Flask, jsonify, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024

@app.get("/search")
def search():
    values = request.args.getlist("q")

    if len(values) != 1:
        return jsonify(error="INVALID_Q_COUNT"), 400

    query = values[0]
    if not query or len(query.encode("utf-8")) > 256:
        return jsonify(error="INVALID_Q"), 400

    # Production: bound SQL parameters, authz, safe HTML rendering.
    return jsonify(query=query)
```

**Not yet handled in the example:** per-field whitespace/Unicode normalization, access control, canonical ID, huge numbers of unknown query keys, gateway parser differentials. A JSON response is not automatically safe if the frontend takes the data and assigns it to `innerHTML`.

### 12.2. Django: `QueryDict` and JSON body

Django `request.GET` / `request.POST` use multi-value structures such as `QueryDict`. `getlist` lets you inspect all values of a key; fetching one value with `get` can discard duplicates when the contract requires a singleton.

`request.POST` is primarily for form data; JSON bodies are usually parsed via `json.loads(request.body)` or a Django REST Framework layer — do not assume Django core auto-populates JSON into `request.POST`.

Conceptual Django view example:

```python
import json
from django.http import JsonResponse

def profile_preview(request):
    if request.method != "POST":
        return JsonResponse({"error": "METHOD_NOT_ALLOWED"}, status=405)

    content_type = request.content_type
    if content_type != "application/json":
        return JsonResponse({"error": "UNSUPPORTED_TYPE"}, status=415)

    try:
        body = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "INVALID_JSON"}, status=400)

    if not isinstance(body, dict) or set(body) != {"displayName"}:
        return JsonResponse({"error": "INVALID_FIELDS"}, status=400)

    name = body["displayName"]
    if not isinstance(name, str) or not (1 <= len(name) <= 100):
        return JsonResponse({"error": "INVALID_NAME"}, status=400)

    return JsonResponse({"displayName": name})
```

The illustrative code still needs **body size limits** in the web server/Django settings before `request.body`, authn/CSRF per application contract, Unicode scalar validation, and object authorization. Exact Content-Type matching in the route can be adjusted to accept supported parameters such as charset per policy.

### 12.3. Django template autoescaping is not an XML/URL/JS sanitizer

Django template escaping suits many HTML text contexts when properly configured; `safe`/`mark_safe` bypasses that protection. A safe body parser does not fix XSS if templates allow raw HTML, nor SQL injection if code concatenates raw SQL.

### 12.4. FastAPI and Starlette

FastAPI uses Starlette for HTTP/request handling and Pydantic for typed route data. It can auto-parse JSON/bodies and return structured validation errors. However, strictness depends on:

- Model/field types.
- Pydantic major version and mode.
- Type coercion rules.
- `extra` policy for unknown fields.
- Validation dependencies and code paths reading `Request`/`request.json()` directly.
- Route/version Content-Type behavior.

Pydantic v2-style model example:

```python
from pydantic import BaseModel, ConfigDict, Field, StrictStr

class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: StrictStr = Field(min_length=1, max_length=100)
```

This model rejects unknown fields and requires a string for `display_name`. It does not verify **Unicode scalar text**, object-level authorization, storage rules, or HTML-safe output on its own. If a project uses Pydantic v1, the config syntax differs.

### 12.5. Starlette multipart form APIs need quotas

Request form parsing has options/capabilities for field/file counts and part sizes depending on Starlette version. When accepting uploads, check the **default limits and how limits are enforced at actual runtime**; do not rely solely on a model validator running after the entire file has been read.

### 12.6. Python-specific pitfalls

- `bool("false")` is `True` in Python if code coerces booleans via truthiness: never use this instead of type validation.
- `isinstance(True, int)` returns `True` because `bool` is a subclass of `int`: validators for exact integers may need to exclude `bool`.
- `json.loads` has behaviors for duplicate names/number parsing; if the contract needs strict duplicate rejection, configure a parser hook.
- Unicode `\u` escapes may require scalar validation after parsing.
- Dictionary unpacking `entity.__dict__.update(input)` can cause mass assignment.
- Jinja2 `Template(user_input).render()` can turn data into template source.


## 13. Spring MVC/Boot: HTTP message converters and data binding

### 13.1. `@RequestBody` vs `@RequestParam` and `@ModelAttribute`

In Spring MVC, request data can reach a controller through several paths:

- `@RequestBody`: body is converted via an appropriate `HttpMessageConverter` (often JSON via Jackson when dependencies/config are present).
- `@RequestParam`: query/form parameters bound to method parameters.
- `@PathVariable`: route-matched path variables.
- `@ModelAttribute`: data binder maps request parameters onto object properties, often useful for forms.
- Multipart APIs for files/parts depending on setup.

**Do not assume every request goes through Jackson/JSON.** An endpoint accepting a form binder may have a different policy from a DTO receiving JSON.

### 13.2. Separating DTOs from entities is a key safeguard

Java example (illustrating Spring MVC + Bean Validation when validation dependencies are enabled):

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record ProfilePatch(
    @NotBlank @Size(max = 100) String displayName
) {}

@RestController
@RequestMapping("/api/profiles")
class ProfileController {

    @PatchMapping("/{id}")
    ResponseEntity<?> update(
        @PathVariable String id,
        @Valid @RequestBody ProfilePatch patch
    ) {
        // TODO production:
        // identify current actor, authorize profile id,
        // update only displayName using ORM/SQL bound parameters.
        return ResponseEntity.ok(
            java.util.Map.of("displayName", patch.displayName())
        );
    }
}
```

The snippet does not automatically prevent the app from granting unauthorized roles if the controller is wrong. **A DTO containing only `displayName` narrows the surface**, while whether unknown JSON properties are ignored or rejected is **Jackson/deserializer configuration-dependent**. If strict unknown-field rejection is needed, configure and test it.

### 13.3. `@ModelAttribute` and property binding

A form may include keys not shown in the UI, such as `isAdmin`. If the binder attaches request parameters directly onto a full domain entity, that poses a **mass assignment** risk.

Measures:

- Use dedicated form DTOs with only editable properties.
- Restrict allowed/disallowed fields or use an explicit binding policy where appropriate.
- Check conversion errors and data validation.
- Base authz always on server-side principal/resource lookup.
- Do not use domain entities with security-sensitive setters as public input types unless explicitly controlled.

### 13.4. Jackson type handling

Jackson is powerful, supports many JSON→Java mappings, and supports polymorphic deserialization by configuration. Do not arbitrarily enable default typing/class names from untrusted input. Use explicit DTO types and a subtype allowlist when polymorphism is genuinely needed.

Test:

- Root array vs object.
- Numeric overflow, enum coercion, and string-to-number.
- Unknown fields/aliases.
- Duplicate JSON property handling per policy.
- Polymorphic type tags if used.
- Deep/large JSON quotas.
- Unicode/text round-trip.
- Error responses without internal stack traces.

**Never claim a specific Jackson version/config is safe without checking the deployment.**

### 13.5. Spring Expression Language (SpEL) and template injection

Spring can evaluate expressions for configuration/application features. An ordinary string after JSON parsing **must not be fed as raw expression source**. If the application invokes an expression parser on user data, the parser has crossed from “data” into a **code-like language**.

Right direction: keep the expression/template fixed, bind variables via the engine's API if supported, restrict operations/classes, and check authorization. **The JSON parser is not responsible for blocking SpEL injection downstream.**

### 13.6. Spring MVC integration test matrix

| Test | What to verify |
|---|---|
| JSON Content-Type + valid DTO | Accepted, properly typed value |
| Unsupported media type | Controlled 415 per route contract |
| Unknown `isAdmin` | Rejected/ignored per policy, entity permissions unchanged |
| Duplicate keys | Per parser config; no ambiguous authz |
| Invalid boolean/integer | Clear validation/conversion error |
| Multipart/form endpoint | Binder does not assign privileged fields |
| SQL operations | JPA/driver value binding, tenant scope |
| Template render | Plaintext does not become expression/HTML source |
| JSON polymorphic metadata | Does not instantiate unapproved classes |
| Body/depth over limit | Rejection + resource safety |

## 14. ASP.NET Core: input formatters, model binding, and validation

### 14.1. Sources of model binding

ASP.NET Core performs model binding from route, query, form, headers, and body/input formatters, depending on MVC/minimal API/endpoint type and annotations. JSON serialization commonly uses `System.Text.Json` in modern configurations, though options or alternative serializers can change behavior.

**Do not treat all sources as equivalent.** An `id` from the route must be authorized; a `tenantId` from the body must not replace the principal context.

### 14.2. Separating request models from entities

Conceptual controller example:

```csharp
using System.ComponentModel.DataAnnotations;
using Microsoft.AspNetCore.Mvc;

public sealed class UpdateProfileRequest
{
    [Required]
    [StringLength(100, MinimumLength = 1)]
    public string DisplayName { get; init; } = "";
}

[ApiController]
[Route("api/profiles")]
public sealed class ProfilesController : ControllerBase
{
    [HttpPatch("{id}")]
    public IActionResult Patch(
        string id, [FromBody] UpdateProfileRequest request)
    {
        // Production: resolve authenticated actor and authorize id.
        // Update only editable DisplayName on server-loaded entity.
        return Ok(new { displayName = request.DisplayName });
    }
}
```

`[ApiController]` has conventions supporting validation responses when model state is invalid, but exact behavior depends on setup. This is **not** proof that the runtime auto-rejects every unknown JSON property. If the app needs `Disallow` for unknown members, check serializer options and test.

### 14.3. Mass assignment in ASP.NET

If the request model also includes `IsAdmin`, `OwnerId`, `TenantId`, and the controller assigns all values onto the entity, the framework cannot guess which fields the user is not allowed to modify.

Better approach:

- Input DTO contains only editable fields.
- Explicit field mapping onto a loaded/authorized domain entity.
- Object/action-level authorization separated from model validation.
- Do not bind full entities directly on public update endpoints.
- Test sending extra security-sensitive keys and verify **server-managed fields do not change**.

### 14.4. JSON number/string/date conversion

Check parser options for:

- Unknown properties.
- Case-insensitive property names or naming policies.
- Type coercion/number handling.
- Nullability/required fields.
- Dates/timezones/enum representations.
- Collection depth/body limits.
- Unicode escaping and invalid representations.

What held for one `System.Text.Json` version must not be assumed for another version. If the application chooses Newtonsoft.Json or custom converters, review settings such as type metadata and custom deserialization.

### 14.5. Razor and HTML output

Razor generally HTML-encodes interpolated strings by context, but raw HTML helpers/APIs such as `Html.Raw` bypass escaping.

**A body parsed into a proper string does not make it safe for `Html.Raw` or JavaScript source.** Use safe template binding, URL validation, and context-specific serialization; verify browser behavior with text containing `<`, `"`, `&`, and Unicode.

### 14.6. ASP.NET Core test matrix

- JSON body vs form/query/route model binding.
- Unknown security-sensitive keys and duplicate names.
- Validation of nullable/required/enum fields.
- Exact numeric representations for IDs/money.
- Antiforgery/CSRF when using cookie-authenticated forms per app design.
- Upload/file size quotas and content inspection.
- HTML/Razor output encoding.
- Authenticated user vs request-supplied tenant/role.
- Serializer update behavior, unknown property policies.
- Middleware order, exception handling, and safe error responses.

## 15. Rails: Rack parsing, Strong Parameters, and Active Record

### 15.1. Request parameters and nested structures

In Rails, Rack and ActionController process query/form/body params according to the configured stack. Nested params are convenient for forms, yet increase the likelihood of bodies containing properties the UI does not display.

Policy:

- Allowed attributes are defined at the controller/service layer.
- Strong Parameters are used properly to permit editable fields.
- Do not pass raw `params` straight into a model or call `permit!` on untrusted requests merely to avoid validation errors.
- Object/tenant authorization must run before updates.

### 15.2. Strong Parameters example

```ruby
class ProfilesController < ApplicationController
  def update
    profile = current_user.profiles.find(params[:id])

    if profile.update(profile_params)
      render json: { displayName: profile.display_name }
    else
      render json: { error: "INVALID_PROFILE" },
             status: :unprocessable_entity
    end
  end

  private

  def profile_params
    params.require(:profile).permit(:display_name)
  end
end
```

The example permits only `display_name` and looks up the profile via the authenticated user's association. Production requires detailed policy, CSRF/authn, validations, error disclosure controls, nil/missing params handling, and tenancy setup.

**Strong Parameters is not SQL escaping by itself.** Safe Active Record query APIs must be used properly, especially never passing raw user strings into `order`/`where`/raw SQL fragments.

### 15.3. Rails templates and HTML-safe strings

Rails view helpers generally HTML-escape ordinary values by context, but mechanisms marking strings as HTML-safe/raw bypass that layer. Review:

- `raw` and `html_safe` on untrusted input.
- User-provided `href` or image URL destinations.
- Markdown/rich HTML sanitization policy.
- JavaScript embedding.
- Admin/support dashboards and email templates.

### 15.4. Rails parser/parameter limits

Rack/Rails has limits regarding nesting/parameters/bytes depending on version, configuration, and server. Do not assert that default limits suffice for public uploads or GraphQL/JSON inputs; test empirically.

### 15.5. Recommended Rails tests

- Nested form keys and unknown attributes.
- Mass assignment test with `role`/`owner_id`.
- Repeated query params and parameter order.
- Active Record query structure with quotes/semicolons.
- Route/path normalization and redirect URL validation.
- Multipart filename/size constraints.
- ERB rich-text output with literal `<b>`.
- Strict/known model fields after framework upgrades.

## 16. Framework comparison: do not equate parsing with security

| Ecosystem | Typical entry point | Items to verify yourself |
|---|---|---|
| Express | JSON/urlencoded/query middleware | Middleware order, nested parser, body limits, DTO allowlist |
| Fastify | Content-type parser + route schema | Schema validator/coercion, body limit, custom plugins |
| NestJS | Express/Fastify adapter + pipes | Adapter semantics, ValidationPipe options, DTO transforms |
| Flask | `request.get_json`, `args`, `form` | Multi-values, media type, size quota, schema outside core |
| Django | `QueryDict`, request body, DRF parser if used | JSON/form distinction, duplicate values, model/form field policy |
| FastAPI | Starlette request + Pydantic | Type coercion, extras, file/form limits, direct Request bypass |
| Spring | `HttpMessageConverter`, `@ModelAttribute` | Jackson settings, data binding, DTO fields, SpEL escapes |
| ASP.NET Core | Input formatters/model binding | Serializer options, attribute sources, validation and over-posting |
| Rails | Rack params + Strong Parameters | Nested params, `permit` scope, raw SQL/HTML helpers |

**Read this table as a list of things to verify, not a scorecard of which framework is “safer”.** A system with explicit schemas, code review, and defense-in-depth can be safer than an application using a framework with many default protections that are bypassed via custom code.


## 17. XML default parser: DTD, external entities, and resource access

### 17.1. XML parsers have features not every app needs

XML parsers can support DTDs, general/parameter entities, external subsets, XInclude, XML Schema, XSLT, and namespace processing. **If a feature allows unintended resource access**, untrusted XML data can lead to XXE, SSRF, file disclosure, or resource exhaustion.

There is no universal rule that “XML parsers disable external entities by default”. This depends on **the library, version, how the parser is constructed, options, and auxiliary processors**.

### 17.2. Plain XML does not require an external DTD

```xml
<?xml version="1.0" encoding="UTF-8"?>
<message>Xin chào &amp; cảm ơn</message>
```

`&amp;` is a predefined XML entity. If an app only accepts a simple `message` document, it typically does not need DTDs/external entities.

Recommended policy:

- Prohibit DOCTYPE/external entity resolution when unnecessary.
- **Deny by default** resolver; do not load files/HTTP URLs.
- Limit bytes, depth, entity expansion, and time.
- Inspect separate XSLT/XInclude/schema imports if workflows use them.
- Catch parse errors cleanly without echoing raw XML or file paths.
- Test on the real parser/runtime.

### 17.3. Python illustration with `defusedxml`

```python
from defusedxml import ElementTree

def parse_message(xml_bytes: bytes) -> str:
    root = ElementTree.fromstring(
        xml_bytes,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    if root.tag != "message":
        raise ValueError("INVALID_ROOT")
    return root.text or ""
```

`defusedxml` is a separate dependency, not the full API of standard `xml.etree.ElementTree`. Options/APIs must be verified on the installed version. The snippet illustrates a “no DTD needed” policy; it still lacks size/DTD quotas, schema, authz, and downstream output safety.

### 17.4. Java JAXP/.NET/Node XML

Java DOM/SAX/StAX, XSLT, and Schema factories have distinct features to prevent external DTD/entities/resource loading. .NET `XmlReaderSettings`/`DtdProcessing`/`XmlResolver` has its own policy. Node.js typically uses an XML library chosen by the project; one cannot assume a single default parser across all Node projects.

**Test “no unintended file/network access”** using a mock resolver/blocked egress in a sandbox; never let the parser access real secrets.

## 18. YAML default loader and unsafe object construction

### 18.1. YAML has tags, anchors, and aliases

Beyond scalars/lists/maps, YAML has tags and alias constructs. Depending on the library/loader, these features can instantiate custom objects or increase resource usage.

If YAML data comes from an untrusted source, choose a **safe loader** and **typed schema**. Do not use an object-constructing loader merely because it is convenient for internal configuration.

### 18.2. PyYAML example

```python
import yaml

def parse_public_config(raw: str) -> dict:
    config = yaml.safe_load(raw)

    if not isinstance(config, dict):
        raise ValueError("INVALID_ROOT")

    if set(config) != {"name", "enabled"}:
        raise ValueError("INVALID_FIELDS")

    if not isinstance(config["name"], str):
        raise ValueError("INVALID_NAME")

    if type(config["enabled"]) is not bool:
        raise ValueError("INVALID_ENABLED")

    return config
```

**A safe loader does not mean everything is already safe:**

- Aliases/nesting/size may still require resource limits.
- Implicit scalar type resolution varies across YAML parsers/versions.
- Duplicate mapping keys may be resolved last/first or rejected depending on the library.
- Business validation and authorization remain mandatory.
- Do not automatically merge keys from YAML into sensitive server settings.
- Do not automatically fall back JSON→YAML if the API only supports JSON.

### 18.3. Testing YAML parser policy

| Fixture | Expected |
|---|---|
| Valid map structure | Typed DTO, editable keys only |
| Unknown key such as `role` | Reject |
| Unknown YAML tag | Safe loader does not instantiate class |
| Duplicate mapping keys | Per strict duplicate policy |
| Very deep aliases/objects | Resource limit or controlled rejection |
| String looking like boolean/date | Value follows documented scalar policy |
| Extra trailing document | Reject if endpoint allows only one document |
| Invalid UTF-8 | Decode error per charset policy |

## 19. Route/path parser: normalized value and object authorization

### 19.1. Route parameter is structure

In route `/files/{fileId}`, slashes separate segments. Percent-encoded slashes `%2F` or `%252F` may be decoded/rejected differently between a reverse proxy and a backend router. Some stacks also handle backslashes, duplicate slashes, semicolon path parameters, or dot segments differently.

Controls needed:

- One canonical parsing representation for route IDs.
- Explicit opaque ID grammar, not arbitrary filesystem paths.
- Validate after the normalizations the application actually uses.
- Map IDs to server-managed storage.
- Object/tenant authz before returning/creating files.
- Test ingress + router + downstream lookup.

### 19.2. Sample ID validator

```python
import re

FILE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")

def validate_file_id(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("INVALID_FILE_ID")
    if FILE_ID.fullmatch(value) is None:
        raise ValueError("INVALID_FILE_ID")
    return value
```

An encoded slash may be rejected by the route/parser before reaching the validator. That is parser rejection; do not infer from it that filesystem containment or authorization has been tested.

### 19.3. Path canonicalization does not solve symlinks/races

Even if input has no `..`, storage mapping can still point to an out-of-scope file, symlink, or guessable object ID. Use server-managed resource IDs, permission checks, filesystem isolation, and race-resistant file opening mechanisms where appropriate.

### 19.4. Cache keys must also be consistent

Edge cache/router and app must understand canonical routes/queries consistently with the authorization context. Do not cache private responses based on raw URLs while ignoring the authenticated principal or normalized keys affecting the resource.

## 20. Headers, cookies, and trusted proxy settings

### 20.1. HTTP request framing is a parser boundary

If a reverse proxy and backend interpret request framing inconsistently, request smuggling/desynchronization can occur. Ensure:

- Patched, consistently configured HTTP servers/proxies.
- Reject malformed/ambiguous framing.
- Limit header size/count.
- Safe interoperability testing in staging.
- Do not infer safety from a single middleware.

### 20.2. `X-Forwarded-*` is not inherently trusted data

Proxy metadata such as `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` should only be trusted when the source is a **trusted proxy** and ingress strips/overwrites client-sent headers.

If proxy trust is misconfigured, the app may:

- Record the wrong client IP and misapply rate limits.
- Generate absolute redirect/reset URLs with out-of-policy hosts.
- Misjudge HTTPS/origin.
- Write security audits with forged actor/location.

**Do not use raw Host/Forwarded headers as the trusted application origin** for password resets, OAuth callbacks, or signed links; use configured trusted origins.

### 20.3. Cookies and session identity

The cookie parser reads names/values; **it does not prove the session is authenticated**. Cookie-authenticated endpoints need appropriate signed/encrypted/session-store token handling, expiry/rotation, and CSRF controls per the threat model.

Test duplicate cookie names/malformed values against parser behavior; do not log session secrets on parse errors. `Secure`/`HttpOnly`/`SameSite` attributes are cookie-layer policies, not JSON body parser behaviors.

### 20.4. Response header injection

Do not construct header source by concatenation with newlines or raw user strings. Use framework header-setting APIs and value constraints; log header parse errors as structured/redacted events.

## 21. Security gateway, signatures, and parser consistency

### 21.1. Gateway/WAF vs backend

A WAF may inspect one representation while the backend parses another. Test:

- Duplicate parameters and JSON keys.
- Encoded delimiters/decode count.
- Content-Type/charset variants.
- Route canonicalization and headers.
- Different nested form object parsers.
- Actual business authorization outcomes.

**A WAF “pass” does not prove backend input is safe.** The backend still needs typed validation, authz, and safe sink APIs.

### 21.2. Webhook signatures and raw bytes

Many webhook providers sign raw HTTP bodies. If the app parses/normalizes/reserializes before verification, the bytes have changed.

```mermaid
flowchart TD
    A["Bounded raw request bytes"] --> B["Verify provider signature contract"]
    B -->|"Invalid"| X["Reject without side effect"]
    B -->|"Verified"| C["Parse Content-Type"]
    C --> D["Strict typed schema"]
    D --> E["Authz/ownership + idempotency"]
    E --> F["Business action"]
```

If the provider signs **canonical JSON** rather than raw bytes, follow the exact canonicalization algorithm. Do not assume a single order for every provider; the rule is to **verify the representation specified by the protocol**.

### 21.3. Middleware order and resource limits

If the parser runs before authn, the server can still be forced to consume heavy memory/CPU on unauthenticated requests. Enforce ingress/body/part limits early, avoid side effects inside parsers, and apply appropriate rate controls.

### 21.4. Error handling is a boundary

- Malformed JSON/XML → structured 4xx, no internal stack traces.
- Oversized body → reject/cleanup, avoid partial file writes.
- Unsupported Content-Type → reject, no unexpected parser fallback.
- Duplicate sensitive keys → deterministic policy.
- Logs record error code, route, and safe metadata; no raw credentials/body/PII.

## 22. Parser output can still suffer injection at sinks

| Downstream sink | Post-parse error | Defense |
|---|---|---|
| SQL/ORM | Concatenating string value into SQL source | Prepared statements/value binding; identifier allowlist |
| NoSQL | Using raw parsed object as filter/operator | Explicit fixed query shape, typed values |
| Shell/process | Concatenating text into shell command string | Fixed executable, separate argv, option allowlist |
| LDAP | Concatenating raw username into filter grammar | RFC-compliant LDAP filter encoding/SDK |
| XPath/XQuery | Concatenating untrusted text into expression | Variable/parameter binding |
| Template | Compiling untrusted string as template source | Fixed template, bound values, escaped output |
| HTML/DOM | Using `innerHTML`/raw helper | `textContent`, template autoescape, rich sanitizer |
| URL | Using user string as full `href`/redirect | URL parser, scheme/host/port policy |
| File path | Using route value as filesystem path | Server-managed ID, containment, authz |
| AI/tool executor | Trusting text pretending to be roles/tool commands | Structured roles, tool argument authorization |

**Do not use parser validation as a substitute for these protections.** A body with a valid `"O'Connor"` string can still cause SQL injection if code builds SQL via concatenation. A valid `"<b>Hi</b>"` string can still create an HTML node if assigned to `innerHTML`.

### 22.1. SQL illustration

```python
# DO NOT:
sql = "SELECT id FROM users WHERE name = '" + user_name + "'"

# DO:
sql = "SELECT id FROM users WHERE tenant_id = ? AND name = ?"
params = (trusted_tenant_id, validated_user_name)
```

### 22.2. DOM illustration

```javascript
// DO NOT:
element.innerHTML = userText;

// DO for plaintext:
element.textContent = userText;
```

### 22.3. Process illustration

```python
# DO: fixed executable, separate arguments; validate tool-specific options.
argv = [
    "/opt/approved/bin/converter",
    "--input-id", validated_internal_id,
]
# Run in sandbox/quota when business truly needs it; do not concatenate shell text.
```

### 22.4. Authorization separates parser and serializer

A client sending `tenantId` in JSON has no right to change the authenticated tenant. Route/body values are only **candidates**. The server must load the resource and verify ownership/action on the backend. If the parser/security filter reads differently from the handler, bypasses can occur even when each parser obeys its own grammar.


## 23. Case study 1: duplicate query keys cause authz and business handler to disagree

### 23.1. Scenario

An internal API has a route:

```text
GET /api/reports?scope=own
```

Policy allows the caller to view only reports belonging to themselves. Suppose middleware checks `scope` using the **first value**, while the handler picks the **last value** from the same query; a request with duplicate keys can cause the two layers to interpret it differently.

This is a **parser differential/authorization issue**; do not conclude an exploit exists on a specific system without verifying.

### 23.2. Architectural mistake

```text
HTTP query with duplicate keys
  → security middleware: sees first scope
  → application handler: sees last scope
  → DB query selection using handler value
```

If middleware confirms `own` while the handler picks a broader scope, policy can be bypassed.

### 23.3. Solution

- Define `scope` as a **single-value enum**.
- Reject duplicate occurrences before business routing.
- Use the same parsed canonical representation in the security check and handler.
- Apply a trusted principal/owner filter in the DB, not merely trusting client `scope`.
- Test through ingress/proxy + framework route + DB fixture.
- Measure/log duplicate-key rejections with safe error codes without logging raw secrets.

### 23.4. Test oracle

| Test | Expected |
|---|---|
| `scope=own` | Accepted if caller has permission |
| `scope=all` | Accepted only with corresponding permission |
| Duplicate `scope` | Rejected per explicit singleton policy |
| Unknown `scope` | Rejected |
| Missing `scope` | Documented default, no privilege escalation |
| Encoded key name | Consistent canonical key interpretation |
| Authenticated tenant A + requested tenant B | Does not return tenant B resources |
| Gateway/parser version change | Same accepted/rejected semantics |

**Invariant:** authorization does not depend on “first wins” or “last wins” parser behavior, but on a single input contract and server-trusted identity.

## 24. Case study 2: JSON parser works, yet auto-binding allows modifying privileges

### 24.1. Scenario

An API lets users update their display name:

```http
PATCH /api/profile/me
Content-Type: application/json
```

Valid body:

```json
{
  "displayName": "Nguyễn Thị Ánh",
  "role": "admin"
}
```

The JSON parser parses both fields cleanly. If code uses:

```javascript
// DO NOT: hand every user-supplied field to ORM/entity update.
await user.update(req.body);
```

and the ORM/entity allows writing `role`, the user can change privileges. This is **mass assignment**, not a JSON syntax parser bug.

### 24.2. Fix with editable DTO and authz

```javascript
function parseDisplayNamePatch(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }

  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("UNSUPPORTED_FIELD");
  }

  if (typeof body.displayName !== "string" ||
      body.displayName.length === 0 ||
      body.displayName.length > 100) {
    throw new Error("INVALID_NAME");
  }

  return { displayName: body.displayName };
}
```

Next, the application verifies the authenticated actor, loads the user record, and updates only `displayName` via explicit ORM mapping. The example does not yet handle Unicode scalar/byte/grapheme quotas; those belong to detailed field policy.

### 24.3. Test matrix

- Valid `displayName` only → updates the exact field.
- Includes `role`/`isAdmin`/`tenantId` → rejected or ignored per documented policy; **privileged fields remain unchanged**.
- Root JSON array/null → rejected.
- Unknown nested object in displayName → rejected.
- Duplicate JSON key → handled per parser policy, unambiguous.
- Unauthorized user ID → no update.
- Quotes/Unicode in name → text preserved; SQL prepared binding.
- Validation fails → no DB write, queue publish, or email.

### 24.4. Second-order risk

A properly stored display name may be rendered inside an admin dashboard tooltip; if rendered as raw HTML, XSS occurs. Thus fixing mass assignment does not replace output encoding.

## 25. Case study 3: route encoded delimiter across two layers

### 25.1. Context

A file download API:

```text
GET /api/files/{fileId}
```

The gateway/router and backend framework may decode encoded slashes differently. If the security check inspects the raw path while file lookup uses the decoded value, the app may resolve **two different identities** for the same request.

### 25.2. Test representations

```text
approved ID:       invoice_001
contains slash:    a/b
encoded slash:     a%2Fb
double encoded:    a%252Fb
dot segments:      ../
unicode fullwidth: ／
```

Do not send these cases to a real file store. In a **sandbox test tenant**, verify route handling and opaque ID grammar.

### 25.3. Correct design

1. The server defines file ID grammar and canonicalization policy.
2. The router/parser either rejects malformed/ambiguous routes or converts to the canonical ID.
3. The controller validates the exact ID used in storage lookup.
4. Authz checks the caller against the **server-loaded file object**, not just the filename.
5. Storage mapping does not accept arbitrary client file paths.
6. Regression tests run on the same proxy/router stack as production.

### 25.4. Do not confuse symptoms with exploitation

If the framework returns 404 for `%2F`, that may be normal behavior. Do not conclude a path traversal vulnerability without proving out-of-policy resource access.

## 26. Case study 4: middleware upgrade changes query field type

### 26.1. Scenario

A service previously read:

```javascript
const filter = req.query.filter;
// Code expects a string at all times.
```

After a query parser or middleware config change, inputs with bracket notation can become objects/arrays in certain parser modes.

If the app keeps calling string APIs or merges `filter` into a NoSQL query, crashes/type confusion or query-shape changes can result.

### 26.2. Prevention

- Typed schema validation at controller/service.
- Enable nested parsing only if the route truly needs it.
- Test first/last/array/object semantics for duplicates.
- Do not merge raw query data into query options/config.
- Update dependencies/adapters with a test corpus for special values.
- Rollback/canary based on observed behavior, not only business-function unit tests.

### 26.3. Golden requests for upgrades

```text
?filter=active
?filter=active&filter=inactive
?filter[status]=active
?filter[]=active
?filter=%7Bstatus%7D
?filter=a%26b
```

Each request has an expected parser result/rejection defined by the organization. Avoid “if HTTP returns 200 then everything is fine”; assert data shape and authorization side effects.

## 27. Designing a test matrix for Framework default parser

The matrix below is a **test plan**, not results run on a real framework.

| Boundary | Fixture | Expected outcome |
|---|---|---|
| Content-Type | JSON body with valid type | JSON parser selected |
| Content-Type | Unsupported media type | Controlled rejection |
| Content-Type | Missing header, body present | Per contract, no unintended fallback |
| Content-Type | JSON with charset variant | Parse/reject per supported charset |
| Raw bytes | Invalid UTF-8 | Strict reject if contract requires UTF-8 |
| Raw bytes | Body exceeds quota | Early reject; no partial side effect |
| JSON syntax | Missing `}` | Controlled 4xx |
| JSON syntax | Trailing comma | Per parser grammar, do not auto-“repair” against policy |
| JSON root | Array on object-only endpoint | Reject |
| JSON root | `null` | Reject if object required |
| JSON type | Object instead of string | Reject, do not turn into NoSQL query |
| JSON type | String instead of boolean | Reject or explicit conversion |
| JSON number | Exceeds exact integer range | Reject/preserve per schema |
| JSON duplicate | `role` twice | Clear duplicate policy |
| JSON unknown | `isAdmin` outside DTO | Reject/ignore per policy, no update |
| JSON Unicode | Decomposed/precomposed text | Field normalization contract |
| JSON Unicode | Escaped lone surrogate | Scalar validity policy |
| Form | Repeated checkbox/key | Proper multi-value policy |
| Form | Bracket nesting | Flat/nested behavior verified |
| Form | Very many parameters | Quota rejection |
| Query | Duplicate `scope` | Singleton policy reject |
| Query | Literal plus vs space | Clear decoder contract |
| Query | Encoded ampersand | Remains one value |
| Query | Percent error | Controlled rejection/error policy |
| Query | Missing key | Default/reject per contract |
| Multipart | Missing/invalid boundary | Controlled parse error |
| Multipart | Many files/parts | Limits, cleanup |
| Multipart | Filename Unicode/quotes | Metadata preserved, no path injection |
| Multipart | Fake MIME | Content validation policy |
| Multipart | Large upload | Streaming quota, no disk fill |
| Path | Encoded slash | Consistent routing/ID rejection |
| Path | Dot segments | Canonical path policy |
| Path | Backslash variant | Platform-specific behavior test |
| Header | Duplicate framing header | Proxy/backend consistency, reject ambiguity |
| Header | Forwarded from untrusted client | Ignore/reject per trusted proxy policy |
| Host | Unapproved host | Do not generate reset/redirect to unknown host |
| Cookie | Invalid session | Do not authenticate |
| Cookie | Duplicate names | Consistent cookie parser/session policy |
| XML | DTD/external entity | Denied unless explicitly approved use |
| XML | Entity expansion | Bounded parser behavior |
| YAML | Unknown object tag | Safe loader reject/no object construction |
| YAML | Duplicate mapping keys | Strict documented policy |
| YAML | Deep aliases | Resource limits |
| Binding | Extra privileged fields | Do not mutate server-managed fields |
| Binding | Null/empty/false values | Clear typed semantics |
| Binding | Date/number coercion | No silent identity change |
| Downstream SQL | Apostrophe in name | Bound value, SQL shape unchanged |
| Downstream NoSQL | Nested object from body | Fixed filter structure |
| Downstream process | Separator in filename | Fixed executable/argv/option policy |
| Downstream HTML | `<b>` in display name | Literal text, no unexpected element |
| Downstream URL | Full `javascript:` link | Scheme policy reject |
| Downstream template | Expression-looking string | Not compiled as template source |
| Authz | Client-supplied tenant ID | Ignored/validated; server context enforced |
| Webhook | Signed bytes vs reserialization | Verify prescribed representation |
| Monitoring | Parser error with secret in input | No raw secret leak |
| Middleware | Version/adapter change | Golden fixtures same semantics |
| E2E | Input rejected before sink | Mark validation PASS, sink not exercised |
| E2E | Mock not called unexpectedly | No side effect proof |
| CI | Parser crash/time/resource overrun | Fail with reproducible input |

### 27.1. The test matrix must match the route's contract

A public JSON endpoint does not need to simultaneously support XML and YAML just for testing; **it must reject those media types**. Similarly, a form route may require repeated fields, whereas `scope` is a singleton.

**Do not turn the test matrix into a demand that the framework accept every input.** Verify exactly which inputs must be accepted and which must be rejected.

### 27.2. Do not assert only HTTP status

Each test should verify at minimum:

- Selected parser and data shape at the controller.
- Invalid cases return the right error code without stack traces.
- Presence/absence of business side effects.
- Resource/tenant authorization.
- If reaching a sink: SQL template, HTML DOM, process argv, or query filter structure.
- Traces/logs contain no secrets.

### 27.3. Testing raw HTTP framing may require a dedicated harness

An HTTP client library may normalize headers/paths automatically before sending. Testing HTTP framing/parser differentials requires **controlled test infrastructure** and an appropriate compliance/security test suite. Never send malformed desync requests to production or third-party traffic.


## 28. Python test harness: duplicate JSON keys and Unicode text

### 28.1. Standard `json.loads` does not enforce duplicate-key rejection

If an API requires JSON objects **without duplicate keys**, `object_pairs_hook` can explicitly reject them during parsing. Pure Python example:

```python
import json

class DuplicateKeyError(ValueError):
    pass

def reject_duplicate_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise DuplicateKeyError(f"DUPLICATE_KEY:{key}")
        obj[key] = value
    return obj

def reject_nonfinite_constant(token):
    # Python json.loads accepts NaN/Infinity by default,
    # even though they are not part of standard JSON. This contract rejects them.
    raise ValueError("INVALID_NONFINITE_NUMBER")

def strict_json_object(raw_bytes: bytes):
    # Protocol contract: UTF-8 text and object root.
    text = raw_bytes.decode("utf-8", errors="strict")

    obj = json.loads(
        text,
        object_pairs_hook=reject_duplicate_pairs,
        parse_constant=reject_nonfinite_constant,
    )

    if not isinstance(obj, dict):
        raise ValueError("JSON_ROOT_MUST_BE_OBJECT")

    return obj

def test_duplicate_keys_rejected():
    raw = b'{"scope":"own","scope":"all"}'
    try:
        strict_json_object(raw)
    except DuplicateKeyError:
        pass
    else:
        raise AssertionError("Expected duplicate-key rejection")

def test_single_value_preserved():
    raw = '{"name":"Nguyễn & Co."}'.encode("utf-8")
    assert strict_json_object(raw)["name"] == "Nguyễn & Co."
```

### 28.2. A parser hook is only one component

The snippet above:

- Rejects duplicates in JSON objects (including nested objects because the hook is invoked on every object created).
- Enforces an object root.
- Uses strict UTF-8 decoding.

Still required:

- **Body byte cap before decoding**; the snippet does not cap size/depth itself.
- Field allowlist/types/schema.
- Unicode scalar validation if needed (e.g., escaped lone surrogates).
- Number range policy (`json.loads` can return arbitrary-precision Python integers within parser limits).
- `NaN`/`Infinity` tokens are nonstandard JSON; e.g., use `parse_constant` to reject rather than accepting `json.loads` defaults.
- 4xx error mapping and no-side-effect guarantees.
- Do not log key names if keys can contain secrets/PII in errors.
- Driver/response output controls.

In production code, use reviewed framework parser hooks or serializer/schema mechanisms; avoid adding a parallel parser in a security layer while the controller continues using a different parser.

### 28.3. Scalar validity after JSON parse

A text field may contain a JSON escape specifying a **lone surrogate**, depending on the runtime parser:

```python
def is_utf8_scalar_text(value: str) -> bool:
    if not isinstance(value, str):
        return False
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError:
        return False
    return True

def test_escaped_surrogate_field_rejected_by_policy():
    parsed = strict_json_object(b'{"name":"\\ud800"}')
    assert is_utf8_scalar_text(parsed["name"]) is False
```

If a field requires byte-preserving arbitrary binary, do not stuff it into a Unicode string; use a separate **binary/base64 contract**. Do not treat a UTF-8 error as evidence of SQL injection.

## 29. Flask integration test: query single-value policy

Assume the Flask route uses `request.args.getlist("q")` from section 12 and allows exactly one `q`.

```python
import pytest

@pytest.mark.parametrize(
    ("query", "expected_status"),
    [
        ("q=Alice", 200),
        ("q=O%27Connor", 200),
        ("q=Nguy%E1%BB%85n", 200),
        ("q=A%26B", 200),
        ("q=A&q=B", 400),
        ("q=", 400),
        ("", 400),
    ],
)
def test_query_contract(flask_client, query, expected_status):
    response = flask_client.get("/search?" + query)
    assert response.status_code == expected_status
```

`flask_client` here is a test-client fixture that must be provided by the project; it is not a built-in global. Tests should also assert the exact JSON semantic value and no extra keys/unauthorized access.

### 29.1. Positive checks for semantic value

```python
def test_query_ampersand_is_one_value(flask_client):
    response = flask_client.get("/search?q=A%26B")
    assert response.status_code == 200
    assert response.json["query"] == "A&B"
```

This test proves the parser preserves the query value across the route. It **does not** test backend SQL binding or HTML output: add corresponding tests when the route actually uses those sinks.

### 29.2. Parser rejection differs from sink safety

If a malformed query returns 400 before the controller, that may be correct parser behavior. However, you cannot mark “HTML/XSS PASS” if the value was never rendered, or “SQL PASS” if the database adapter was never called.

**Name tests after the boundary actually tested:** `rejects_duplicate_q`, `retains_ampersand_as_query_data`, `uses_bound_search_value`, `renders_search_term_as_text`.

## 30. JavaScript test harness: parser shape and model allowlist

### 30.1. Validate parsed object with explicit mapping

```js
function parseDisplayNamePatch(body) {
  if (body === null || typeof body !== "object" ||
      Array.isArray(body)) {
    throw new Error("INVALID_BODY");
  }

  const keys = Object.keys(body);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("INVALID_FIELDS");
  }

  const name = body.displayName;
  if (typeof name !== "string" ||
      name.length < 1 ||
      Buffer.byteLength(name, "utf8") > 256) {
    throw new Error("INVALID_NAME");
  }

  return { displayName: name };
}
```

**Limits:** the test does not by itself address lone surrogates (TextEncoder/Buffer conversions may replace malformed UTF-16), Unicode grapheme count, trimming/normalization policy, concurrency/authz. This is an explicit allowlist demo, not a general validator.

### 30.2. Test extra fields and object types

```js
import assert from "node:assert/strict";

const good = parseDisplayNamePatch({
  displayName: "O'Connor & Nguyễn",
});
assert.equal(good.displayName, "O'Connor & Nguyễn");

for (const bad of [
  null,
  [],
  { displayName: ["Alice"] },
  { displayName: { nested: "Alice" } },
  { displayName: "Alice", role: "admin" },
  { displayName: "" },
]) {
  assert.throws(() => parseDisplayNamePatch(bad));
}
```

Add an E2E test confirming that a request containing `role` is rejected/does not update `role` in the DB, rather than testing only the validator return value.

### 30.3. Query duplicates must be tested before information is lost

Example with built-in `URLSearchParams` for URL queries:

```js
import assert from "node:assert/strict";

const params = new URLSearchParams(
  "scope=own&scope=all"
);

if (params.getAll("scope").length !== 2) {
  throw new Error("TEST_SETUP_FAILED");
}

// Route security policy: require exactly one value.
function oneParam(params, key) {
  const values = params.getAll(key);
  if (values.length !== 1) {
    throw new Error("INVALID_PARAMETER_COUNT");
  }
  return values[0];
}

assert.throws(() => oneParam(params, "scope"));
```

This is a **parser demonstration**, not proof that `req.query` in every Express/Fastify version uses the same semantics. Test against the actual route/config and gateway.

### 30.4. Query parser nested keys

Fixtures:

```text
?filter=name
?filter[]=name
?filter[name]=Alice
?filter=name&filter=other
?filter=%7Bname%7D
```

Expected behavior depends on the route contract, but **never** pass a raw object/array as a NoSQL query. If the route only requires a string `filter` in an allowlist, reject structures and unknown values.

## 31. Testing typed DTOs and coercion

### 31.1. Exact types matter for security fields

A `limit` is a bounded integer, an `isAdmin` is a server-managed flag, and a `tenantId` is an opaque ID. A parser/model binder may coerce values:

| Field | Input | Risk to avoid |
|---|---|---|
| `limit` | String `"10"` | Silent conversion if contract requires number |
| `limit` | `10.5` or huge number | Rounding/overflow |
| `enabled` | String `"false"` | Truthiness differing from intended false |
| `userId` | Object/array instead of string | Type confusion |
| `role` | Client-added field | Mass assignment |
| `createdAt` | Locale-specific date string | Timezone ambiguity |
| `amount` | Decimal number | Precision/rounding rules |
| `displayName` | Unicode escapes | Scalar validity and round-trip |

### 31.2. Do not use truthiness to parse booleans

```python
# Wrong if receiving string "false":
assert bool("false") is True
```

A typed schema may permit certain conversions, but must test the **exact lexical values** accepted and how they map. When a field is security-sensitive, prefer an explicit boolean representation.

### 31.3. Type coercion and inheritance in Python

```python
assert isinstance(True, int) is True
assert type(True) is not int
```

If a validator requires an integer excluding booleans, `isinstance(x, int)` is insufficient. The lesson is that **framework model binding and manual validation must align semantically**, not that every runtime is inherently broken.

### 31.4. JSON numeric precision

In JavaScript numbers, integers have a safe integer limit. For payment/account IDs, specify string/decimal/bigint representations in the wire protocol. A route must not parse an overly large number into a different account ID due to rounding.

### 31.5. Expected rejection tests are not abuse testing

Use small/bounded test values to test shape/overflow; there is no need to generate gigabytes of JSON. If DoS/stack-depth testing is needed, run it in a sandbox with memory/time caps and approved scope.


## 32. Anti-patterns when trusting framework default parsers

### 32.1. “The JSON parser ran, so there is no SQL injection”

False. The JSON parser only creates strings/objects. If data is concatenated into SQL source, injection can still occur. Use prepared statements and allowlists for dynamic query structures.

### 32.2. “Valid JSON means every field is allowed to be updated”

False. `{"isAdmin":true}` is valid JSON; a public profile update must not accept this field. Use a dedicated DTO, explicit mapping, reject/ignore unknown fields per policy, and object/action authorization.

### 32.3. “If the UI doesn't send `role`, the backend won't receive it”

False. Clients can craft arbitrary HTTP requests. Validate server-side editable fields; never bind raw bodies onto full domain entities.

### 32.4. “Duplicate query keys always take the first value”

Not true across all parsers/versions. One layer may use first, another last or array. Define a singleton rule and test gateway/backend consistency.

### 32.5. “Encoded path delimiters are already decoded properly by the gateway”

The backend does not necessarily use the same canonical representation. Test route/percent-decoding from ingress→framework→resource lookup; authorize on the server-loaded object itself.

### 32.6. “400 on malformed JSON proves SQL/HTML sinks are safe”

False. The input never reached the sink. Distinguish parser rejection PASS from downstream sink **not exercised**.

### 32.7. “Default body limits suffice for every route”

Never guess. Verify raw body bytes, JSON depth, form field count, multipart part/file quotas, and cleanup on the deployed version.

### 32.8. “Schema validation automatically confirms the user has permission”

False. Type/shape is not permission. Authenticated actor, tenant, owner, and operation authorization must be checked separately.

### 32.9. “Nested query parsing is always better”

It increases expressiveness and can add object-type ambiguity. Enable it only if business logic requires it; reject unknown keys, and check depth/field quotas and library versions.

### 32.10. “Framework autoescape protects JavaScript and every URL”

No. HTML text/attributes, inline JS, CSS, and full URLs have different grammars. Use context-specific encoders/serializers and URL scheme/host validation.

### 32.11. “YAML safe loader is a complete sandbox”

It reduces arbitrary object construction, yet does not block all alias/resource exhaustion, duplicate keys, or business authorization bugs.

### 32.12. “XML parsers never use the network”

Some XML features support external DTDs/entities, XSLT/schema imports, or XInclude. Deny external resolution when unnecessary, and check runtime policy and egress.

### 32.13. “File upload parser automatically prevents path traversal”

Filename is client-controlled metadata. Use server-generated object IDs, size quotas, content validation, path isolation, and authz.

### 32.14. “Content-Type/Host/X-Forwarded-Host are trusted information”

These are client-controlled fields unless governed by a trusted gateway rewrite/validation policy. Never use raw Host/Forwarded to generate password resets/OAuth callbacks.

### 32.15. “Just ASCII-strip Unicode after normalizing to be safe”

False. Vietnamese names, emoji, and combining marks can be valid. Use strict decoding, field-specific canonicalization, and safe sink APIs; do not corrupt data.

### 32.16. “Parser errors must log the full request for debugging”

This can expose tokens, cookies, PII, or signed URLs. Log error category, route, request ID, and bounded/redacted metadata; use restricted forensics when needed.

### 32.17. “Passing tests on one version suffices across upgrades”

No. Adapter/framework/parser/ORM/sanitizer upgrades can change defaults. Golden integration tests, parser output diffs, and canary rollouts must be re-run.

### 32.18. “Prototype pollution is a bug in every object parser”

No. It depends on nested parse/merge implementation and package version. Review actual code paths and dependency vulnerabilities rather than inferring exploitation from a property name.

### 32.19. “Banning quotes, ampersands, and brackets prevents injection”

No. Legitimate data contains punctuation. Preserve business values and use DB binding, separate argv, HTML text APIs, and URL component serializers.

### 32.20. “The parser already stored the data, so DB data is trusted”

False. Stored data can cause XSS in an admin view or command/template injection in a background worker. Every downstream sink needs its own controls.

### 32.21. “A JSON parser blocks prompt injection”

No. Parsed document/tool response content is data without system/developer authority. LLM tool actions must be server-authorized, typed, and constrained.

## 33. Self-assessment exercises with answers

### Exercise A — Duplicate JSON keys

```json
{"scope":"own","scope":"all"}
```

**Answer:** If `scope` is a singleton security-sensitive field, there must be a consistent policy rejecting/handling duplicates. Authorization must rely on a server-trusted principal and resource permissions, not just first/last selection.

### Exercise B — Form submits extra privilege

Form body contains `displayName=Alice&role=admin`, while UI shows only displayName.

**Answer:** UI fields are not a security boundary. The parser may read `role`; the update controller must accept only editable fields, authz must verify permissions, and `role` must not change.

### Exercise C — Valid apostrophe in JSON string

`"O'Connor"` parses properly but SQL reports a syntax error.

**Answer:** The bug is in SQL source concatenation. Use prepared statements and keep the apostrophe inside the bound value.

### Exercise D — JSON root array

Body `[]` is syntactically valid, but the route requires an object DTO.

**Answer:** Parser succeeds, schema validator must reject the invalid shape; produce no side effects.

### Exercise E — Very large identifier number

User ID in a JSON number is rounded in JavaScript.

**Answer:** Numeric precision/identity integrity risk. Use string/decimal/bounded integer representations per contract and test cross-language round-trips.

### Exercise F — Boolean string in Python

`bool("false")` returns true.

**Answer:** Do not use truthiness to parse string booleans. Use a schema parser with exact accepted tokens or explicit conversion; prefer native JSON booleans where appropriate.

### Exercise G — Malformed JSON returns 400

A tester concludes there is no SQL injection because malformed requests are rejected.

**Answer:** Only parser error handling was tested. Valid JSON containing delimiters is needed to reach the SQL binding boundary.

### Exercise H — XML with external DTD

The parser is allowed to load external resources from untrusted XML.

**Answer:** Needs XXE/SSRF hardening: deny DOCTYPE/external entities when unnecessary, deny-by-default resolver, quotas, and egress tests.

### Exercise I — YAML arbitrary type tag

User YAML triggers instantiation of a custom application object.

**Answer:** Do not use an unsafe object loader; use safe loader + type/field schema + resource limits. Do not assign arbitrary config keys.

### Exercise J — Encoded slash across two layers

Ingress sees an encoded slash, while backend decodes it into a different path segment.

**Answer:** Parser differential requiring integration tests. Validate canonical ID and enforce object authorization; do not assume path traversal solely from decoding.

### Exercise K — Fake forwarded host

Client sends `X-Forwarded-Host`, and the app uses it as the reset link origin.

**Answer:** Trusted proxy/host configuration must be enforced; use a fixed approved origin or allowlist, not the raw header.

### Exercise L — Multipart filename with slash

Upload metadata `filename="../draft.pdf"`.

**Answer:** Do not use raw filename as storage path. Store using a server-generated object ID, enforce size/part limits, authz, and escape filename on output.

### Exercise M — Spring `@Valid` and raw map

Controller has DTO validation on route A, while route B updates directly from an untyped map.

**Answer:** Route B bypasses the validation boundary. Standardize typed DTOs across all write routes and test business side effects.

### Exercise N — Raw HTML output helper

Application calls `Html.Raw`/`raw`/`mark_safe` on a parsed JSON string.

**Answer:** A JSON parser does not solve XSS. Use autoescape/text APIs; rich HTML must pass through a context-appropriate sanitizer.

### Exercise O — Query parser changes after upgrade

`filter[name]=Alice` changes from a literal key into an object.

**Answer:** Schema/shape regression. Do not merge raw queries into DB filters; test parser settings before deploy and roll back if contract breaks.

### Exercise P — Webhook HMAC from reserialized JSON

Provider signs raw bytes, yet the service parses and reserializes before verification.

**Answer:** Wrong signing representation. Verify per provider protocol on raw bytes before transforms; enforce body limits and no premature side effects.

### Exercise Q — Aborted multipart upload

The parser leaves temporary files after the client disconnects.

**Answer:** Resource cleanup bug. Add tests for streaming cancellations, disk quotas, temp file lifecycle, and idempotent cleanup.

### Exercise R — Unusual nested object key

User body has key `__proto__` or `constructor`, and the app deep-merges into config.

**Answer:** Potential prototype pollution depending on parser/merge code. Reject unknown keys, avoid merging into sensitive config, update dependencies, and test in an isolated harness.

### Exercise S — HTML-looking string in display name

`"<script>"` is part of lesson documentation.

**Answer:** If the field is plaintext, the text is preserved and HTML-escaped at the output sink, not stripped. A JSON parser does not prevent a DOM `innerHTML` bug.

### Exercise T — Properly typed `tenantId`

Client sends `tenantId` as a string and the backend queries by it.

**Answer:** Correct type does not grant authority. Tenant identity must come from authenticated server context or object permission checks.

### Exercise U — Query duplicates become array

`userId=a&userId=b` makes the parser return an array, and the controller coerces it to a string.

**Answer:** Reject duplicates/wrong types per contract; do not rely on `String(array)` to sanitize.

### Exercise V — Parser logs raw credentials

A JSON parse error logs the raw body containing a token.

**Answer:** Secret exposure. Use structured/redacted logging, access controls, retention, and restricted evidence when needed.

### Exercise W — CSP blocks script

View uses a raw HTML sink, while CSP blocks event handlers.

**Answer:** Output injection still exists. Test DOM structure and fix the sink; CSP is only defense-in-depth.

### Exercise X — JSON-only endpoint receives XML

Route returns 415 for XML.

**Answer:** Proper behavior if the contract accepts only JSON. Do not fall back to XML/YAML to “be helpful” against policy.


## 34. Code review checklist: Framework default parser

### Inventory and versions

- [ ] Identify framework, web server/adapter, body/query/form parsers, and versions from the real project/runtime.
- [ ] Identify which parser is active on each route/method/Content-Type.
- [ ] Document middleware/plugin order, custom parser hooks, and model binder configuration.
- [ ] Never assert “safe by default” without integration tests and version references.
- [ ] Maintain a plan to check breaking changes and security fixes when upgrading parsers/frameworks/dependencies.
- [ ] WAF/proxy/gateway and backend share a consistent canonical request contract.

### Content-Type, encoding, and limits

- [ ] Supported media types are allowlisted per route.
- [ ] Unsupported types are rejected without falling back to another parser.
- [ ] Charset/UTF-8 decoding behavior is defined; invalid bytes are handled per field protocol.
- [ ] Signed webhook/credential raw representations are not rewritten before verification.
- [ ] Body byte quotas apply before parsing/large allocations.
- [ ] JSON depth, form field count, nested object depth, and multipart part/file limits are configured.
- [ ] Interrupted/failed uploads clean up properly, avoiding orphaned temp files/disk fill.
- [ ] Do not log raw bodies, query secrets, or file contents on parse errors.
- [ ] Parser error mapping clearly returns 400/413/415/422 per contract without internal stack traces.

### JSON/form/query semantics

- [ ] Root types (object/array/null) are validated per API schema.
- [ ] Unknown fields and privileged keys (`role`, `isAdmin`, `ownerId`, `tenantId`) cannot be mass-assigned.
- [ ] Single-valued keys have a duplicate policy; all layers agree on first/last/list/reject.
- [ ] Nested form/query syntax is enabled only when needed and has depth/key allowlists.
- [ ] Type coercion (boolean, number, date, enum, array) is tested against exact lexical semantics.
- [ ] JSON numeric precision, overflow, and non-integer IDs are controlled.
- [ ] Unicode scalar validity/normalization is handled per field without ASCII-stripping valid data.
- [ ] Dangerous property names are not deep-merged into server security config; parser dependencies are kept up to date.
- [ ] DTOs include only editable fields; routes do not treat raw maps/bodies as domain entities.

### Routes, headers, cookies, files

- [ ] Encoded slashes/dot segments/backslashes/path normalization are tested from ingress→router.
- [ ] Resource ID grammar and object authorization apply to the representation used in lookup.
- [ ] Never use raw client filenames as filesystem paths.
- [ ] Multipart MIME, content, size, and storage permissions are all controlled.
- [ ] Trusted proxy settings trust only headers controlled by ingress.
- [ ] Host/forwarded metadata does not become password-reset/redirect origins.
- [ ] Duplicate/malformed HTTP headers and request framing are rejected consistently.
- [ ] Session cookies are verified/rotated, not relying on plaintext cookie IDs.
- [ ] Cookie-based state-changing endpoints have a CSRF strategy matching the threat model.
- [ ] Headers/logs do not concatenate raw control characters from users.

### XML/YAML and object construction

- [ ] XML parser does not read external DTDs/entities unless needed.
- [ ] XInclude/XSLT/XSD/schema imports have their own external resource policy.
- [ ] XML/YAML parsers have size/depth/alias/resource limits.
- [ ] YAML uses a safe loader and strict schema for untrusted content.
- [ ] Polymorphic object deserialization/unknown type tags are allowlisted/rejected.
- [ ] Parser regression tests include file/network mocks to verify no unintended I/O.

### Authorization and downstream injection

- [ ] Authenticated principal, tenant, and resource owner come from trusted server context.
- [ ] Controller/action-level authorization does not rely solely on typed validation.
- [ ] SQL/NoSQL query structures are fixed and values bound; dynamic identifiers use allowlists only.
- [ ] OS process invocations use fixed executable/argv without shell concatenation.
- [ ] LDAP filters/XPath expressions use context-appropriate SDK escaping/variable binding.
- [ ] Template sources are app-controlled; user text is bound values only.
- [ ] HTML text/attributes/JS/CSS/URL outputs use context-specific serialization.
- [ ] Rich HTML sanitizes allowlisted tags/attrs/schemes; CSP/Trusted Types are supplemental only.
- [ ] Prompt/tool workflows preserve role hierarchy and server-side tool authorization.
- [ ] Never use parser PASS as proof of “no injection at any sink”.

### Testing and operations

- [ ] Golden corpus exists for JSON/form/query/route/multipart/parser errors.
- [ ] Both unit tests and framework integration tests run against the actual adapter/version.
- [ ] Valid input cases include positive assertions reaching expected sinks.
- [ ] Invalid inputs produce no DB/queue/file/process/network side effects.
- [ ] Duplicate sensitive fields, unknown fields, type confusion, and coercion are tested.
- [ ] Unicode/delimiters and nested objects are tested within quotas.
- [ ] Parser differentials are tested across gateway/proxy/backend where relevant.
- [ ] E2E authz tests run on test tenants/roles without touching real data.
- [ ] Tests verify proper HTTP response Content-Type, output encoding, and download security.
- [ ] Framework/adapter/library upgrade tests re-run the same corpus, saving diffs and rollback paths.
- [ ] Logging/monitoring tracks parse rejections, 4xx rates, dropped events, and quota exhaustion without leaking secrets.
- [ ] Security test artifacts have owners, retention, redaction, and CI gating.
- [ ] Never claim real tests ran simply because documentation has illustrative code.

## 35. Safe rollout workflow in existing systems

### Phase 1 — Map parsers per route

1. Inventory web frameworks, adapters, body parsers, and middleware order.
2. Map routes to accepted Content-Type/charset.
3. List actual JSON/form/query/route/multipart parser outputs.
4. Distinguish framework defaults from custom overrides.
5. Flag routes using direct object binding to entities or raw parsing.
6. Prioritize web-facing write routes, privileged actions, external webhooks, and file uploads.

### Phase 2 — Lock down input contracts

1. Define schemas for JSON/body/query/form fields.
2. Single vs multi-value policy per parameter.
3. Strict typing/coercion and unknown-fields policy.
4. Field normalization, size/depth/field limits.
5. Server-controlled editable fields vs read-only/security fields.
6. Error responses and log redaction.
7. Version policy for Unicode/JSON/XML/YAML parser changes.

### Phase 3 — Separate schema validation from authorization

1. Parse data according to allowed media type.
2. Validate types/shape via typed DTOs.
3. Canonicalize fields with explicit contracts; validate the representation actually used.
4. Authenticate actor via trusted session/token.
5. Load resource ID via server-managed mapping.
6. Authorize operation/tenant/owner.
7. Only then perform DB/file/queue/process actions.

Never let a parser/middleware trigger side effects before permissions are verified, unless it is an explicitly bounded operation such as authentication/verification with resource quotas.

### Phase 4 — Hardening high-risk parser features

- Disable XML DTD/external entities when unnecessary.
- Select a YAML safe loader.
- Restrict polymorphic class/type metadata.
- Limit multipart file/part counts and enforce cleanup.
- Forbid dynamic object merges into app config from raw parsed input.
- Enforce body/depth/parameter limits at both gateway and application.
- Clarify trust proxy, host origin, and request framing policies.
- Enforce rates, timeouts, and monitoring for malformed/oversized requests.

### Phase 5 — Inspect sinks

- DB: value binding, dynamic structure allowlist, tenant predicates.
- NoSQL: server-determined query operators/field paths.
- Process: fixed executable/argv, option grammar, sandbox.
- Template: fixed source, values through context-appropriate engine autoescape.
- DOM: text-safe APIs, no raw HTML escape hatch for plaintext.
- File/URL: ID/host/scheme policy and authorization.
- AI/tool: untrusted content cannot escalate to tool authority.

### Phase 6 — Run regression suite and deploy

1. Unit parser/schema tests.
2. Integration tests on actual runtime/gateway.
3. Browser E2E for stored/DOM output.
4. Tenant/resource authorization tests.
5. Fault/error cases with no side effects.
6. Canary deploy and diff golden parser outputs.
7. Monitor error rates, memory usage, and parser rejection spikes.
8. Roll back if actual semantics violate the contract.

### Phase 7 — Maintenance and observability

- Record parser/framework/adapter versions in change reviews.
- Monitor malformed/unsupported Content-Type attempts as aggregate metrics.
- Track quota-exceeded errors, multipart cleanup, latency, and memory usage.
- Audit unknown/duplicate field rejections by threshold while avoiding logging raw secrets.
- Triage parser differential findings with security/platform/app owners.
- Update the regression corpus whenever a bug is found.
- Maintain strong typing/field allowlists and source-to-sink checks even after framework patches.

## 36. Monitoring: measure parser policy reliability, not just HTTP 4xx

### 36.1. Meaningful metrics

| Illustrative metric | Meaning |
|---|---|
| `http_unsupported_media_type_total` | Requests with out-of-contract Content-Type |
| `body_parse_errors_total` | Malformed JSON/form/XML requests |
| `body_limit_rejections_total` | Blocked by body/quota limits |
| `unknown_field_rejections_total` | Unknown fields per DTO policy |
| `duplicate_param_rejections_total` | Duplicate singleton keys |
| `multipart_cleanup_failures_total` | Temp file/resource lifecycle issues |
| `parser_ingest_latency_seconds` | Time spent in the parser stage |
| `parser_schema_validation_failures_total` | Wrong type/shape/range |
| `gateway_backend_parse_mismatch_total` | Synthetic/comparison tests detecting parser drift |
| `parser_regression_last_pass` | Whether latest golden tests PASSED |

These metric names are **illustrative** and do not exist automatically in every framework. Do not put raw bodies/URLs/PII into metric labels.

### 36.2. Questions to answer during a spike

- Is an old client sending the wrong media type, or is there probing traffic?
- Did a deployment change framework parser options?
- Did a WAF/gateway change cause valid requests to be rejected?
- Did valid input lose Unicode/quotes after an upgrade?
- Are resource quotas being hit by legitimate or abusive traffic?
- Is error logging accidentally recording raw credentials?
- Is the parser health sensor reporting data, or did metric series disappear?

**Do not attribute attack intent from a single malformed request.** Triage using context, source provenance, and business behavior.

### 36.3. Alerting and defense in depth

An application may need alerts on unusual spikes in:

- Repeated oversized multipart uploads.
- High volume of duplicate security-sensitive keys.
- Denied XML external resource attempts.
- Widespread JSON parser errors immediately after deploy.
- Parser latency/memory spikes or degraded sensor health.

However, alerts **do not replace parser/schema controls** and never justify continuing to bind raw objects onto privileged fields.

## Summary

**A framework default parser is a starting point, not a complete security boundary.** It converts HTTP bytes/query/form/multipart/JSON/XML/YAML into structures or values, but it does not decide which fields a user may edit, which resources they may access, or whether data is safe at SQL/HTML/shell/template sinks.

The core focus is **explicit contracts at every boundary**: choose the right Content-Type/charset, enforce body/depth/parts limits early, align duplicate-key and percent-decoding behavior, validate typed DTOs/unknown fields, canonicalize per field, authorize via server-trusted context, and then use **safe sink APIs**. XML must be hardened against external resource loading; YAML requires a safe loader and resource limits; multipart filenames must never become server filesystem paths; signed raw bytes must follow the provider protocol.

Defaults vary by framework, adapter, middleware, library, and version. Never rely on a generic defaults table to conclude safety. **Golden integration tests on the deploy stack**, parser differential tests across the gateway, case studies, monitoring, and upgrade regressions are how you verify the application actually does what was designed.
