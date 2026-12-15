# JSON string limits — bounding JSON strings by proper layer, unit, and trust boundary

> **Chapter:** APIs and JSON  
> **Lesson:** JSON string limits  
> **Scope:** Application Security — Injection Prevention  
> **Focus:** Bounding string lengths inside JSON **before data overloads the system or enters another interpreter**, rather than equating an HTTP body byte cap with per-field post-parse limits.

## Learning objectives

After this lesson, you will be able to:

1. Distinguish **HTTP request body size**, **JSON parser limits**, **per-field string length**, **nested data limits**, and **downstream resource limits**.
2. Explain the differences between **UTF-8 bytes, UTF-16 code units, Unicode code points, and grapheme clusters**; specify policy units before implementation.
3. Design API schemas with `maxLength`, `minLength`, string types, field allowlists, array/object nesting bounds, and aggregate cost caps.
4. Apply a policy of **validating after proper decoding/canonicalization**, while rejecting oversized bodies as early as possible.
5. Handle JSON strings containing `\uXXXX`, surrogate pairs, control characters, Unicode normalization, nulls, empty strings, and duplicate keys.
6. Enforce limits at gateway/HTTP, decoder, business validation, database, logging, and sinks such as SQL, HTML, shell, LDAP, templates, or AI prompts.
7. Write defensive examples in **Node.js/Express/Ajv, Python/FastAPI/Pydantic, Java/Jackson, Go net/http, and ASP.NET Core**.
8. Design **negative tests, Unicode boundary tests, and bounded fuzz/property-based tests**, measure memory/latency, and confirm limit errors do not cause data leaks or DoS.
9. Recognize situations where string limits **are insufficient to prevent injection** and choose appropriate context-aware defenses.

## 1. What are JSON string limits?

In an API accepting JSON, a **string limit** is a constraint on the size or length of an accepted or processed string value. It is usually attached to a specific field.

Example:

```json
{
  "displayName": "Lan",
  "note": "November payment",
  "externalReference": "invoice-481"
}
```

An illustrative API contract:

| Field | Type | Minimum length | Maximum length | Usage |
| --- | --- | --- | --- | --- |
| `displayName` | String | 1 | 80 Unicode code points | Display |
| `note` | String | 0 | 2,000 Unicode code points | Notes |
| `externalReference` | String | 1 | 64 ASCII characters | Reference identifier |
| `searchTerm` | String | 0 | 100 Unicode code points | Literal search |
| `accessCode` | String | Per business rules | Per business rules | Security-sensitive data |

**Do not set a single blanket limit of 255 on all strings** and consider the problem solved. Each field has its own purpose, alphabet, risk profile, and usage context.

For APIs, string limits are typically enforced **across multiple layers**: request decoder, JSON parser, schema validator, business logic, storage, and downstream systems.

## 2. Why is this an Application Security topic?

Overlong or malformed strings can cause:

- **Denial of Service:** Consuming excessive CPU, RAM, bandwidth, DB storage, regex backtracking, or log volume.
- **Excessive allocation:** JSON parsers allocating large objects/strings, copying, or normalizing repeatedly.
- **Amplification:** One string multiplied across many logs, search indexes, notifications, or jobs.
- **Downstream sink injection:** JSON-valid data concatenated into SQL, shell, HTML, templates, logs, or prompts.
- **Truncation causing logic bugs:** An overlong string truncated inconsistently across application, database, and partner systems.
- **Indirect authorization bypass:** IDs, tenant keys, permission labels, or signed material normalized/truncated inconsistently and miscompared.
- **Sensitive data exposure:** Inputs holding tokens/PII inadvertently written verbatim into errors/logs on validation failure.

**Length limits are only an input boundary layer.** They do not turn untrusted strings into safe SQL, safe HTML, or authorized shell commands.

## 3. Lifecycle of a JSON string

```mermaid
flowchart TD
    A[HTTP request bytes] --> B[Gateway/server body cap]
    B --> C[Decompression if supported]
    C --> D[JSON decoder + parse constraints]
    D --> E[Field schema + type checks]
    E --> F[Normalization if required by business]
    F --> G[Validate normalized value]
    G --> H[Authorization + business logic]
    H --> I[Safe downstream API / parameter binding]
    I --> J[DB / search / HTML / logs / AI / queue]
    K[Total resource quota] --> B
    K --> D
    K --> H
```

Note that a system may normalize **before** applying the final schema. The diagram clearly separates parser and business layers: **if any transformation alters a value, re-check relevant limits afterward**.

General rules:

1. Block oversized bytes **before** allocating or parsing heavy resources.
2. Parsers should constrain tokens, nesting, and large collections wherever risks exist.
3. Bound values after JSON decoding and canonicalization.
4. Tie per-field policies to intended usage.
5. Apply dedicated defenses before every new interpreter/sink.

## 4. Never confuse request body limits with field `maxLength`

Example body:

```json
{
  "name": "Lan",
  "note": "Content",
  "tags": ["a", "b", "c"]
}
```

Distinct constraints:

| Constraint | What does it measure? | Example |
| --- | --- | --- |
| `Content-Length` | Declared request body byte count | Transport metadata, not proof of actual payload |
| HTTP body cap | Actual bytes read at the boundary | Max 32 KiB |
| Decompressed body cap | Bytes after decompressing request if allowed | Max 32 KiB |
| Parser max string | Token/string per parser limits | Max a few KiB per token |
| JSON Schema `maxLength` | String length in validator standard units | `name ≤ 80` code points |
| JSON depth | Object/array nesting depth | Max 16 levels |
| Array item count | Number of elements | Max 20 tags |
| Object property count | Number of keys | Max 12 fields |
| Downstream cap | Capacity/cost of the sink | DB column/index, logs, search |
| Per-request work budget | Total operations/copies/lookups | Bounded operations |

A body under 32 KiB can still carry a **single 30 KiB field** violating `name`'s policy. Conversely, small individual fields repeated across thousands of keys or array items can still overload the system if totals are unbounded.

**Never use one single number to replace all limits.**

## 5. Length units are not the same

Unicode strings have multiple notions of length:

- **UTF-8 bytes:** Size when encoded for transmission/storage as UTF-8.
- **UTF-16 code units:** The unit used by JavaScript `string.length` and `.NET string.Length`.
- **Unicode code points:** Unicode scalar/code point counts targeted by many schema validators.
- **Grapheme clusters:** User-perceived visual characters, which may span multiple code points.

Illustrative examples:

| String | UTF-8 bytes | UTF-16 units | Code points | Typical grapheme clusters |
| --- | ---: | ---: | ---: | ---: |
| `A` | 1 | 1 | 1 | 1 |
| `é` (U+00E9) | 2 | 1 | 1 | 1 |
| `e◌́` (e + U+0301) | 3 | 2 | 2 | 1 |
| `😀` | 4 | 2 | 1 | 1 |
| `🇻🇳` | 8 | 4 | 2 | 1 |

Grapheme cluster counts can depend on Unicode segmentation versions. This table uses standard examples rather than claiming every runtime renders identically.

**Rule:** In API contracts write **"at most 80 Unicode code points"** or **"at most 256 UTF-8 bytes"**, not merely "80 characters" when units affect correctness.

## 6. JSON escaping alters wire length

JSON has escape sequences such as `\"`, `\\`, `\n`, `\t`, and `\uXXXX`.

Example JSON source:

```json
{
  "letter": "\u0061",
  "emoji": "\uD83D\uDE00",
  "line": "a\nb"
}
```

After JSON decoding:

- `letter` has value `a` (one code point).
- `emoji` has value `😀` (one Unicode code point, two UTF-16 units).
- `line` contains an **actual newline character** between `a` and `b` (three code points).

Source text length (including backslashes, quotes, and escape sequences) differs from decoded string length.

**Checking HTTP byte size and checking decoded values are two separate checks.** Schema validators evaluate the post-parse string value, not counting raw `\u0061` as six business characters.

### Unicode escapes are not a security "filter"

An input containing `\u003c` becomes `<` after parsing. If that field enters HTML via string concatenation, XSS can still happen. JSON escaping protects JSON syntax only, not HTML/SQL/LDAP/command syntax at downstream sinks.

## 7. What does JSON Schema `maxLength` measure?

In JSON Schema, `maxLength`/`minLength` constrain **string values**. Length is defined in Unicode code points, not UTF-8 bytes or grapheme clusters.

Example:

```json
{
  "type": "string",
  "minLength": 1,
  "maxLength": 80
}
```

Still, verify whether your actual **validator implementation/version** follows this specification, especially for surrogate pairs and Unicode edge cases.

- `maxLength` does not bound the **entire HTTP body**.
- `maxLength` does not independently bound bytes written to a UTF-8 database.
- `maxLength` does not forbid CR/LF, HTML, SQL quotes, or template syntax.
- `maxLength` does not verify the sender's permissions.
- `maxLength` does not make regular expressions run in linear time.

**If downstream systems impose byte or UTF-16 unit caps, enforce an additional check in that exact unit.**

## 8. Length-counting examples across languages

### JavaScript/TypeScript

```javascript
const value = "😀";

console.log(value.length);                   // 2 UTF-16 units
console.log(Array.from(value).length);      // 1 code point
console.log(Buffer.byteLength(value, "utf8")); // 4 UTF-8 bytes (Node)
```

`Array.from(value)` counts code points via the string iterator, though it allocates an array; for larger strings, iterate with a loop or dedicated checker after **body caps** are applied.

### Python

```python
value = "😀"
assert len(value) == 1                   # Unicode code point
assert len(value.encode("utf-8")) == 4   # UTF-8 bytes
```

### Go

```go
value := "😀"
fmt.Println(len(value))                       // 4 UTF-8 bytes
fmt.Println(utf8.RuneCountInString(value))    // 1 code point
```

In Go, import `fmt` and `unicode/utf8`.

### Java and .NET

Java's `String.length()` and .NET's `string.Length` count **UTF-16 code units**, not automatically Unicode code points. Java provides `codePointCount`, and .NET provides `EnumerateRunes()` or version-appropriate Unicode APIs.

**When enforcing the same JSON Schema across multiple services, test identical Unicode fixtures so Service A does not accept what Service B truncates or rejects.**

## 9. Grapheme clusters and UI length do not replace server validation

A display name may include emoji sequences or accented letters spanning multiple code points while users perceive them as single characters.

A UI counting grapheme clusters can provide good UX:

```javascript
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

const graphemes = [...segmenter.segment("e\u0301")];
console.log(graphemes.length); // Typically 1 grapheme
```

Yet the server schema may enforce `maxLength` in code points, and the database may cap bytes. These are **three distinct contracts**.

A clean design enforces:

1. **UI hint:** tells the user an approximate visible character count.
2. **API schema:** max N code points on the normalized value.
3. **Storage constraint:** max M bytes after UTF-8 encoding.
4. **Security limits:** total body bytes and collection counts.

**Client-side `maxlength` never replaces server-side checks.** Browsers, scripts, or API tools can send requests directly.

## 10. Unicode normalization must sit in the right order

Some visually identical strings have multiple Unicode representations:

```text
é      = U+00E9
e + ◌́ = U+0065 U+0301
```

If business logic treats both representations as equivalent, choose `NFC` normalization or an explicit policy.

```javascript
const original = "e\u0301";
const normalized = original.normalize("NFC");

console.log(Array.from(original).length);   // 2
console.log(Array.from(normalized).length); // 1
```

**Establish an explicit policy:**

1. Reject oversized requests before the parser.
2. Accept only proper string types.
3. Normalize per business rules (never normalize every field blindly).
4. Check **length after normalization**.
5. Check grammar, allowlists, uniqueness, and authorization on the chosen representation.
6. Store and query consistently using that representation.

For secrets/passwords, digital signatures, tokens, or opaque IDs, arbitrary normalization can **alter the value under verification** and break security. Never apply display-name rules to tokens or credentials.

## 11. Casefold, trim, and transformations that change length

Beyond Unicode normalization, an application may:

- `trim()` leading/trailing whitespace.
- Lowercase/casefold per Unicode.
- Normalize newlines or line endings.
- Decode URL/HTML entities.
- Prepend/append prefixes or suffixes.
- Slugify text.
- Replace invalid characters.

Some transformations increase or decrease code-point or byte counts. For example, Unicode casefolding certain characters expands into more code points than the original.

**Never validate solely before transformation and assume the output still satisfies bounds.** If the field enters a DB/index with a tighter limit, validate the **final output**.

At the same time, avoid looping **arbitrary decode/normalize passes** until "nothing changes": that invites ambiguity and input amplification. Every API needs one deterministic, versioned, tested canonicalization pipeline.

### Suggested order

```text
HTTP byte cap → JSON decoding
             → type check
             → business normalization (if applicable)
             → length + grammar + resource checks
             → authorized business operation
             → safe sink encoding/binding
```

## 12. Why must inputs never be silently truncated?

Anti-pattern:

```javascript
function saveUserId(rawUserId) {
  const shortened = String(rawUserId).slice(0, 32);
  return database.save({ userId: shortened });
}
```

An overlong identifier can be sliced down to collide with another valid ID. Similar issues arise when:

- The database silently truncates strings longer than column limits.
- One service counts UTF-16 units while another counts code points.
- Hashes/signatures are computed over the full input while storing/comparing the truncated form.
- Authentication/authorization compares one form while logs store another.
- A surrogate pair is split mid-character, yielding corrupted text.

**For identifiers, tokens, permissions, transaction codes, lookup keys, and audit data, exceeding the limit must fail—never auto-truncate.**

For free-form display content, products can render a **truncated preview**, while handling the original value per an explicit contract; **truncation for display is never data validation for storage**.

## 13. Which fields require different policies?

| Field category | Suitable unit | Control guidance |
| --- | --- | --- |
| Display name | Code points + byte cap | NFC if policy calls for it, no control chars |
| Username/slug | ASCII grammar + length | Full-match / typed validator |
| Email | Parser + policy length | Avoid overly complex DIY regexes |
| External ID | Fixed grammar/length | Never arbitrarily normalize/truncate |
| Access token | Exact or opaque format | Never log, never alter value |
| Password | Product/algorithm limits | Never arbitrarily trim/normalize |
| Search term | Length + query cost | Search API / binding / sink escaping |
| Note | Code points + bytes | Output encode on display |
| URL | URL parser + length + allowlist | Dedicated SSRF / open-redirect policy |
| Filename | Length + path/header policy | Never use directly as storage path |
| JSON-in-string | Outer string + inner parser limits | Consider removing double encoding |
| Prompt text | Tokens/bytes + trust boundary | Dedicated model/tool policy |
| Regex source | Length + syntax/engine policy | ReDoS timeout/complexity controls |
| Base64 text | Encoded and decoded byte caps | Decode with bounded allocation |

**Never apply the same normalization rule to display names and secret-bearing values.**

## 14. Missing, null, empty string, and whitespace-only

JSON distinguishes:

```json
{}
```

```json
{"displayName": null}
```

```json
{"displayName": ""}
```

```json
{"displayName": "   "}
```

- **Missing:** Field absent.
- **Null:** Field present with value null.
- **Empty string:** String of length 0.
- **Whitespace-only:** Non-zero length string that may violate business rules.

`minLength: 1` rejects empty strings only, **not whitespace-only strings**. `type: "string"` rejects null unless a union schema allows it. `required` checks whether the field exists, without deciding nullability.

Contract example:

```json
{
  "type": "object",
  "required": ["displayName"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    }
  },
  "additionalProperties": false
}
```

If business logic trims or forbids whitespace-only inputs, specify the **validation/canonicalization policy** and test it separately.

## 15. Many short strings inside arrays/objects still need aggregate bounds

Every string may be short while the count is huge:

```json
{
  "tags": ["a", "b", "c", "d"]
}
```

An attacker can send thousands of tags, or an object with deeply nested arrays, causing the system to:

- Iterate huge numbers of elements.
- Create excessive DB rows or search filters.
- Emit massive logs.
- Execute per-value lookups/queries.
- Trigger deep recursion in parsers/serializers.
- Drive up complex validation costs.

Thus JSON Schema also needs:

```json
{
  "type": "object",
  "required": ["tags"],
  "properties": {
    "tags": {
      "type": "array",
      "maxItems": 20,
      "items": {
        "type": "string",
        "minLength": 1,
        "maxLength": 32
      }
    }
  },
  "additionalProperties": false
}
```

Such a schema bounds **each tag** and **the tag count**, yet still does not prevent deep nesting elsewhere or concurrent request floods. Keep **body caps + parser constraints + rate/concurrency limits**.

## 16. Duplicate JSON keys: interpretations are not always consistent

A JSON object may repeat property names:

```json
{
  "role": "viewer",
  "role": "administrator"
}
```

Many JSON parsers permit duplicate keys and pick the last value; others keep the first or reject them. If a gateway/schema validator and backend **interpret differently**, executed data may differ from validated data.

**Never use `maxLength` to resolve duplicate-key ambiguity**. Instead:

1. Define a policy: reject duplicates or guarantee the exact same parser/canonical object is used throughout.
2. Never validate raw JSON and then re-parse it with a second parser having different semantics.
3. Never convert JSON objects directly into permission claims or SQL updates.
4. Enforce field allowlists and reject unknown properties on strict-contract endpoints.
5. Test duplicate keys at the HTTP boundary if in your threat model.

**Once parsed into a map, the object usually loses the fact that a key appeared twice.** Rejecting duplicates requires parser modes/hooks tracking keys or streaming token-level validation.

## 17. Control characters, NUL, and line breaks

JSON strings can express control characters via escape syntax:

```json
{
  "note": "a\nb",
  "label": "user\u0000name",
  "tabbed": "a\tb"
}
```

After parsing, values contain real newlines, tabs, or NUL bytes even though raw JSON text was valid.

**Field-purpose policies:**

- Identifier/slug: forbid control chars, enforce ASCII grammar.
- Display name: decide whether newlines/tabs are allowed; usually not.
- Note/multiline text: may allow `\n`, still requiring line-count/size limits and output encoding.
- Filename: forbid NUL and path separators, and encode headers properly on download.
- Log field: use structured serialization rather than concatenating raw text into log lines.
- Database query: parameter binding; length/control checks do not prevent SQL injection on their own.

**Avoid "generic sanitization" that silently strips invisible characters** if doing so alters meaningful data. Define per-field policies and fail with validation errors where appropriate.

## 18. JSON strings entering other interpreters still need context-aware protection

Example:

```json
{
  "search": "' OR '1'='1",
  "displayName": "<b>Hello</b>",
  "fileName": "../report.txt"
}
```

Even when all values are under 80 code points, they are dangerous **if interpreted as syntax** at another sink.

| Sink | Primary defense | Role of string limits |
| --- | --- | --- |
| SQL | Prepared statements / bind params | Prevents overload, never replaces binding |
| NoSQL | Typed query builders, block operator injection | Stops oversized input, never replaces operator policy |
| OS command | Fixed executable + argv, allowlisted arguments | Never replaces data/command separation |
| LDAP/XPath | Context-safe APIs/encoding | Never replaces escaping/binding |
| HTML/DOM | Output encoding, `textContent` | Never replaces XSS protection |
| URL/redirect | URL parser, allowlisted origins/hosts | Never replaces redirect/SSRF policy |
| Filesystem | Server-generated IDs + private storage | Never replaces path traversal controls |
| Template/expression | Data in value context, never eval untrusted source | Never replaces sandbox/source policy |
| Log | Structured logging | Never replaces log framing |
| Prompt/AI tool | Trust boundary, tool permissions, validation | Never replaces prompt injection controls |

**Conclusion:** Limits mitigate size and cost risks. Preventing injection still requires ensuring **data cannot become privileged statements or syntax**.

## 19. Controlling total cost instead of only one field's length

A request with `name` of just 10 code points can still trigger heavy work if the system:

- Runs backtracking regexes repeatedly.
- Expands one string into thousands of search variants.
- Executes full-text searches with unbounded wildcards.
- Sends values into LLMs with huge context/token budgets.
- Duplicates data across dozens of log events, notifications, or cache entries.
- Extracts references and fires numerous DB or external API queries.
- Spawns many child records from a JSON array.

Conceptual resource budget:

```text
Request budget
  ≥ Parsing + Validation
    + Σ (field transformations)
    + Σ (database/search calls)
    + Σ (notifications/jobs)
```

**String length limits are one input into resource budgeting**, not a guarantee of linear execution time or immunity from abuse.

For each field, ask: "How many times is this string read, copied, normalized, regex-matched, and persisted?" A 500-character value processed 10,000 times can cost more than a 5,000-character value processed once.

## 20. Multi-layer defense architecture for JSON APIs

A practical system includes these layers:

```mermaid
flowchart TD
    A[Internet / API client] --> B[Edge: byte + rate limits]
    B --> C[App: content-type + body cap]
    C --> D[Parser: depth / token constraints]
    D --> E[Schema: type + length + collections]
    E --> F[Defined canonicalization]
    F --> G[Business and storage limits]
    G --> H[Authorization]
    H --> I[Safe downstream operations]
    J[Monitoring + failure metrics] --> B
    J --> E
    J --> I
```

A minimal implementation distinguishes:

1. **Raw/transport bytes:** bounds the actual incoming request.
2. **Decompressed bytes:** if `Content-Encoding` is accepted, caps inflated size.
3. **JSON syntax:** valid parser, nesting, and token budgets.
4. **Business strings:** validates each field per contract unit.
5. **Serialized output:** bounds response size, log size, and export size if data amplifies.
6. **Execution:** rate/concurrency/time budgets, parameterization, and authorization.

**Not every framework ships all six layers out of the box.** Audit your stack's actual features and middleware ordering.

## 21. Content-Type, body caps, and streaming read pitfalls

Before parsing JSON, verify the endpoint accepts the right media type, e.g., `application/json` or `+json` subtypes if supported.

Common mistakes:

- Trusting `Content-Length` as exact truth despite chunked encoding or malformed requests.
- Buffering the entire body into RAM before checking size.
- Setting limits only at the CDN while direct-to-origin routes remain uncapped.
- Capping compressed size without capping inflated size.
- Using a separate body parser on a secondary route and forgetting limits.
- Allowing upload/webhook endpoints to ingest gigantic JSON without dedicated policies.
- Reading the body twice or converting streams into unbounded strings in debug middleware.

**Count actual bytes read**, not just declared headers. When a body exceeds the limit, return HTTP 413 or the contract error and stop processing per framework/proxy behavior.

If gateway, app, and parser enforce different numbers, identify the **effective limit on every request path** rather than assuming outer tiers are always traversed.

## 22. Node.js/Express: body caps and schemas with Ajv

Express + Ajv example for updating a profile. `express.json` parses JSON bodies and caps request size; Ajv validates values against a JSON Schema.

```javascript
import express from "express";
import Ajv from "ajv";

const app = express();

app.use(express.json({
  limit: "16kb",
  strict: true,
  type: "application/json"
}));

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  coerceTypes: false
});

const profileSchema = {
  type: "object",
  additionalProperties: false,
  required: ["displayName"],
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    },
    note: {
      type: "string",
      maxLength: 2000
    }
  }
};

const validateProfile = ajv.compile(profileSchema);

app.post("/api/profile", requireAuthenticatedUser, async (req, res, next) => {
  try {
    const body = req.body;

    // Normalize only properly typed strings; never coerce object/null to string.
    if (!body || typeof body.displayName !== "string") {
      return res.status(422).json({ code: "INVALID_PROFILE" });
    }

    const normalized = {
      ...body,
      displayName: body.displayName.normalize("NFC")
    };

    if (!validateProfile(normalized)) {
      return res.status(422).json({ code: "INVALID_PROFILE" });
    }

    // UTF-8 byte cap is an ADDITIONAL policy beyond maxLength.
    if (Buffer.byteLength(normalized.displayName, "utf8") > 256) {
      return res.status(422).json({ code: "NAME_TOO_LARGE" });
    }

    // If control chars are disallowed in displayName, reject explicitly.
    if (/[\u0000-\u001f\u007f]/u.test(normalized.displayName)) {
      return res.status(422).json({ code: "INVALID_PROFILE" });
    }

    await profileService.updateDisplayName({
      principal: req.auth,
      displayName: normalized.displayName,
      note: normalized.note ?? null
    });

    return res.status(204).end();
  } catch (error) {
    return next(error);
  }
});

// Error handler for body-parser, placed before other default error handlers.
app.use((err, _req, res, next) => {
  if (err?.type === "entity.too.large") {
    return res.status(413).json({ code: "REQUEST_BODY_TOO_LARGE" });
  }
  return next(err);
});
```

**`requireAuthenticatedUser` and `profileService` are illustrative interfaces** that must be backed by real authentication and authorization. Do not deploy this snippet as a full production server without rate limiting, error handling, logging, request cancellation, and gateway limits.

### Key invariants preserved

- `express.json({ limit })` does not replace field-level `maxLength`.
- Ajv does not convert non-strings into strings because `coerceTypes: false`.
- `additionalProperties: false` stops clients from sending arbitrary attributes.
- `removeAdditional: false` keeps the **reject** policy instead of silently stripping out-of-contract data.
- `normalize("NFC")` applies only to **displayName** per policy, never to tokens or IDs.
- Byte cap checks the post-normalization value.
- Error responses never echo raw invalid strings.

**Ajv note:** Under JSON Schema, `maxLength` counts Unicode code points per spec; verify your exact Ajv config and version when testing surrogate pairs, Unicode, and keyword behavior.

## 23. Node.js: when to use `length`, `Array.from`, and `Buffer.byteLength`?

A helper can make units explicit:

```javascript
function countCodePoints(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }

  let count = 0;
  for (const _codePoint of value) {
    count++;
  }
  return count;
}

function withinTextBudget(value, maxCodePoints, maxUtf8Bytes) {
  return typeof value === "string" &&
    countCodePoints(value) <= maxCodePoints &&
    Buffer.byteLength(value, "utf8") <= maxUtf8Bytes;
}

console.log(withinTextBudget("😀", 1, 4)); // true
console.log(withinTextBudget("😀", 1, 3)); // false
```

Still, on an enormous string, even iterating the string burns resources. Therefore **body-parser byte caps must precede field-level length checks**; for non-HTTP pathways, enforce corresponding limits in message consumers and file importers.

### UTF-16 surrogate pairs

JavaScript strings can hold **unpaired surrogates**. If the application needs a strict JSON/Unicode scalar-value policy, reject or handle them per a tested contract rather than assuming every JS string is valid Unicode.

`Buffer.byteLength` may apply replacement behavior for invalid sequences during encoding depending on the runtime; never rely on byte counting alone to prove well-formed Unicode. Test your stack's JSON parser and serializer.

## 24. Node.js: validating nested JSON with schemas

Suppose an API accepts a list of tags:

```json
{
  "displayName": "Lan",
  "tags": ["billing", "finance"]
}
```

Schema:

```javascript
const schema = {
  type: "object",
  required: ["displayName", "tags"],
  additionalProperties: false,
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    },
    tags: {
      type: "array",
      maxItems: 20,
      uniqueItems: true,
      items: {
        type: "string",
        minLength: 1,
        maxLength: 32,
        pattern: "^[a-z0-9_-]+$"
      }
    }
  }
};
```

Here:

- `displayName` permits Unicode text.
- `tags` uses an ASCII token grammar without spaces.
- `maxItems` caps item count.
- `uniqueItems` avoids duplicate JSON values, though it may not catch duplicates arising after normalization/casefolding; if transforming, re-check afterward.
- `additionalProperties: false` restricts field names clients may send.
- HTTP byte caps remain necessary.
- If tags trigger multiple DB queries, enforce work budgets and batching.

**Never use regexes with ambiguous nested quantifiers** to validate long strings; length bounds narrow blast radius but do not fix ReDoS in dangerous patterns.

## 25. Python/FastAPI/Pydantic: validating strings after normalization

In Pydantic v2, use `Field` and `field_validator` per field. Example:

```python
import unicodedata
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, field_validator

app = FastAPI()

class ProfileInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str = Field(min_length=1, max_length=80)
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("display_name", mode="before")
    @classmethod
    def normalize_name(cls, raw):
        if not isinstance(raw, str):
            raise ValueError("Expected a string")
        return unicodedata.normalize("NFC", raw)

    @field_validator("display_name")
    @classmethod
    def enforce_byte_and_control_policy(cls, value: str):
        if len(value.encode("utf-8")) > 256:
            raise ValueError("Name exceeds UTF-8 byte limit")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
            raise ValueError("Control characters are not allowed")
        return value

@app.post("/api/profile")
def update_profile(payload: ProfileInput):
    # SCHEMA EXAMPLE ONLY: production needs AuthN/AuthZ,
    # body-size limits, and service persistence.
    return {"accepted": True}
```

**Units:** In Python, `len(value)` counts code points; `len(value.encode("utf-8"))` counts bytes. `NFC` normalization runs **before** `Field(max_length=80)` due to `mode="before"`.

### Additions required for production

- Block oversized request bodies **before** Pydantic model validation at the gateway and middleware/ASGI boundary.
- Cap nesting/collections if schemas contain lists/dicts.
- Enforce authentication/authorization, rate limiting, and data classification.
- Avoid returning raw validation errors containing sensitive data if the framework/provider includes input values in error details; configure responses/logging per policy.
- Never concatenate raw `payload.note` into SQL, HTML, shell, templates, or log lines.

A field whose **length** was validated by Pydantic remains untrusted data to downstream interpreters.

## 26. Python: do not rely on `Content-Length` to protect FastAPI

Middleware like:

```python
# INSUFFICIENT:
if int(request.headers.get("content-length", "0")) > MAX_BYTES:
    reject()
```

is not a hard body cap because the header may be missing, inaccurate, or chunked; also, body reading can happen earlier depending on middleware.

Practical solution:

1. Enforce size caps at the reverse proxy/gateway.
2. On JSON endpoints, enforce an **ASGI receive-stream body cap** or effective server/framework body limit.
3. Count **actual bytes read**, even when `Content-Length` is absent.
4. If supporting request decompression, cap size **after decompression** as well.
5. Never call `await request.body()` completely and check size afterward.
6. Audit middleware ordering and where JSON parsing runs.
7. Test chunked requests, omitted `Content-Length`, and limit breaches.
8. Return controlled errors like 413 without logging the full body.

**Pydantic field length validators run after JSON parsing.** They do not stop parser overload beforehand. With custom ASGI middleware, handle exceptions, stream lifecycles, and connection termination cleanly.

## 27. Java/Jackson: parser-level string, number, and nesting limits

In Jackson versions supporting `StreamReadConstraints` (e.g., Jackson 2.15+), configure caps right during JSON reading.

Illustrative Java example:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class LimitedJsonMapper {
    public static ObjectMapper createMapper() {
        StreamReadConstraints limits =
            StreamReadConstraints.builder()
                .maxStringLength(2_048)
                .maxNumberLength(64)
                .maxNestingDepth(16)
                .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .build();

        return new ObjectMapper(factory);
    }
}
```

**Parser-level limits differ from per-field business `maxLength`.** For instance, `note` may permit 2,000 code points while `slug` permits at most 64 ASCII characters. Parser caps enforce an overall token ceiling; business validators enforce per-field rules.

### Things to verify

- `StreamReadConstraints` APIs and enforcement details depend on **Jackson version**.
- `maxStringLength` is not an overall HTTP body cap.
- Parser-level counts/units do not automatically match JSON Schema code points; check docs/runtime.
- `maxNestingDepth` does not replace `maxItems`/`maxProperties`.
- If the app constructs multiple `ObjectMapper` or `JsonFactory` instances, ensure every entrypoint uses the constrained instance rather than letting some routes use defaults.
- Map parser exceptions to controlled responses (400/413/422 per contract) without returning stack traces.

**Never pass raw JSON through `readTree` and call `toString` to build SQL/text commands.** The parser only verifies syntax and limits, not downstream interpreter safety.

## 28. Java/Spring: `@Size` and code points are not the same unit

Spring MVC DTO example:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record ProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Size(max = 2000)
    String note
) {}
```

`@Size(max=80)` generally measures `CharSequence`/`String.length()`—which is **UTF-16 code units** in Java, not automatically matching JSON Schema `maxLength` in code points.

If the business contract requires 80 code points after `NFC`:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

public final class TextPolicy {
    public static String checkedDisplayName(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Missing name");
        }

        String value = Normalizer.normalize(
            raw, Normalizer.Form.NFC);

        int codePoints = value.codePointCount(0, value.length());
        int utf8Bytes = value.getBytes(
            StandardCharsets.UTF_8).length;

        if (codePoints < 1 || codePoints > 80 ||
            utf8Bytes > 256) {
            throw new IllegalArgumentException("Invalid name length");
        }

        return value;
    }
}
```

**Never enforce `@Size(max=80)` in UTF-16 units while advertising the public contract as 80 Unicode code points if emoji are valid.** Pick one consistent unit, implement custom Bean Validation constraints where needed, and test surrogate pairs.

For strict Unicode policies, note that Java `String` can hold unpaired surrogates: default encodings may replace malformed sequences. If rejection is required, use strict Unicode validation or error-reporting charset encoders rather than relying on `getBytes` alone to prove well-formed input.

## 29. Go net/http: body caps, strict fields, and Unicode code points

A handler applying a body limit before decoding and field-length checks afterward:

```go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "unicode/utf8"
)

const maxJSONBytes int64 = 16 * 1024

type ProfileInput struct {
    DisplayName string `json:"displayName"`
    Note        string `json:"note"`
}

func HandleProfile(w http.ResponseWriter, r *http.Request) {
    if r.Method != http.MethodPost {
        http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
        return
    }

    r.Body = http.MaxBytesReader(w, r.Body, maxJSONBytes)
    defer r.Body.Close()

    decoder := json.NewDecoder(r.Body)
    decoder.DisallowUnknownFields()

    var input ProfileInput
    if err := decoder.Decode(&input); err != nil {
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "Body too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Invalid JSON", http.StatusBadRequest)
        return
    }

    // Accept only a single JSON value.
    var trailing any
    if err := decoder.Decode(&trailing); err != io.EOF {
        // Oversized bodies may surface while reading trailing content.
        var tooLarge *http.MaxBytesError
        if errors.As(err, &tooLarge) {
            http.Error(w, "Body too large", http.StatusRequestEntityTooLarge)
            return
        }
        http.Error(w, "Trailing JSON data", http.StatusBadRequest)
        return
    }

    if !utf8.ValidString(input.DisplayName) {
        http.Error(w, "Invalid encoding", http.StatusUnprocessableEntity)
        return
    }
    count := utf8.RuneCountInString(input.DisplayName)
    if count < 1 || count > 80 ||
        len(input.DisplayName) > 256 {
        http.Error(w, "Invalid name length", http.StatusUnprocessableEntity)
        return
    }

    // Production: AuthN/AuthZ, normalization if needed,
    // control-char policy, and safe persistence.
    w.WriteHeader(http.StatusNoContent)
}
```

**This is an educational handler**, omitting auth, normalization, rate limiting, and explicit missing-field presence checks. In Go:

- `len(string)` is the **UTF-8 byte** length.
- `utf8.RuneCountInString` is the count of decoded Unicode code points.
- `http.MaxBytesReader` caps bytes read by the handler.
- `DisallowUnknownFields` rejects unknown fields on the target struct, **without automatically rejecting duplicate JSON keys**.
- `encoding/json` handles malformed UTF-8 / unpaired surrogates by replacing with U+FFFD; `utf8.ValidString` post-decode does not prove raw input was clean. If strict rejection of raw invalid Unicode is required, check at the JSON token/raw-byte boundary with an appropriate parser/policy.

For `Content-Encoding`, Go servers **do not automatically decompress request bodies** the way browsers handle responses; if adding decompression middleware, cap bytes afterward.

## 30. ASP.NET Core: `RequestSizeLimit`, JSON depth, and string policy

In ASP.NET Core, cap request bodies at the action/middleware level and validate fields in the endpoint.

```csharp
using System;
using System.Linq;
using System.Text;
using Microsoft.AspNetCore.Mvc;

public sealed record ProfileInput(string? DisplayName, string? Note);

[ApiController]
[Route("api/profile")]
public sealed class ProfileController : ControllerBase
{
    [HttpPost]
    [RequestSizeLimit(16 * 1024)]
    public IActionResult Update([FromBody] ProfileInput input)
    {
        if (input.DisplayName is null)
            return UnprocessableEntity(new { code = "INVALID_NAME" });

        var normalized = input.DisplayName.Normalize(
            NormalizationForm.FormC);

        int codePoints = normalized.EnumerateRunes().Count();
        int utf8Bytes = Encoding.UTF8.GetByteCount(normalized);

        if (codePoints < 1 || codePoints > 80 || utf8Bytes > 256)
            return UnprocessableEntity(new { code = "INVALID_NAME" });

        if (input.Note is not null &&
            input.Note.EnumerateRunes().Count() > 2000)
            return UnprocessableEntity(new { code = "INVALID_NOTE" });

        // Production: AuthN/AuthZ, strict validation for Note,
        // strict Unicode if needed, safe persistence, and rate limits.
        return NoContent();
    }
}
```

Distinguish clearly:

- `[RequestSizeLimit]` caps request body size via ASP.NET Core hosting; verify reverse proxy/Kestrel and middleware order.
- `string.Length` counts UTF-16 units; `EnumerateRunes()` counts Unicode scalar values in supported .NET APIs. Test malformed surrogate policies.
- `Note.EnumerateRunes().Count()` checks **code points**, rather than `Note.Length` (UTF-16 units) when the contract specifies 2,000 code points.
- `System.Text.Json` provides `MaxDepth`, yet it **does not automatically enforce per-field `maxLength`**.
- When using DataAnnotations, verify the validation provider enforces lengths in the desired unit.

**Never pass a length-checked DTO directly into EF raw SQL strings or HTML markup.** Use typed/parameterized APIs and sink-specific output encoding.

## 31. Nginx/gateway body size: align with apps and prevent bypass paths

Example Nginx configuration limiting request body size:

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    # Illustrative: TLS certificates and other settings
    # must be configured for your environment.
    client_max_body_size 16k;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
```

**This is an illustrative snippet**, not a complete production Nginx configuration.

Verify:

- Does the limit apply across every relevant server block and location?
- Can the origin be reached directly, bypassing the gateway?
- Are compressed request bodies decompressed by the app?
- Which bytes does the gateway measure vs. the app/parser?
- Do HTTP/2, chunked requests, and intermediate proxies share the same policy?
- Do health/admin/webhook routes use different parsers or limits?
- Does error handling return raw input or full request logs?
- Do WAF or API gateway limits differ and create inconsistencies?

**Edge limits shed load early, yet applications must still protect themselves** if any route, bypass, or internal caller skips the edge.

## 32. Compressed request bodies and decompression amplification

If clients send gzip-compressed JSON or other supported codings, a tiny wire payload can expand into huge text.

```text
Compressed request bytes
       ↓
Decompress
       ↓
Large JSON text
       ↓
JSON parse/allocate
       ↓
Per-field validators
```

If you cap only compressed bytes, the app can burn CPU/memory inflating and parsing a huge payload.

Defenses:

1. Support only `Content-Encoding` formats genuinely needed.
2. Enforce **maximum decompressed bytes**.
3. Consider capping compression ratios, time, and CPU per platform.
4. Avoid copying the full decompressed buffer repeatedly.
5. Enforce recursion/depth/token limits in the JSON parser.
6. Enforce per-caller/tenant concurrency and rate limits.
7. Never implement custom decompression over untrusted data when vetted libraries exist.
8. Test both raw bodies and inflated bodies exceeding caps.

**JSON Schema `maxLength` runs only after parsing**; it cannot protect the preceding decompression stage.

## 33. Invalid UTF-8 input and decoder replacement behavior

An API specifying UTF-8 JSON must define policy for malformed encoding. Some libraries reject bad bytes; others **replace invalid sequences** with the replacement character U+FFFD during decoding.

Consequences:

- Validated values differ from the original bytes.
- Two services using different decoders can disagree.
- Signatures/HMACs/hashes computed over raw bytes differ from normalized values.
- Logs and databases store substituted characters the client never sent in that form.

When **strict UTF-8** is required, enforce rejection at the decoder per your library/runtime. If replacement is acceptable, document it in the contract and test that it cannot affect identifiers or security decisions.

**Never call `length` post-parse and claim the raw bytes were valid UTF-8.** By then, the parser may already have substituted or normalized data.

## 34. Parser depth, number limits, and string token budgets

JSON contains more than strings. Callers can send:

```json
{
  "items": [
    {"name": "a"},
    {"name": "b"}
  ]
}
```

Cases to watch:

- Deeply nested objects/arrays.
- Arrays with huge item counts.
- Objects with huge property counts.
- Extremely long property names.
- Many short string values totaling huge volume.
- Overlong numeric tokens or huge exponents.
- Duplicate keys.
- Decompressed JSON text exceeding budgets.
- Nested JSON encoded inside a string and parsed a second time.

**A parser's `maxStringLength` does not replace `maxNestingDepth` or `maxDocumentBytes`.** On public APIs, choose JSON parsers supporting necessary constraints or enforce boundary checks instead of relying solely on validators after the full object graph is allocated.

## 35. Error handling when limits are exceeded

A predictable contract might specify:

| Case | Common HTTP status | What to return? |
| --- | --- | --- |
| Body too large | `413 Payload Too Large` | Stable error code, no raw body |
| Invalid JSON syntax | `400 Bad Request` | Error code `INVALID_JSON` |
| Wrong JSON type/shape | `400` or `422` per API contract | Sanitized field path + error code |
| String exceeds `maxLength` | `422` or `400` per API contract | `STRING_TOO_LONG` |
| Excessive nesting/complexity | `400`/`413` depending on layer | Parser/quota error code |
| Rate limit | `429 Too Many Requests` | Retry policy if applicable |
| Authorization failure | `403` or `404` per policy | Never reveal unauthorized data |
| Downstream timeout | Per API contract | Correlation ID, no stack/raw input |

### Never echo the entire invalid value

Anti-pattern:

```json
{
  "error": "Field note too long",
  "receivedValue": "entire huge user-submitted payload..."
}
```

This inflates responses, amplifies logs, and can leak PII/secrets. Better:

```json
{
  "code": "STRING_TOO_LONG",
  "field": "note",
  "maximumCodePoints": 2000,
  "requestId": "req-481"
}
```

**You do not have to expose every exact parser/internal limit** if doing so helps attackers probe thresholds; APIs can use generic error codes. When returning field names and maxima, ensure they are server-owned constants/metadata containing no untrusted raw text.

## 36. Security identifiers: avoid truncation, normalization, and comparison drift

A `tenantId`, `userId`, `role`, `resourceId`, or `requestId` may be represented as a JSON string, yet its security semantics differ sharply from `displayName`.

Example:

```json
{
  "tenantId": "tenant-42",
  "invoiceId": "invoice-481"
}
```

Design rules:

- Define explicit grammar, length, and prefix/token type.
- Parse strictly as the approved ID type; never coerce objects/numbers to strings.
- Never `trim`, NFC-normalize, or casefold arbitrarily unless canonicalization is in the contract.
- Never slice `tenantId` to 16/32 chars and use the prefix in authorization.
- Never trust `tenantId` from a JSON body to decide the caller's tenant; derive from authentication context and verify membership.
- Never take `role`/`isAdmin` from payloads as caller permissions.
- Resource operations must enforce object-level authorization after ID validation.
- Never equate a UUID-looking ID with permission to access it.

**String limits define valid input shape. Authorization decides what the caller may do with that value.**

## 37. Secrets, passwords, and token values need dedicated policies

A system may accept:

```json
{
  "password": "Secret value",
  "oneTimeCode": "123456"
}
```

For credentials:

1. Never log raw input when overlong or wrong-typed.
2. Never silently trim, casefold, normalize, or truncate passwords unless explicitly defined by authentication policy.
3. Cap payload size before running KDFs/password hashing to prevent CPU waste.
4. Define **byte limits** compatible with the hashing algorithm and library used.
5. If a library silently truncates or caps bytes, detect and handle it beforehand per policy.
6. Throttling, retry caps, and rate limits form part of authentication abuse defense.
7. Opaque tokens must be verified in the exact representation issued, without arbitrary transformation.
8. When using constant-time comparisons, check length/format appropriately beforehand without introducing off-policy leaks.

**Never apply a generic "display name max 80 code points" rule to passwords or tokens.** Those fields need protections tailored to your auth protocol and crypto library.

## 38. JSON Patch and partial updates: constrain both path and value

An API supporting JSON Patch may accept:

```json
[
  {
    "op": "replace",
    "path": "/displayName",
    "value": "Lan"
  }
]
```

Beyond constraining string `value`, also enforce:

- Number of operations in the array.
- `path` length and JSON Pointer grammar.
- Which paths the client is permitted to modify.
- Ordering and atomicity of updates.
- Operations that copy/move large subtrees.
- Resource/field-level permissions.
- Non-string value types: objects/arrays/numbers.
- Validating the schema of the **resulting object** post-mutation, not just single operations in isolation.
- Blocking updates to `role`, `tenantId`, `ownerId`, or privileged fields via generic patch APIs.

### Anti-pattern

```javascript
// DO NOT: allow callers to pick arbitrary property paths.
for (const patch of req.body) {
  setByPath(record, patch.path, patch.value);
}
```

Correct approach: map `path` onto an **allowlist of business updates**, check roles/resources, and constrain the resulting values. **Length limits do not replace field-level authorization or prototype pollution defense** when using dynamic path libraries.

## 39. JSON inside a JSON string: two levels of validation needed

Some APIs accept a string containing serialized JSON:

```json
{
  "configurationJson": "{\"filters\":[{\"field\":\"status\",\"value\":\"open\"}]}"
}
```

This is **double encoding**. A validator applying `maxLength` to `configurationJson` fails to check:

- The structure of the embedded JSON.
- Depth, filter counts, or wildcard operations.
- String forms inside configuration after the second parse.
- Duplicate keys or operator injection inside the inner JSON.
- Total cost of parsing and downstream queries.

**Preferred:** If you control the API contract, use a **typed JSON object** rather than stringifying JSON inside a string:

```json
{
  "configuration": {
    "filters": [
      {
        "field": "status",
        "value": "open"
      }
    ]
  }
}
```

Then declare schemas for `configuration`, `filters.maxItems`, `field` enum, and `value.maxLength`, capping total body/depth.

If legacy clients force supporting JSON-in-string, enforce an **outer string cap**, constrain the inner parser, validate the inner schema, and never pass raw content to dynamic evaluators.

## 40. Base64 strings: encoded length vs. decoded size

A field may carry Base64-encoded binary data:

```json
{
  "thumbnailBase64": "SGVsbG8="
}
```

In Base64, **encoded string length** and **decoded byte size** differ. An 8-character ASCII string can decode to 5 bytes (or 6 without padding).

Enforce:

- Maximum encoded string length.
- Standard Base64 vs. base64url and explicit padding/whitespace rules.
- Alphabet validation before decoding rather than trusting permissive decoders.
- Maximum decoded bytes and memory allocation caps.
- Media type / content-byte validation when used as files/images.
- Never render `data:...` URLs or raw Base64 strings as HTML/JS markup.
- For large uploads, prefer multipart/file streaming into private storage rather than wrapping binaries in unbounded JSON strings.
- Test boundaries on padding, malformed alphabets, and decoded-size overflow.

**Tip:** Estimating decoded size from encoded length allows early rejection, yet actual decoded size must still be checked against policy.

## 41. URL strings: valid length does not prove a trusted destination

A JSON body may include:

```json
{
  "callbackUrl": "https://callback.example.test/webhook"
}
```

A short `callbackUrl` can still target internal addresses, redirect chains, unauthorized hosts, or dangerous schemes in certain contexts.

Defenses:

1. Cap string length and accept URL schemes per contract.
2. Parse with a proper URL library, never incomplete DIY regexes.
3. Allowlist scheme/host/port per business rules.
4. For server-side fetches, mitigate DNS rebinding, redirects, IP ranges, and network egress per SSRF threat model.
5. Never concatenate URLs into shell commands or raw HTTP headers.
6. For browser redirects, enforce a redirect-target policy.
7. Never log signed URLs or access tokens in error paths.
8. Set timeouts and response-size caps on outbound HTTP requests.

**String limits reduce parsing and storage cost, not SSRF or open-redirect risks.**

## 42. Filename strings: do not use length as path-traversal defense

Example:

```json
{
  "fileName": "../report.pdf"
}
```

`../report.pdf` is well under 80 characters yet dangerous if concatenated into a filesystem path.

Defenses:

- Generate **server-side storage keys**, never using user filenames as storage paths.
- Restrict original names solely to display/attachment metadata.
- Reject absolute paths, dot segments, and OS path syntax if relative names are expected.
- Use path APIs and filesystem permission/handle-based controls matching your threat model.
- Store uploads outside the web root with no unintended public static aliases.
- On download, construct `Content-Disposition` with framework formatters rather than concatenating raw filenames into HTTP headers.
- Test Unicode, slashes/backslashes, NUL, CR/LF, overlong names, and duplicate names.

**A filename under 255 characters is not automatically safe**, because the risk lies in path/header interpretation, not length alone.

## 43. Search terms and regexes: `maxLength` does not prevent ReDoS

An API might accept:

```json
{
  "pattern": "(a+)+",
  "text": "aaaa!"
}
```

Even a very short pattern can trigger **catastrophic backtracking** on matching inputs in backtracking engines.

Therefore:

1. If only literal substring matching is needed, **never compile raw search terms as regex**.
2. For user-supplied regexes, enforce syntax, engine, and permission policies.
3. Bound both pattern size **and** text size.
4. Protect CPU/time/concurrency via safe engines or isolation.
5. Test pathological near-misses on small inputs inside a sandbox.
6. Never check elapsed time only **after** a synchronous regex call returns.
7. For database searches, use parameterized search APIs and cap wildcard/query cost.

**A small string limit does not prove a regex is safe.** ReDoS is a complexity problem over pattern + input, paired with aggregate request budgets.

## 44. JSON text flowing into HTML/DOM/logs: sink-specific encoding

A length-valid `displayName` can still contain markup-like text:

```json
{
  "displayName": "<b>Test</b>"
}
```

When rendering as text, use text APIs:

```javascript
const span = document.createElement("span");
span.textContent = profile.displayName;
```

Never use:

```javascript
// UNSAFE for raw untrusted data:
span.innerHTML = profile.displayName;
```

Likewise for logging:

```javascript
logger.info({
  event_type: "profile.updated",
  name_length: countCodePoints(profile.displayName)
}, "Profile updated");
```

There is no need to log the raw string when length and event codes suffice for triage. When logging raw data is necessary, use structured serialization and redaction; prevent log forging from CR/LF.

**When JSON data enters HTML, logs, CSV, or shells, it enters another interpreter.** JSON escaping does not replace output encoding for the destination interpreter.

## 45. Prompt text and AI tool payloads: length differs from trust boundaries

An API may accept:

```json
{
  "message": "Please classify this invoice.",
  "instructions": "..."
}
```

When user input or uploaded documents reach an LLM, distinguish:

- **System/developer instructions:** authoritative directives granted by the system.
- **User content/document text:** data or requests within permitted scope.
- **Tool outputs:** external data needing verification, never policy.
- **Tool arguments:** actions that affect systems, requiring authorization.

String length/token caps avoid context overflow and bound cost, yet a prompt injection can be **only a few sentences long**.

Defenses:

1. Maintain separation between trusted instructions and untrusted data.
2. Never let raw text from documents/responses grant authority to invoke tools.
3. Validate tool inputs and policies on the server before side effects.
4. Enforce token/cost/rate limits per model/tool workflow.
5. Avoid logging secrets or raw prompts unnecessarily.
6. Avoid arbitrary string truncation that strips security warnings or context.
7. For RAG, enforce document access permissions before supplying context to the model.

**Length limits protect availability; they do not replace authorization or prompt injection controls.**

## 46. Storage limits and cross-service consistency

Suppose Service A accepts `displayName` up to 80 code points, Service B saves into a `VARCHAR(80)` database column, Service C populates a search index, and Service D forwards to a partner.

These systems may measure in different units:

- JSON Schema: Unicode code points.
- JavaScript/.NET strings: UTF-16 code units if using `.length`.
- Databases: characters, bytes, or storage units depending on engine, column type, collation, and encoding.
- Search indexes: their own byte/tokenization caps.
- HTTP headers: byte and syntax constraints.
- External APIs: their own contract `maxLength`.
- LLMs/tokenizers: tokens, not Unicode code points.

A string of 80 emoji is **80 code points yet 320 UTF-8 bytes**, exceeding a 256-byte downstream cap.

**Best practice:** Document and enforce the actual constraints of every sink; never rely on the database to "auto-truncate or reject" after business logic has already executed.

If Service A normalizes NFC while Service C does not, unique indexes, search matches, and permission/resource lookups can diverge. Pick one canonical representation for business identifiers, version it when needed, and test cross-service round-trips. Never truncate to "fit the DB": that causes collisions and mutates resource identities.

## 47. String length in logs and auditing

An invalid JSON field can span thousands of characters and contain CR/LF. If the API logs it verbatim:

```javascript
// DO NOT: enables log forging and PII/secret leaks.
logger.warn("Invalid name: " + req.body.displayName);
```

This causes log forging, cost amplification, high cardinality, and sensitive data leaks.

Instead emit a structured event:

```javascript
logger.warn({
  event_type: "api.input_rejected",
  reason_code: "STRING_TOO_LONG",
  field: "displayName",
  max_code_points: 80,
  request_id: trustedRequestId
}, "Profile input rejected");
```

If tracking length metrics, log a bounded `input_length_bucket` or body-too-large middleware event **without parsing oversized bodies**.

**Never log raw secrets, request bodies, signed URLs, or prompts containing PII** just to explain a validation failure.

## 48. Designing a string-limits test suite

A strong suite covers **four categories**:

1. **Types and boundaries:** missing, null, empty, under/at/over max, unknown properties.
2. **Unicode/encoding:** ASCII, combining marks, astral emoji, NUL/newline, malformed UTF-8, unpaired surrogates.
3. **Transport/parser:** body caps, compressed payloads, deep nesting, large arrays, many keys, duplicate keys, trailing tokens.
4. **Downstream/work:** DB capacity, normalization, logs, regexes, SQL/NoSQL, concurrency, and side effects.

Check three oracle dimensions:

- **Functional:** Does the parsed/normalized value match the schema?
- **Resource:** Does the request stay within CPU/memory/latency budgets?
- **Security:** Does rejected input trigger zero writes, zero secret logs, and zero code/syntax interpretation?

For resource tests, use fixtures **just past the exact cap** in controlled environments. Never generate multi-gigabyte payloads or unbounded floods.

## 49. Vitest: Ajv `maxLength`, Unicode, and byte caps

A complete unit test for a length policy:

```javascript
import { describe, it, expect } from "vitest";
import Ajv from "ajv";

const ajv = new Ajv({
  allErrors: false,
  removeAdditional: false,
  coerceTypes: false
});

const validate = ajv.compile({
  type: "object",
  additionalProperties: false,
  required: ["displayName"],
  properties: {
    displayName: {
      type: "string",
      minLength: 1,
      maxLength: 80
    }
  }
});

function safeInput(raw) {
  if (!raw || typeof raw.displayName !== "string") return false;

  const normalized = {
    ...raw,
    displayName: raw.displayName.normalize("NFC")
  };

  return validate(normalized) &&
    Buffer.byteLength(normalized.displayName, "utf8") <= 256 &&
    !/[\u0000-\u001f\u007f]/u.test(normalized.displayName);
}

describe("JSON string limits", () => {
  it("accepts 80 ASCII code points", () => {
    expect(safeInput({ displayName: "a".repeat(80) })).toBe(true);
  });

  it("rejects 81 ASCII code points", () => {
    expect(safeInput({ displayName: "a".repeat(81) })).toBe(false);
  });

  it("emoji is one code point yet four UTF-8 bytes", () => {
    expect(safeInput({ displayName: "😀".repeat(64) })).toBe(true);
    expect(safeInput({ displayName: "😀".repeat(65) })).toBe(false);
  });

  it("normalizes NFC before validation", () => {
    expect(safeInput({ displayName: "e\u0301" })).toBe(true);
  });

  it("rejects null, object, or missing", () => {
    expect(safeInput({ displayName: null })).toBe(false);
    expect(safeInput({ displayName: { a: 1 } })).toBe(false);
    expect(safeInput({})).toBe(false);
  });

  it("rejects control chars and unknown properties", () => {
    expect(safeInput({ displayName: "a\nb" })).toBe(false);
    expect(safeInput({ displayName: "Lan", role: "admin" }))
      .toBe(false);
  });
});
```

**Ajv unit tests do not verify Express's HTTP body cap.** Run HTTP integration tests through the real body parser to prove 413 responses.

Add unpaired-surrogate tests to verify strict Unicode behavior if required by contract, as libraries vary in replacement handling.

## 50. Pytest: Pydantic v2 and Unicode normalization

For `ProfileInput` from Section 25:

```python
import pytest
from pydantic import ValidationError

# from app.profile_schema import ProfileInput

def test_display_name_80_ascii_accepted():
    item = ProfileInput(display_name="a" * 80)
    assert len(item.display_name) == 80

def test_over_80_codepoints_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name="a" * 81)

def test_utf8_budget_applies_to_emoji():
    item = ProfileInput(display_name="😀" * 64)
    assert len(item.display_name) == 64

    with pytest.raises(ValidationError):
        ProfileInput(display_name="😀" * 65)

def test_nfc_normalization_happens_before_length():
    item = ProfileInput(display_name="e\u0301")
    assert item.display_name == "é"

def test_null_or_wrong_type_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name=None)
    with pytest.raises(ValidationError):
        ProfileInput(display_name={"value": "Lan"})

def test_control_char_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name="a\nb")

def test_unknown_property_rejected():
    with pytest.raises(ValidationError):
        ProfileInput(display_name="Lan", role="admin")
```

This example assumes `ProfileInput` is imported and uses Pydantic v2. Pydantic v1 and other frameworks differ in APIs/behavior. Never use schema unit tests to claim HTTP-boundary byte caps are enforced.

### Testing over HTTP

With `httpx`/`TestClient`, send bodies just under and just over the limit, verify status/error codes, and confirm zero side effects. Ensure middleware/gateway body caps are actually wired into the test server, otherwise asserting 413 has no basis.

## 51. Go httptest: body caps and unknown fields

For `HandleProfile` from Section 29:

```go
package api

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func postJSON(body string) *httptest.ResponseRecorder {
    req := httptest.NewRequest(
        http.MethodPost, "/api/profile", strings.NewReader(body))
    req.Header.Set("Content-Type", "application/json")

    recorder := httptest.NewRecorder()
    HandleProfile(recorder, req)
    return recorder
}

func TestAcceptsSmallJSON(t *testing.T) {
    got := postJSON("{\"displayName\":\"Lan\"}")
    if got.Code != http.StatusNoContent {
        t.Fatalf("unexpected status %d", got.Code)
    }
}

func TestRejectsTooLongField(t *testing.T) {
    payload := "{\"displayName\":\"" +
        strings.Repeat("a", 81) + "\"}"
    got := postJSON(payload)
    if got.Code != http.StatusUnprocessableEntity {
        t.Fatalf("unexpected status %d", got.Code)
    }
}

func TestRejectsUnknownProperty(t *testing.T) {
    got := postJSON(
        "{\"displayName\":\"Lan\",\"admin\":true}")
    if got.Code != http.StatusBadRequest {
        t.Fatalf("unexpected status %d", got.Code)
    }
}

func TestRejectsOversizeBody(t *testing.T) {
    payload := "{\"displayName\":\"" +
        strings.Repeat("x", 17*1024) + "\"}"
    got := postJSON(payload)
    if got.Code != http.StatusRequestEntityTooLarge {
        t.Fatalf("unexpected status %d", got.Code)
    }
}
```

The fixture is roughly 17 KiB—just over the cap—without generating huge payloads. If the body cap triggers while the decoder reads trailing tokens, the handler must also map `http.MaxBytesError` to 413.

Go `encoding/json` has specific behavior for duplicate keys and malformed UTF-8; strict contracts require supplementary parser policies and tests.

## 52. Java/JUnit: code-point length and byte limits

For `TextPolicy.checkedDisplayName` from Section 28:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

final class TextPolicyTest {
    @Test
    void acceptsAsciiBoundary() {
        assertEquals(
            80,
            TextPolicy.checkedDisplayName("a".repeat(80)).length()
        );
    }

    @Test
    void rejectsOverlongAscii() {
        assertThrows(IllegalArgumentException.class, () ->
            TextPolicy.checkedDisplayName("a".repeat(81))
        );
    }

    @Test
    void accepts64EmojiWithinByteCap() {
        String name = "😀".repeat(64);
        assertEquals(name, TextPolicy.checkedDisplayName(name));
    }

    @Test
    void rejects65EmojiOverByteCap() {
        assertThrows(IllegalArgumentException.class, () ->
            TextPolicy.checkedDisplayName("😀".repeat(65))
        );
    }

    @Test
    void normalizesCombiningSequence() {
        assertEquals(
            "é", TextPolicy.checkedDisplayName("e\u0301")
        );
    }
}
```

`TextPolicy` in Section 28 checks only code points and bytes without yet banning control characters or malformed Unicode; extend it if required by business policy.

For `LimitedJsonMapper.createMapper()`, add regression tests for `maxStringLength`, `maxNestingDepth`, and `maxNumberLength` on your actual version and verify mapper failure handling. Test body caps at the server/gateway independently; never treat `@Size` as code-point checking if your contract specifies code points.

## 53. .NET tests: UTF-16, Runes, and body limits

Tests for `ProfileController.Update` from Section 30:

- 80 ASCII code points accepted; 81 rejected.
- 64 emoji accepted within 256 UTF-8 bytes; 65 rejected.
- `e + combining acute` normalizes to `é` when NFC is applied.
- `null`, wrong JSON types, and control characters obey policy.
- `Note` is checked in the **published unit**.
- Request bodies > 16 KiB are rejected via the **real HTTP server**, not only direct controller calls.

Measuring the three units:

```csharp
using System.Linq;
using System.Text;

string emoji = "😀";

int utf16Units = emoji.Length;                    // 2
int codePoints = emoji.EnumerateRunes().Count();  // 1
int bytes = Encoding.UTF8.GetByteCount(emoji);    // 4
```

**Production hardening needed:** Add a byte cap for `Note` if storage requires it, along with control-character policy and structured error handling. Never replace `Note.EnumerateRunes().Count()` in the example with `Note.Length` when the contract specifies code points.

If strict rejection of malformed UTF-16 is required, write dedicated Unicode tests because counting/encoding APIs can silently replace invalid sequences depending on the runtime.

## 54. HTTP integration testing and bounded fuzzing

A suite running through the test gateway/server can cover:

```text
Valid ASCII JSON
Valid Unicode JSON
Field right at limit
Field 1 code point over limit
Field under code-point cap but over UTF-8 byte cap
Body right at HTTP size cap
Body a few bytes over size cap
Chunked request without Content-Length
Small compressed body whose inflated body exceeds cap
Deeply nested objects/arrays
Array with too many strings
Duplicate keys
Malformed UTF-8 or unpaired surrogates per policy
Trailing extra JSON token
Missing/null/wrong-type field
Unknown property
```

### Critical assertions

1. HTTP status and error code match the contract.
2. Raw invalid values are never echoed in responses.
3. Secrets and long inputs are never written to logs.
4. Zero DB writes, emails, or external side effects on rejection.
5. Parsers do not consume disproportionate CPU/memory.
6. Normalization does not alter permissions or identifiers off-policy.
7. Unicode/byte semantics match across staging and production.
8. Body caps cannot be bypassed via chunked encoding or missing `Content-Length`.
9. No secondary endpoint uses an uncapped parser.
10. Concurrency/throughput limits apply, not solely per-request caps.

**Property-based/fuzzing:** Use generators with max size, depth, and example counts; save seeds; and run under hard deadlines in test environments. Never send giant payloads or decompression bombs into production or shared CI.

## 55. JSON string limits test matrix

| Input/scenario | Layer to test | Expected |
| --- | --- | --- |
| `displayName` = 80 ASCII chars | Schema | Accepted per policy |
| `displayName` = 81 ASCII chars | Schema | Rejected |
| 64 emoji (256 UTF-8 bytes) | Code points + byte cap | Accepted if permitted by contract |
| 65 emoji (260 UTF-8 bytes) | Code points + byte cap | Rejected by 256-byte cap |
| `e + combining acute` | NFC normalization | Canonicalized before validation |
| `displayName` contains `\n` | Control-char policy | Rejected if multiline disallowed |
| `note` contains newline | Note policy | Accepted/rejected per contract |
| `displayName: null` | Type/schema | Rejected if string-only |
| `displayName` missing | Required | Rejected |
| `displayName: 123` | Type | Never coerce number to string |
| Unknown property `admin` | Field allowlist | Rejected |
| Duplicate key `role` | Parser semantics | Rejected or consistent policy |
| JSON-escaped `\u0061` | Decoder/schema | Measured as `a` post-decode |
| Malformed UTF-8 | Decoder | Per strict/replacement policy |
| Unpaired surrogate | Unicode policy | Verified behavior |
| Body exceeds 16 KiB | HTTP body cap | 413 or appropriate body-too-large error |
| Oversized chunked body | Byte counting | Cannot bypass cap |
| Compressed JSON expands oversized | Decompress limit | Rejected within budget |
| Object deeper than max depth | JSON parser | Never parses unboundedly |
| Array with too many tags | Schema/work budget | Rejected via `maxItems` |
| Overlong property name | Parser/schema | Capped or rejected |
| Base64 decodes to huge blob | Decoded-bytes policy | Never allocates past cap |
| Malformed nested JSON string | Inner parser | Rejected per contract |
| JSON Patch edits `tenantId` | Authorization/field allowlist | Rejected even with short value |
| Search term contains SQL operators | SQL sink | Bound parameters, never syntax-concatenated |
| HTML-like `displayName` | Browser sink | Text output, never raw `innerHTML` |
| Short ambiguous regex pattern | Regex engine | ReDoS/complexity policy |
| Filename contains `../` | File storage | Never picked as raw path |
| Prompt text holds control instructions | AI tool boundary | Never grants tool authority |
| Validator error holds PII | Error/log | Never echoes secrets |
| DB limit smaller than API max | Storage contract | Rejected before write, never truncated |
| Many consecutive requests near cap | Rate/concurrency | No resource exhaustion |

## 56. Case study: document creation API with tags, title, and notes

An application accepts:

```json
{
  "title": "November Contract",
  "note": "Description",
  "tags": ["finance", "legal"],
  "externalReference": "contract-481"
}
```

### Flawed initial design

- Checked only `Content-Length` without counting actual bytes.
- Parsed the full JSON before checking body size.
- Used `title.length <= 80` in JavaScript while docs said "80 characters" and downstream Python used `len`.
- Placed no `maxLength` on `note`; hundreds of KB were logged and indexed.
- Placed no `maxItems` on `tags`; each tag triggered a DB query.
- Truncated `externalReference` to 32 UTF-16 units before saving under a unique key.
- Took `sortBy` raw from JSON and concatenated it into SQL `ORDER BY`.
- Passed `title` into `innerHTML`.
- Echoed raw `note` in validation errors.

The risks were **length inconsistency, log amplification, DoS, key collisions, downstream SQL injection/XSS, and data leaks in logs**.

### Redesigned architecture

1. **Gateway:** real byte cap; prevent direct-to-origin bypasses.
2. **Parser:** enforce runtime depth/token/document size limits.
3. **Schema:** `title ≤ 80 code points + 256 UTF-8 bytes`; `note ≤ 2,000 code points`; `tags ≤ 20`, each tag ASCII 1–32; `externalReference` with strict grammar, never truncated.
4. **Canonicalization:** NFC for `title`, never mutate opaque IDs.
5. **Validation:** reject wrong types, missing fields, extra fields, and values over limit after normalization.
6. **Authorization:** derive tenant/owner from principal, never from JSON.
7. **Database:** typed APIs, parameterization, transactional uniqueness.
8. **Sort/filter:** enum/constant map, never raw SQL grammar.
9. **UI:** output encoding or `textContent` for title/note.
10. **Logs:** event code, field, and length bucket only—no raw note.
11. **Quotas:** document/tag/search-query counts, rate, and concurrency limits.
12. **Tests:** Unicode boundaries, 413 bodies, compressed inputs, duplicate keys, SQL/HTML sinks, cross-tenant access, and zero side effects on invalid inputs.

```mermaid
flowchart TD
    A[Create document JSON] --> B[HTTP/inflated body cap]
    B --> C[JSON parser constraints]
    C --> D[Field schema + NFC + byte budget]
    D --> E[AuthN/AuthZ]
    E --> F[Typed service + bound DB queries]
    F --> G[Stored document]
    G --> H[Safe HTML text rendering]
    D --> I[Safe validation errors]
    E --> J[Structured audit without raw payload]
```

**Desired outcome:** Clients can send text within business bounds without confusing parsers, triggering unbounded allocations, altering tenant/identity, or turning text into SQL/HTML syntax.

## 57. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "HTTP body limits already bound every field." | Total bytes and per-field length are distinct. |
| "`maxLength: 80` means 80 UTF-8 bytes." | JSON Schema specifies Unicode code points. |
| "`string.length` counts visible user characters." | JavaScript/.NET count UTF-16 code units. |
| "`len` in Go works like Python's `len`." | Go string length is bytes; Python `str` is code points. |
| "Counting code points suffices for DB bytes." | UTF-8 bytes can be several times larger. |
| "A UI grapheme counter acts as server validation." | UI hints and API/storage limits are independent. |
| "A JSON string with `\uXXXX` counts as six characters." | The JSON parser decodes escapes before schema checks. |
| "Schema limits protect the JSON parser." | Parsers may allocate memory before schemas execute. |
| "Checking `Content-Length` is enough." | Actual bytes must be counted, including chunked/headerless bodies. |
| "Small compressed requests can't cause DoS." | Inflated bytes can be huge. |
| "A single `maxStringLength` bounds all JSON." | You also need depth, array, property, and total body caps. |
| "Missing, null, and empty string are the same." | JSON and schemas distinguish all three. |
| "`minLength: 1` forbids whitespace-only strings." | It does not reject spaces or tabs. |
| "Truncating overlong strings is safe." | Causes collisions and corrupts identifiers/authorization. |
| "Once normalized, no re-validation is needed." | Transformations can alter length and grammar. |
| "One NFC rule fits both passwords and `displayName`." | Secrets need their own representation policy. |
| "Duplicate keys are unrelated to string limits." | They cause parser disagreements and metadata spoofing. |
| "Ajv/Pydantic length checks prevent SQL injection." | SQL still requires parameter binding. |
| "Short regexes can't cause ReDoS." | Short patterns can still backtrack catastrophically. |
| "Short filenames can't traverse paths." | `../` is tiny yet carries path semantics. |
| "String limits block prompt injection." | Trust boundaries and tool authorization remain independent. |
| "The DB will auto-truncate per policy." | Truncation can corrupt keys and business logic. |
| "Testing ASCII boundaries is enough." | Test emoji, combining marks, and byte/code-point mismatches. |
| "Validation errors should echo raw input for debugging." | Leaks secrets and causes response/log amplification. |
| "Schema unit tests prove HTTP 413 works." | You must test through the real HTTP body parser/gateway. |

## 58. JSON string limits review checklist

- [ ] Are field schemas and string types defined individually per endpoint?
- [ ] Are body bytes, inflated bytes, parser tokens, code points, and storage bytes distinguished?
- [ ] Are actual bytes capped at both gateway and app, not solely via `Content-Length`?
- [ ] Do origin/internal routes enforce body caps if the gateway is bypassed?
- [ ] If compressed requests are accepted, are decompressed bytes and CPU/time capped?
- [ ] Does the parser enforce nesting, token/string/number limits verified for its exact version?
- [ ] Are trailing JSON tokens rejected when endpoints expect a single value?
- [ ] Is duplicate-key policy consistent across gateway, app, and DB parsers?
- [ ] Is there a strict/replacement policy for UTF-8 and unpaired surrogates?
- [ ] Do schemas declare `required`, `type`, `additionalProperties`, `maxLength`, and `minLength`?
- [ ] Are missing, null, empty, and whitespace-only values clearly distinguished?
- [ ] Is `maxLength` tuned per business field rather than one blanket number for all fields?
- [ ] Are both Unicode code points and UTF-8 bytes checked per contract?
- [ ] Are UTF-16-unit limits enforced where downstream requires them without confusing them with code points?
- [ ] Are normalization/casefold/trim rules explicit per field and re-validated post-transform?
- [ ] Are credentials, opaque IDs, and resource/tenant IDs protected from arbitrary normalization/truncation?
- [ ] Do you avoid silently truncating overlong values before comparing or storing?
- [ ] Do arrays specify `maxItems` and objects enforce proper field bounds?
- [ ] Is there a total work budget across loops, regexes, searches, DB calls, and async jobs?
- [ ] Is JSON-in-string avoided or protected by inner parser/schema limits?
- [ ] Does Base64 enforce encoded caps, decoded-byte caps, and media policies?
- [ ] Do endpoints refuse to trust JSON `role`/`tenantId`/`userId` as authorization context?
- [ ] Do SQL/NoSQL queries use binding/typed APIs and allowlists for sort/identifiers?
- [ ] Do HTML/DOM outputs use contextual encoding or `textContent`, never raw `innerHTML`?
- [ ] Do shell/LDAP/XPath/template contexts enforce dedicated defenses?
- [ ] Do URLs/paths have dedicated parsers, allowlists, and authorization rather than length checks alone?
- [ ] Do regex patterns and target texts enforce ReDoS controls beyond `maxLength`?
- [ ] Do prompt/AI tool workflows maintain trust boundaries and permissions even for short text?
- [ ] Are DB/search/external API field lengths compatible with the API schema?
- [ ] Is there no second JSON parse path with looser limits?
- [ ] Do error responses omit raw values, secrets, and stack traces?
- [ ] Do structured logs capture only necessary event/reason/length-bucket metadata?
- [ ] Are there HTTP integration tests for 413, 400/422, and zero side effects?
- [ ] Are there Unicode boundary tests for emoji, combining marks, and byte/code-point mismatches?
- [ ] Are there tests for invalid encoding, escaped Unicode, control chars, and duplicate keys?
- [ ] Are there tests for nested JSON, arrays, unknown fields, and trailing tokens?
- [ ] Are there tests for compressed bodies and chunked/headerless requests?
- [ ] Are bounded fuzz/property tests configured without causing CI DoS?
- [ ] Is monitoring active for rejections, parser failures, latency, memory, and rate abuse?
- [ ] Is the Unicode regression corpus re-run whenever upgrading runtimes, parsers, or validators?

## 59. Key takeaways

**JSON string limits** are more than putting `maxLength` in a schema. They form a multi-layer contract spanning **wire bytes**, **parsers**, **decoded/normalized Unicode values**, **business logic**, and **downstream systems**.

Six core principles:

1. **Count the right unit:** HTTP body bytes differ from Unicode code points; UTF-16 units differ from UTF-8 bytes and grapheme clusters.
2. **Stop early:** Enforce body/inflated-size caps and parser constraints before schema or business logic runs.
3. **Validate per field:** Each string has its own type, length, grammar, normalization, and byte budget; re-check after transformations.
4. **Never silently truncate:** Especially for identifiers, credentials, permissions, signed values, and lookup keys.
5. **Keep data from becoming code:** Length validation never replaces SQL parameterization, HTML output encoding, path/URL policies, structured log serialization, or AI tool authorization.
6. **Verify end-to-end:** Tests must cover Unicode boundaries, body sizes, parser depth, collections, downstream constraints, and rejection behavior.

**The paramount invariant:** **JSON data from untrusted sources may pass through processing layers only within published resource budgets and data types; meeting a length limit never grants a string authority over the syntax, execution, or access controls of any system.**
