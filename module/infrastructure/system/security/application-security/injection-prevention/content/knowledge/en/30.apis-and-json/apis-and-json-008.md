# JSON parser configuration: Configuring JSON parsers safely at the API boundary

## 1. What is JSON parser configuration?

**JSON parser configuration** is the set of decisions governing **how an application receives, bounds, decodes, parses, validates, and maps external JSON data**. Choices such as whether to allow duplicate keys, non-standard numbers, comments, trailing commas, invalid UTF-8, deeply nested objects, or out-of-schema fields affect more than compatibility; they can change **which object the gateway, application, and authorization system believe the client sent**.

In the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, we study injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defenses. In the **APIs and JSON** chapter, the JSON parser is the **first interpreter** turning raw bytes into application data, ahead of downstream interpreters like query builders, ORMs, template engines, or shells.

A **successful** parse proves only that the parser could interpret the bytes under its enabled rules; it **does not prove** the data is business-valid, the caller is authorized to use it, or the values are safe for every sink.

> **Principle:** Define an explicit JSON input contract and enforce it uniformly across trust boundaries; reject ambiguous structures and over-budget inputs; keep data separate from executable syntax and application privileges.

### 1.1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **HTTP framing, JSON decoding, JSON syntax parsing, schema validation, and authorization**.
2. Set explicit policies for **Content-Type, charset, Content-Encoding, body bytes, depth, token counts, and collection limits**.
3. Explain the risks of **duplicate keys, first-wins/last-wins, case-insensitive binding, and parser differentials**.
4. Control **`NaN`, `Infinity`, large integers, decimals, and type conversions**.
5. Understand **UTF-8, JSON escapes, unpaired surrogates, and canonicalization**.
6. Distinguish **data-only JSON parsing** from unsafe object construction, mass assignment, and prototype pollution when consuming data.
7. Implement examples in Python, Node.js, Java/Jackson, Go, and .NET with appropriate limits and checks.
8. Design a test matrix, production monitoring, and a pre-merge checklist.

## 2. JSON is not a single trust boundary

An HTTP API typically traverses this chain:

~~~mermaid
flowchart TD
    C["Untrusted client / producer"] --> E["CDN / WAF / API Gateway"]
    E --> H["HTTP framing, content type, encoding, byte budget"]
    H --> P["Explicitly configured JSON parser"]
    P --> V["Typed schema / DTO / business constraints"]
    V --> A["Authentication, tenant and resource authorization"]
    A --> S["SQL / NoSQL / templates / files / remote APIs"]
    S --> R["Response + output encoding + logging"]
    H -. "Parser/limit discrepancy" .-> X["Ambiguity / DoS / bypass"]
    P -. "Duplicate key, type confusion" .-> X
    V -. "Overposting / untrusted refs" .-> X
~~~

This chain poses **at least six distinct questions**:

| Layer | Right question | Cannot conclude |
| --- | --- | --- |
| HTTP | Do body length, media type, content encoding, and size match policy? | That inner JSON matches schema. |
| Character decoding | Do bytes represent valid text per UTF-8 and policy? | That JSON syntax is valid. |
| JSON parsing | What value does a grammatically valid JSON document become? | That the object belongs to a valid tenant/actor. |
| Schema/DTO | Are fields, types, enums, ranges, shape, and cardinality valid? | That the actor is authorized for referenced IDs. |
| Authorization | Is the actor permitted for that object/action/tenant? | That data is safe if concatenated into SQL/HTML/shell. |
| Downstream | Are safe APIs, parameter binding, and contextual encoding used? | That the request was resource-bounded at ingress. |

### 2.1. Invariants across layers

~~~text
For every accepted API request:
  - body bytes decoded exactly according to the contract
  - no parser disagreement about keys, numbers, or structure
  - exactly one JSON document of an approved top-level shape
  - parsing and validation work stays within resource budgets
  - only approved DTO fields reach business code
  - referenced resources are authorized for this actor
  - no value becomes code, query, command or HTML syntax
~~~

These are **security invariants**, not automatic properties of a JSON parser call. If the gateway thinks an object means A while the backend thinks it means B, resolve that discrepancy—never assume gateway checks protected the data the backend actually consumes.

## 3. Define the accepted JSON profile before choosing a library

JSON is specified in **RFC 8259**; libraries may still support extensions or accept non-compliant input depending on configuration. Every API should document its **input profile**.

Example profile for an order-creation endpoint:

~~~text
Media type: application/json; UTF-8
Content-Encoding: identity (or an approved allowlist)
Root: object, not array/string/number
Unknown properties: reject
Duplicate object member names: reject
Nonstandard numbers (NaN/Infinity): reject
Maximum raw/decoded bytes: per endpoint
Maximum nesting depth: explicit bound
Maximum items, object fields, string lengths: per schema
Numeric types: exact integers / decimal values per contract
Unicode: valid UTF-8, control unpaired surrogates
Business IDs: check ownership/tenant before use
~~~

This profile is **intentionally stricter than JSON grammar in key places**. JSON grammar allows top-level values to be strings, numbers, arrays, or objects; an API may reasonably permit only **objects**.

### 3.1. One JSON document, not multiple concatenated fragments

Some parsers support streaming multiple JSON values from one byte stream. Yet if an endpoint expects **one object**, the input:

~~~text
{"id":"A"} {"id":"B"}
~~~

is not a single JSON document. The parser must not read the first object and **silently ignore trailing tokens**. Multi-record formats (NDJSON) belong on **dedicated endpoints with dedicated content types and parsers**.

### 3.2. Comments and trailing commas are not standard JSON

~~~javascript
// Not valid JSON:
{
  "name": "x", // comment
}
~~~

Some libraries offer lenient modes accepting comments, single quotes, unquoted names, or trailing commas. While helpful for **developer-controlled config files**, they **should not be enabled by default** at public API boundaries because they multiply valid representations and increase drift against WAFs/validators.

### 3.3. JSON input is never a JavaScript expression

JSON text partially resembles JavaScript object literals, yet **they are not identical**. Never use `eval`, `Function`, or dynamic script interpreters to parse JSON. Use a **dedicated JSON parser** configured strictly, then handle parsed values strictly as data.

## 4. HTTP `Content-Type` and `Content-Encoding` belong to the contract

A body looking like JSON does not prove the client declared the right media type. Public endpoints should check **`Content-Type`, transport encoding, and request boundaries** before heavy allocation or parsing.

### 4.1. `Content-Type`

Example:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"customerId":"C-42","items":[]}
~~~

Some APIs also support media types ending in `+json` (e.g., vendor-specific types), **when explicitly documented**. Do not accept `text/plain`, `application/x-www-form-urlencoded`, or `multipart/form-data` as JSON on the same endpoint, as clients, gateways/WAFs, and backends may apply conflicting policies.

### 4.2. Charset and UTF-8

For JSON exchanged across open systems, **UTF-8 is the standard encoding**. When decoding input bytes as UTF-8, configure **reject invalid sequences** rather than switching encodings or dropping invalid bytes. Relying on exotic `charset` parameters, ambiguous Content-Types, or BOM assumptions creates parser discrepancies.

### 4.3. `Content-Encoding` and decompression

If an endpoint accepts `Content-Encoding: gzip`, a **small compressed body can decompress into huge data**. Bound all of:

- Wire/raw bytes read by the gateway;
- Bytes **after decompression**;
- JSON depth and complexity after decoding;
- CPU/time/ratio during decompression if compressed bodies are processed.

If the product **does not need compressed request bodies**, explicitly reject `Content-Encoding` other than `identity`. Keep edge and backend policies aligned; never let the gateway enforce size **before decompression** while the backend parses an expanded body.

### 4.4. Do not rely solely on `Content-Length`

`Content-Length` is part of HTTP message framing per the parser. HTTP ingress must enforce limits on actual body bytes, transfer-coding, and chunked framing. A client-supplied header **does not guarantee** decoded/decompressed payload size stays within bounds.

### 4.5. Fail closed on bad headers or methods

A JSON-only POST endpoint should reject wrong methods, media types, or encodings with proper errors. Never fall back to a form parser or raw-text evaluation for "legacy clients" without defining trust boundaries, compatibility, and matching protections.

## 5. Duplicate keys: one document, multiple interpretations

Per JSON grammar, an object can repeat member names in bytes; the RFC recommends member names be **unique** to avoid interoperability issues across parsers. Depending on the library, duplicate keys may:

- Keep the **first** value;
- Keep the **last** value;
- Expose all occurrences;
- **Reject** the input.

Example:

~~~json
{
  "role": "viewer",
  "role": "admin"
}
~~~

This is **suspicious JSON text** for any API treating `role` as a singleton field. A gateway might inspect `viewer` while the backend retains `admin` if the two tiers handle duplicates differently.

### 5.1. Recommended policy for sensitive APIs

**Reject duplicate object member names at the parser boundary**, before mapping/deserializing into ordinary objects. Never assume first/last resolution behaves identically downstream.

### 5.2. Why can't you detect them after building an object map?

Once a parser builds a map/dictionary and **discards occurrence history**, two appearances of a key collapse into one entry. Checking `Object.keys` or `dict.keys` afterward **cannot recover lost duplicates**.

Use:

- A parser supporting **strict duplicate detection**;
- A token/streaming parser preserving member order;
- A callback like Python's `object_pairs_hook` to check before building a dict;
- Or an API gateway/parser verified to reject duplicates under the **same contract** as the backend.

### 5.3. Casing is not automatically identical

~~~json
{
  "role": "viewer",
  "Role": "admin"
}
~~~

In JSON, `role` and `Role` are distinct strings. Yet an object mapper configured for **case-insensitive property matching** can map both onto the same property. APIs must pick an explicit rule: **case-sensitive exact names**, or an explicit alias/collision policy for runtimes accepting case-insensitive input.

### 5.4. Unicode key aliases

Keys like `"é"` and `"e"` plus a combining accent look identical visually yet are **distinct Unicode strings**. JSON parsers should not silently canonicalize key names in ways signatures, gateways, or mappers disagree on. If business logic needs normalized identifiers, enforce that at the **schema/domain layer** under one shared normalization contract.

### 5.5. Duplicates in nested objects

A solid parser policy must apply at **every object level**, not just the root:

~~~json
{
  "profile": {
    "tenantId": "A",
    "tenantId": "B"
  }
}
~~~

Checking only root keys leaves nested identity and security fields ambiguous.

## 6. JSON numbers: `NaN`, `Infinity`, precision, and data types

JSON number grammar supports literals like `0`, `-12`, `3.14`, and `1e6`, but **does not define `NaN`, `Infinity`, or `-Infinity`** as standard JSON literals.

### 6.1. Reject parser extensions outside the contract

Some libraries, particularly in permissive modes, accept `NaN` or `Infinity` and return special floating-point values. If those enter thresholds, comparisons, pricing, or downstream serializers, behavior becomes unpredictable.

~~~text
NaN != NaN
NaN fails ordinary ordered comparisons
Infinity can exceed intended ranges
~~~

**Do not treat `NaN`/`Infinity` as valid JSON input** for ordinary APIs; use strict parsers or callbacks rejecting them.

### 6.2. Big integers and floating-point precision

Runtimes such as JavaScript represent JSON numbers as **IEEE-754 binary64**. Integers beyond the **safe integer** range are rounded or lose exactness.

Example:

~~~json
{"invoiceId": 9007199254740993}
~~~

If `invoiceId` must remain exact, never rely on JS `Number` for large integers. Prefer **schema-validated string IDs** or exact integer decoders (with agreed protocols). Likewise, monetary values usually need a **decimal type** or integer minor units (cents) with explicit bounds.

### 6.3. Syntactically valid numbers may still be business-invalid

~~~json
{"quantity": -1}
~~~

Parsers return ordinary numbers; schemas/domain logic must verify `quantity` is an integer **within approved bounds**. Similarly, `1e100000` can trigger runtime cost/overflow during conversion if exponents and token lengths are uncapped.

### 6.4. Booleans must never be mistaken for integers

In Python, `bool` subclasses `int`, so `isinstance(True, int)` is `True`. If an API expects integer `quantity` rather than a boolean, use `type(value) is int` after parsing. Other runtimes have their own coercion rules; **never coerce `"123"` into `123`** unless permitted by schema.

### 6.5. Negative zero and canonicalization

`-0` and `0` can serialize or behave differently across languages. If JSON is **signed, hashed, used as a cache key, or byte-compared**, specify canonicalization rather than assuming all serializers emit identical bytes.

## 7. UTF-8, escapes, and Unicode: enforce one shared interpretation

JSON strings may contain Unicode characters and escape sequences. Three distinct things:

1. UTF-8 bytes on the wire.
2. JSON source character sequences with `\uXXXX` or other escapes.
3. The decoded Unicode string produced by the parser.

### 7.1. Escaped control characters still become real data characters

~~~json
{"displayName": "line1\nline2"}
~~~

This is valid JSON source because the newline is escaped. Post-parse, the field holds a **real newline** inside the string. The JSON parser enforces syntax only; if the value flows into an **HTTP header, log line, shell, or HTML**, validate/encode for that sink.

Conversely, an unescaped raw newline inside a JSON string violates syntax and must be rejected by strict parsers.

### 7.2. BOM and decoding policy

Some parsers skip a leading UTF-8 BOM while others reject it. APIs should define a clear input policy—typically **UTF-8 without BOM** unless compatibility requires otherwise. Never let a WAF sign or inspect bytes different from what the backend parses.

### 7.3. Unpaired surrogates

JSON strings can contain escapes like `\uD800` (a high surrogate without a matching low surrogate). Runtimes **represent and handle these inconsistently**. If your application encodes UTF-8 or signs canonical JSON, **reject unpaired surrogate code points** in the contract instead of letting downstream libraries silently substitute replacement characters.

### 7.4. Unicode normalization is not a general sanitizer

NFC/NFKC helps for certain identifiers, yet applying it inconsistently to keys, signatures, passwords, or resource IDs can alter meaning and cause collisions. Specify **which fields are normalized and where**, then use that exact representation for validation, lookups, and authorization.

### 7.5. Literal `"\n"` vs. a real newline

If a post-parse string contains a backslash followed by `n`, that differs from U+000A newline. Only an explicit decoding pass turns the escape into a control character. Never apply repeated off-contract unescaping loops just to catch payload-like text.

## 8. Structural limits: bytes, depth, tokens, strings, and collections

Even a modest body can contain a **deep JSON tree or huge node count**, exhausting CPU, stack, or RAM. Compressed bodies amplify even further before parsing.

| Limit | Where to enforce | Goal |
| --- | --- | --- |
| Raw HTTP body bytes | Gateway/HTTP server before loading into RAM | Prevent oversized payloads upfront. |
| Expanded/decompressed bytes | Decompression layer | Prevent compressed payload amplification. |
| Nesting depth | JSON parser / stream token reader | Bound recursion/stack usage. |
| Total tokens/nodes | Parser or streaming validator | Bound total processed elements. |
| Object member count | Schema / streaming parser | Limit map size and key-handling cost. |
| Array length | Typed DTO / schema | Prevent unbounded lists. |
| String length | Field validation and parser if supported | Prevent huge allocations or costly regexes. |
| Number token length | Parser / number converter if supported | Curb huge numbers and extreme exponents. |
| Time, CPU, memory | Worker / container limits | Containment when parsing remains expensive. |
| Concurrency/rate | API gateway / job scheduler | Prevent concurrent floods from causing DoS. |

### 8.1. Parser-level vs. post-parse limits

If the parser already spent memory building a million-node tree, running `if (nodes.length > 100) reject` afterward is **too late to prevent the initial allocation**. Enforce byte caps **before parsing** and, where supported by the library, depth/token/string/number caps **during parsing**.

### 8.2. Do not confuse bytes with character counts

Node's `Buffer.byteLength`, UTF-8 bytes, UTF-16 code units, and Unicode code points can differ. Emoji, for example, consume multiple bytes/code units. Policies should combine:

- **Byte limits** at transport/parser;
- **Logical length limits** for business fields;
- Domain-appropriate Unicode normalization and character-class rules.

### 8.3. Never truncate strings and validate the prefix

If a body or field exceeds its limit, **reject it** rather than silently truncating and validating the prefix. Truncation can turn invalid data into a valid prefix and alter signatures, identifiers, or authorization decisions.

### 8.4. Parser timeouts vs. request timeouts

An HTTP timeout may abort waiting for a response while synchronous parsing/validation keeps hogging CPU. For particularly complex adversarial inputs, consider **worker isolation with termination and quotas**, rather than trusting `Promise.race` to cancel synchronous parsing.

## 9. Unknown fields, coercion, and object types

After parsing, APIs typically use an object mapper or framework to bind data into DTOs/domain classes. **A syntax-strict parser does not solve binding risks.**

### 9.1. Exact-field allowlists

If an endpoint expects only:

~~~json
{
  "customerId": "C-42",
  "items": [{"sku": "SKU-1", "quantity": 2}]
}
~~~

fields like `ownerId`, `approved`, `status`, or `tenantId` **must never be mapped automatically** simply because the domain entity defines them. For sensitive commands, **rejecting unknown fields** is easier to audit than silently ignoring them.

### 9.2. Avoid implicit type coercion

Some frameworks accept string `"2"` for numeric fields, turn `null` into defaults, match enums case-insensitively, or instantiate classes from type metadata. Every such feature must be **intentional and tested**.

For example, `null` and an **absent property** carry different meanings in PATCH: absent may mean "leave unchanged", whereas null may mean "clear". Parsers must not collapse the two when the protocol distinguishes them.

### 9.3. Never hydrate domain entities directly from request bodies

Input DTOs should hold only **client-selectable fields**. The server sets owner, tenant, status, timestamps, and permissions from actor context and business rules. Mass assignment / overposting is a **binding/authorization flaw**, not pure JSON syntax injection.

### 9.4. Polymorphic type metadata

A field `"type": "AdminHandler"` must never drive **reflection or importing arbitrary classes**. When an API supports variants, map an enum/discriminator onto a **fixed allowlist of approved subtypes** with separate schemas, rather than enabling broad default typing for convenience.

## 10. After parsing, still enforce authorization and sink injection defenses

A syntactically valid body example:

~~~json
{
  "customerId": "customer-from-other-tenant",
  "filter": "active",
  "pageSize": 50
}
~~~

Even though `filter` is permitted and `pageSize` has valid type and range, `customerId` still requires lookups scoped by **actor and tenant**. Remaining values must never be concatenated directly into SQL/NoSQL queries, shell commands, or HTML.

~~~mermaid
flowchart TD
    P["Strict JSON parse"] --> V["Typed DTO + field allowlist"]
    V --> B["Business ranges / IDs / relationships"]
    B --> A{"Is actor authorized for resource?"}
    A -->|"No"| D["Deny; no side effects"]
    A -->|"Yes"| Q["Parameterized DB queries / safe APIs"]
    Q --> O["Context-appropriate output encoding"]
~~~

### 10.1. Valid JSON input is not a safe SQL parameter

~~~javascript
// DO NOT even after JSON parsed to a String:
const sql =
  "SELECT * FROM orders WHERE customer_id='" +
  body.customerId + "'";
~~~

Use prepared statements with bind parameters. When users select sort columns or directions, use **server-defined identifier allowlists**; placeholders usually bind **values**, not arbitrary SQL syntax positions.

### 10.2. Valid JSON input is not HTML-safe

JSON strings can carry characters meaningful to HTML/JavaScript. When rendering in web UIs, use `textContent`, template auto-escaping, or contextual output encoding. Never assign API-returned strings to `innerHTML` merely because they arrived via JSON.

### 10.3. Authorization checks real data

Schema-accepted IDs/types can still point to another user's resources. Queries must scope by actor/tenant, and every state transition requires specific authorization checks.

## 11. Python: `json.loads` with duplicate-key rejection and numeric policy

**Python's standard-library `json`** provides hooks to inspect object member names and number literals **before** returning application data. This is a practical difference compared to checking duplicates post-parse.

### 11.1. Choosing an input profile

Suppose an endpoint accepts an order command with `customerId` and `items`; item counts and quantities are bounded. IDs in the example are synthetic.

~~~json
{
  "customerId": "C-42",
  "items": [
    {"sku": "SKU-1", "quantity": 2}
  ]
}
~~~

### 11.2. Implementing parser + typed DTO

~~~python
from dataclasses import dataclass
from decimal import Decimal
import json
import re

MAX_BYTES = 16 * 1024
MAX_ITEMS = 20
MAX_NUMBER_CHARS = 40
CUSTOMER = re.compile(r"C-[0-9]{1,12}")
SKU = re.compile(r"SKU-[A-Z0-9-]{1,24}")

@dataclass(frozen=True)
class ItemInput:
    sku: str
    quantity: int

@dataclass(frozen=True)
class OrderInput:
    customer_id: str
    items: tuple[ItemInput, ...]

def reject_duplicate_members(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON member")
        obj[key] = value
    return obj

def reject_non_json_constant(token):
    # Python by default can parse NaN, Infinity, -Infinity.
    raise ValueError("Nonstandard JSON number")

def strict_int(token):
    if len(token) > MAX_NUMBER_CHARS:
        raise ValueError("JSON integer too long")
    return int(token)

def strict_decimal(token):
    if len(token) > MAX_NUMBER_CHARS:
        raise ValueError("JSON number too long")
    return Decimal(token)

def exact_object(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise ValueError("Unexpected JSON object shape")

def valid_text(value, pattern):
    if type(value) is not str or pattern.fullmatch(value) is None:
        raise ValueError("Invalid string field")
    # This ASCII pattern already rejects all surrogates/control chars.
    return value

def parse_order(raw: bytes) -> OrderInput:
    if type(raw) is not bytes or not (0 < len(raw) <= MAX_BYTES):
        raise ValueError("Body size/type rejected")
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError("UTF-8 BOM not accepted")

    try:
        text = raw.decode("utf-8", errors="strict")
        payload = json.loads(
            text,
            object_pairs_hook=reject_duplicate_members,
            parse_constant=reject_non_json_constant,
            parse_int=strict_int,
            parse_float=strict_decimal,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise ValueError("Malformed JSON") from exc

    exact_object(payload, {"customerId", "items"})
    customer_id = valid_text(payload["customerId"], CUSTOMER)

    entries = payload["items"]
    if type(entries) is not list or not (1 <= len(entries) <= MAX_ITEMS):
        raise ValueError("Invalid items collection")

    items = []
    for entry in entries:
        exact_object(entry, {"sku", "quantity"})
        sku = valid_text(entry["sku"], SKU)
        quantity = entry["quantity"]
        if type(quantity) is not int or not (1 <= quantity <= 100):
            raise ValueError("Invalid quantity")
        items.append(ItemInput(sku, quantity))

    return OrderInput(customer_id, tuple(items))
~~~

### 11.3. Why do these choices matter?

- `raw.decode("utf-8", errors="strict")` rejects malformed UTF-8 instead of substituting replacement characters.
- BOM is **explicitly rejected** per the endpoint profile.
- `json.loads` enforces a single JSON document rather than silently reading the first root and dropping trailing values.
- `object_pairs_hook` checks **duplicate names in every nested object** before building `dict`s.
- `parse_constant` rejects `NaN`/`Infinity`/`-Infinity`; `parse_int`/`parse_float` cap number token length.
- `Decimal` keeps decimal representation exact instead of binary floats; **range/exponent and scale** still need checking per business contract if decimals are accepted.
- `type(quantity) is int` rejects booleans and floats regardless of runtime coercion rules.
- `exact_object` rejects unknown fields—including server-managed attributes like `ownerId` or `approved`.
- `frozen=True` discourages accidental mutation post-creation; **it does not authorize the DTO**.

### 11.4. Limitations of the illustrative code

- The JSON parser must still sit behind **HTTP ingress byte caps and timeout/concurrency limits**. `MAX_BYTES` here is defense in depth, not a replacement for network-level limits.
- Python `json.loads` provides no clean **customizable max nesting depth parameter** in its standard API; `RecursionError` is not equivalent to a deliberate parser quota. When threat models require hard depth bounds, use a streaming validator/parser or suitable isolation.
- `Decimal("1e999999")` is finite in decimal representation yet **huge** for business ranges; this example rejects decimals on `quantity`. When handling money or measurements, add **max scale/exponent/magnitude**.
- The parser may instantiate intermediate objects before `MAX_ITEMS` runs; byte caps and parser-level limits, when available, remain essential.
- Never catch errors on off-shape JSON and fall back to a **lenient** parser.
- In real APIs, confirming the customer belongs to the active tenant **happens only at the business/service layer**.

### 11.5. Sanity checks on sample inputs

~~~python
valid = (
    b'{"customerId":"C-42",'
    b'"items":[{"sku":"SKU-1","quantity":2}]}'
)
order = parse_order(valid)
assert order.customer_id == "C-42"

invalid_duplicate = (
    b'{"customerId":"C-42",'
    b'"customerId":"C-99",'
    b'"items":[{"sku":"SKU-1","quantity":2}]}'
)
try:
    parse_order(invalid_duplicate)
except ValueError:
    pass
else:
    raise AssertionError("Duplicate keys must be rejected")
~~~

Validation tests must also cover large numbers, nested duplicates, BOMs, encoding errors, and unauthorized references; see the full matrix near the end of this lesson.

## 12. Node.js/Express: JSON body parser configuration and remaining limits

In Node.js, `JSON.parse` is a data parser that **does not instantiate arbitrary runtime classes from JSON names**. Yet it has behaviors and limits to account for: duplicate keys are not rejected automatically, large integers become IEEE-754 `Number`, and `JSON.parse` enforces no business schema.

### 12.1. Express endpoint example with parser limits

~~~javascript
import express from "express";

const app = express();

const parseJson = express.json({
  type: "application/json",
  strict: true,         // Accept only JSON objects/arrays at root.
  limit: "16kb",
  inflate: false        // Reject compressed bodies in this middleware.
});

function exactlyKeys(obj, expected) {
  if (obj === null ||
      typeof obj !== "object" ||
      Array.isArray(obj) ||
      Object.getPrototypeOf(obj) !== Object.prototype) {
    return false;
  }
  const keys = Object.keys(obj);
  return keys.length === expected.length &&
    expected.every((key) =>
      Object.prototype.hasOwnProperty.call(obj, key)
    );
}

function validCustomerId(value) {
  if (typeof value !== "string") return false;
  const match = /^C-[0-9]{1,12}$/u.exec(value);
  // Compare full match: '$' can match before a trailing newline.
  return match?.[0] === value;
}

app.post(
  "/api/orders",
  (req, res, next) => {
    if (!req.is("application/json")) {
      return res.status(415).json({ error: "Unsupported media type" });
    }
    next();
  },
  parseJson,
  (req, res) => {
    const body = req.body;
    if (!exactlyKeys(body, ["customerId", "items"]) ||
        !validCustomerId(body.customerId) ||
        !Array.isArray(body.items) ||
        body.items.length === 0 ||
        body.items.length > 20) {
      return res.status(400).json({ error: "Invalid order" });
    }

    for (const item of body.items) {
      if (!exactlyKeys(item, ["sku", "quantity"]) ||
          typeof item.sku !== "string" ||
          !matchesEntireAsciiSku(item.sku) ||
          !Number.isInteger(item.quantity) ||
          item.quantity < 1 ||
          item.quantity > 100) {
        return res.status(400).json({ error: "Invalid item" });
      }
    }

    // Only afterward look up customerId scoped by actor/tenant.
    // Never take ownerId/status from JSON body.
    return res.status(202).json({ accepted: true });
  }
);
~~~

### 12.2. What needs hardening/additions for production

- `strict: true` in Express JSON middleware typically restricts the **root to objects/arrays**; it **does not** reject duplicate keys, nested unknown fields, or parser differentials.
- `limit` bounds bodies accepted by the middleware, yet you still need **limits at gateways, ingress, and post-decompression**; `inflate: false` is an illustrative choice when compressed bodies are unsupported.
- `req.is("application/json")` illustrates media-type policy; if the API needs `application/*+json`, configure and test explicitly.
- Standard `JSON.parse` keeps the last value of duplicate members, so **this example does NOT enforce strict duplicate-key rejection yet**. When an endpoint requires that guarantee, use a **parser/tokenizer detecting duplicates before materialization** or a vetted strict JSON parser. Never try to "fix" it with `Object.keys` post-parse.
- `Object.getPrototypeOf(obj) === Object.prototype` assumes plain JSON objects from the same realm; custom revivers or cross-realm objects require a different contract.
- `JSON.parse` decodes escaped control characters inside strings; post-parse values still need sink validation.
- This snippet does not perform JSON Schema validation, caller authentication, authorization, or DB writes. Returning `202` merely illustrates receiving the DTO.
- Production needs error middleware for malformed JSON, oversized bodies, and bad content encoding without leaking raw parser stack traces.
- The SKU check calls `matchesEntireAsciiSku` defined just below, enforcing **full-match equality** so trailing newlines cannot slip past `$`.

### 12.3. Avoiding the `$` anchor trap in JavaScript

A JS regex `$` can match before a trailing line terminator. For ASCII validators, enforce whole-string matching via:

~~~javascript
function matchesEntireAsciiSku(value) {
  if (typeof value !== "string") return false;
  const match = /^SKU-[A-Z0-9-]{1,24}$/u.exec(value);
  return match?.[0] === value;
}
~~~

Use `matchesEntireAsciiSku(item.sku)` directly at the endpoint. **Never assume `^...$` shares identical end-of-input semantics across every regex engine**, especially around newlines/multiline flags.

### 12.4. Never use `reviver` as an arbitrary class loader

`JSON.parse(text, reviver)` lets developers transform parsed values via a callback. If that callback looks up `constructor`, `className`, or invokes modules/services from user-supplied fields, that opens an **object-construction attack surface** unrelated to JSON grammar itself.

Prefer data-only parsing, validate DTOs, and construct domain objects with fixed logic.

## 13. Java/Jackson: strict duplicate detection and parser constraints

In Java, Jackson can be configured to **parse JSON more strictly** using `JsonFactory`, `ObjectMapper`, and version-supported parser constraints.

### 13.1. Jackson 2.15+ example (API illustration)

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
    .streamReadConstraints(StreamReadConstraints.builder()
        .maxNestingDepth(20)
        .maxStringLength(4096)
        .maxNumberLength(64)
        .build())
    .build();

ObjectMapper mapper = new ObjectMapper(factory);

mapper.enable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
mapper.enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
mapper.disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);

// HTTP layer already capped bytes and checked Content-Type.
// DTO class should contain only input fields clients are permitted to send.
// OrderInput dto = mapper.readValue(rawBytes, OrderInput.class);
~~~

**Version and support note:** `StreamReadConstraints` and these limit builders reflect modern Jackson versions (2.15+ series); check your project's actual dependency version, as APIs and defaults change across releases.

### 13.2. Why do these settings matter?

- `STRICT_DUPLICATE_DETECTION` catches repeated member names inside the parser **before** building Java objects/maps.
- `maxNestingDepth` bounds deep nesting.
- `maxStringLength` and `maxNumberLength` bound certain tokens prior to mapping.
- `FAIL_ON_UNKNOWN_PROPERTIES` reduces overposting risks when DTOs declare solely approved fields.
- `FAIL_ON_TRAILING_TOKENS` rejects extra tokens concatenated after a valid document.
- Disabling `ACCEPT_FLOAT_AS_INT` avoids unintended decimal-to-integer truncation.

**This is still not a complete business validator.** Check nulls, required fields, collection sizes, enums/bounds, Unicode, type coercions, authorization, and domain object construction.

### 13.3. Never enable parser leniency casually

Jackson includes options for comments, single quotes, unquoted field names, trailing commas, and non-numeric numbers. While useful for developer-managed config files, they should not be enabled on public APIs just to "accept more inputs".

If proxies/WAFs run strict JSON parsers while backend Jackson runs lenient options, inputs can be **interpreted inconsistently** or bypass JSON-aware checks.

### 13.4. DTO mapping and polymorphic types

Never enable broad default typing or let clients specify arbitrary class names. For polymorphic DTOs, use a **known subtype allowlist/discriminator**. A class existing on the classpath does not mean clients may instantiate it; deserialization hooks or setters can trigger side effects.

### 13.5. Bounding field and array counts

`maxNestingDepth`, `maxStringLength`, and `maxNumberLength` **do not automatically cap** total object members or array items per business contract. Enforce **max collection sizes** in schemas or streaming validators and **max input bytes** pre-parse. When threats require stopping before allocation, use parser-level token counting and cancellation.

## 14. Go `encoding/json`: `DisallowUnknownFields` does not prevent duplicates

Go's standard library provides `encoding/json` and streaming decoders. Basic checks are straightforward, yet you must understand what it **does not** enforce.

### 14.1. Example: single JSON object, unknown-field rejection, body cap

~~~go
package api

import (
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

type ItemInput struct {
    SKU      string `json:"sku"`
    Quantity int    `json:"quantity"`
}

type OrderInput struct {
    CustomerID string      `json:"customerId"`
    Items      []ItemInput `json:"items"`
}

func DecodeOrder(w http.ResponseWriter, r *http.Request) (OrderInput, error) {
    var input OrderInput

    // Bound oversized input while reading without trusting
    // client-declared Content-Length.
    r.Body = http.MaxBytesReader(w, r.Body, 16<<10)

    dec := json.NewDecoder(r.Body)
    dec.DisallowUnknownFields()

    if err := dec.Decode(&input); err != nil {
        return input, err
    }

    // Reject additional JSON values after the root object.
    var extra json.RawMessage
    if err := dec.Decode(&extra); err != io.EOF {
        if err == nil {
            return input, errors.New("Trailing JSON value")
        }
        return input, err
    }

    if input.CustomerID == "" ||
        len(input.Items) == 0 ||
        len(input.Items) > 20 {
        return input, errors.New("Invalid order shape")
    }

    // Must still validate item SKU, quantity, ID format, and authz.
    return input, nil
}
~~~

### 14.2. What the Go example does not solve

- `DisallowUnknownFields` applies only when decoding into the struct; it **does not guarantee rejecting duplicate members**.
- `encoding/json` v1 performs field-name matching and duplicate handling based on struct fields/types, including **case-insensitive matching** by default—review carefully if the API needs exact property names.
- A value-typed `int` cannot distinguish an **absent** property from `0`; use pointers, optional types, or custom validation if distinction is required.
- APIs may need to reject root JSON `null`; decoding `null` into certain Go destination types may behave as a no-op rather than failing.
- `http.MaxBytesReader` caps bytes read through the wrapper; if adding decompression middleware, cap **expanded bytes** at that boundary.
- Go `encoding/json` here **provides no direct customizable max-depth setting** like Jackson's `StreamReadConstraints`; if depth/token limits are required, use streaming token checks or a quota-capable parser.
- Never decode into `map[string]interface{}` and rely on `float64` to preserve large integers. Consider `json.Number`, typed integers/decimals, and range policies.

### 14.3. When strict duplicate / exact casing is required

If the contract mandates **duplicate-key rejection** and **case-sensitive exact JSON property names**, enabling `DisallowUnknownFields` alone is insufficient. Add token-level verification or a format validator providing that exact invariant, and test nested duplicates and case aliases.

## 15. .NET `System.Text.Json`: depth, trailing commas, comments, and DTOs

In .NET, `System.Text.Json` is commonly used to deserialize JSON into DTOs. Options restrict many behaviors, though **strict duplicate-key handling and business schemas still require separate evaluation**.

### 15.1. .NET 8+ example with typed DTO and unknown fields

~~~csharp
using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Text.Json.Serialization;

public sealed record ItemInput(
    [property: JsonPropertyName("sku")] string Sku,
    [property: JsonPropertyName("quantity")] int Quantity
);

public sealed record OrderInput(
    [property: JsonPropertyName("customerId")] string CustomerId,
    [property: JsonPropertyName("items")] List<ItemInput> Items
);

public static class JsonInputBoundary
{
    public static OrderInput Parse(ReadOnlySpan<byte> jsonBytes)
    {
        if (jsonBytes.Length == 0 || jsonBytes.Length > 16384)
            throw new ArgumentException("Body size rejected");

        var options = new JsonSerializerOptions
        {
            PropertyNameCaseInsensitive = false,
            AllowTrailingCommas = false,
            ReadCommentHandling = JsonCommentHandling.Disallow,
            MaxDepth = 16,
            UnmappedMemberHandling =
                JsonUnmappedMemberHandling.Disallow
        };

        var input = JsonSerializer.Deserialize<OrderInput>(
            jsonBytes, options);

        if (input is null ||
            input.CustomerId is null ||
            input.Items is null ||
            input.Items.Count < 1 ||
            input.Items.Count > 20)
            throw new ArgumentException("Invalid order structure");

        // Check string formats, item quantity, ownership, and authz next.
        return input;
    }
}
~~~

### 15.2. Key limitations

- `JsonUnmappedMemberHandling.Disallow` illustrates **.NET 8+** APIs; older versions have different options or need manual validation.
- `MaxDepth` limits nesting; **it does not cap total array elements** or individual field lengths per business rules.
- `PropertyNameCaseInsensitive = false` curbs case aliases in property matching, yet does not automatically catch duplicate JSON member names that collide through custom naming policies.
- `System.Text.Json` provides no single `reject all duplicate keys` switch in this configuration. For that requirement, run **`Utf8JsonReader`/token validation** or a strict duplicate-detecting library before DTO mapping.
- Missing required properties behave differently depending on version/model attributes; always test missing/null/empty/range fields.
- Custom converters and polymorphic configs can introduce side effects or type selection; audit them as **interpreter/constructor boundaries**.
- The input cap in this method is defense in depth; HTTP endpoints must enforce caps before buffering payloads in memory.

## 16. PHP `json_decode`: JSON data vs. PHP object serialization

PHP provides `json_decode` for JSON data. Never substitute `unserialize` on user data simply because an internal utility once serialized objects in PHP format.

### 16.1. JSON decode example with depth and exception handling

~~~php
<?php
function decodeInput(string $raw): object {
    if (strlen($raw) === 0 || strlen($raw) > 16384) {
        throw new InvalidArgumentException("Invalid input size");
    }

    $data = json_decode(
        $raw,
        false,                // Root JSON object -> stdClass
        16,                   // Max nesting depth
        JSON_THROW_ON_ERROR
    );

    if (!$data instanceof stdClass) {
        throw new InvalidArgumentException("Expected object root");
    }

    $keys = array_keys(get_object_vars($data));
    sort($keys, SORT_STRING);
    if ($keys !== ["customerId", "items"]) {
        throw new InvalidArgumentException("Unexpected fields");
    }

    if (!is_string($data->customerId) ||
        !is_array($data->items) ||
        count($data->items) < 1 ||
        count($data->items) > 20) {
        throw new InvalidArgumentException("Invalid order");
    }

    // Must still validate items deeply, numeric bounds, and authorization.
    return $data;
}
~~~

### 16.2. PHP caveats to keep in mind

- `JSON_THROW_ON_ERROR` turns parse errors into exceptions; it does not make parsed data trusted.
- `depth` caps nesting; HTTP boundary byte/body limits are still needed.
- `json_decode` **has no simple flag here to reject duplicate keys**. If sensitive to duplicates, use a strict parser or tested pre-binding token validation.
- `json_decode(..., true)` returns PHP arrays for both JSON objects and arrays, so if you must **distinguish root objects from lists**, check types and shapes carefully.
- Large numbers need an explicit precision policy, such as `JSON_BIGINT_AS_STRING` when appropriate; never assume JSON integers preserve precision everywhere.
- Format-valid data still requires authorization and output encoding.

## 17. JSON Schema: complements schemas without replacing parser configuration

**JSON Schema** specifies shapes, types, ranges, required fields, and properties, making API contracts clear. However, it runs **on already-parsed values**, so it cannot replace parser-level controls.

### 17.1. Request body schema example

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["customerId", "items"],
  "properties": {
    "customerId": {
      "type": "string",
            "pattern": "^C-[0-9]{1,12}(?![\\s\\S])",
      "maxLength": 14
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["sku", "quantity"],
        "properties": {
          "sku": {
            "type": "string",
            "pattern": "^SKU-[A-Z0-9-]{1,24}(?![\\s\\S])",
            "maxLength": 28
          },
          "quantity": {
            "type": "integer",
            "minimum": 1,
            "maximum": 100
          }
        }
      }
    }
  }
}
~~~

### 17.2. Limitations to understand

- Both illustrative `pattern`s use a **negative lookahead at end of string** `(?![\\s\\S])` to enforce true end-of-input, preventing some regex engines from matching `$` before a trailing newline. Escape backslashes properly when writing in JSON text. If a regex dialect/validator rejects this syntax, enforce equivalent full-match semantics in field validators with tests.
- JSON Schema running on materialized objects **cannot detect** duplicate keys once the parser overwrote them.
- Schema `type: integer`/`number` depends on validator and data representation; verify actual precision and coercion rules, especially in JavaScript.
- `pattern` follows ecosystem/validator regex semantics; audit for **ReDoS** and Unicode behavior.
- `additionalProperties: false` blocks extra fields **post-parse**; it does not block non-standard JSON grammar extensions in the parser.
- Remote `$ref` resolution, if supported by the validator, is a **network/file trust boundary** needing allowlists/caching/offline policies and SSRF prevention. Never fetch attacker-controlled URIs merely because a schema contains a reference.
- JSON Schema does not verify whether the actor is authorized for `customerId` or a SKU.

### 17.3. A pipeline with two complementary validation layers

~~~text
HTTP bytes + Content-Type/Encoding
      |
      v
Strict JSON grammar + duplicate rejection + resource caps
      |
      v
JSON Schema / typed DTO / data contract
      |
      v
Domain & authorization
      |
      v
Safe downstream operations
~~~

## 18. Prototype pollution and object merging after `JSON.parse`

JSON text can contain special keys:

~~~json
{
  "__proto__": {"isAdmin": true}
}
~~~

**`JSON.parse` does not mutate `Object.prototype` across the process merely upon encountering that key.** Risk usually emerges **after parsing**, when code or libraries merge, copy properties, traverse dotted paths, or build dynamic objects from user-controlled keys.

### 18.1. Pattern to avoid

~~~javascript
const input = JSON.parse('{"__proto__":{"isAdmin":true}}');
const target = {};

// DO NOT merge arbitrary untrusted keys into
// objects holding configuration or privileges.
Object.assign(target, input);
~~~

Depending on runtime/API, the `__proto__` setter can alter **`target`**'s prototype rather than every global object. Recursive deep-merge libraries can have broader impact. **Assess the actual sink**, rather than labeling `JSON.parse` alone an exploit.

### 18.2. Enforce command-specific field allowlists

~~~javascript
function toPublicProfileDto(input) {
  if (input === null ||
      typeof input !== "object" ||
      Array.isArray(input)) {
    throw new TypeError("Expected object");
  }

  const fields = Object.keys(input);
  if (fields.length !== 2 ||
      !fields.includes("displayName") ||
      !fields.includes("bio")) {
    throw new TypeError("Unexpected fields");
  }

  if (typeof input.displayName !== "string" ||
      typeof input.bio !== "string") {
    throw new TypeError("Invalid field types");
  }

  return {
    displayName: input.displayName,
    bio: input.bio
  };
}
~~~

The returned DTO holds **only the two application-approved fields**; no arbitrary input keys are copied into privileged domain objects.

### 18.3. Do not replace schemas with a generic sanitizer

Blacklisting `__proto__`, `constructor`, and `prototype` can help as an extra guard for free-form dictionary use cases, yet an explicit **field allowlist** and avoiding dynamic deep merges are far stronger for fixed-schema API commands.

## 19. JSON parsers and object construction: never let data pick classes

A pure JSON parser produces **primitives, arrays, and objects/maps** per grammar; however, object-mapping libraries often add **polymorphism, custom constructors, converters, or default typing**.

### 19.1. Risk from uncontrolled type discriminators

~~~json
{
  "type": "DangerousRuntimeClass",
  "arguments": {
    "path": "/internal/resource"
  }
}
~~~

This JSON is syntactically valid. Danger starts when the application uses `type` to load runtime classes, invoke constructors, or instantiate objects with capabilities beyond the use case.

~~~text
Untrusted JSON value
   |
   v
Dynamic class / module lookup
   |
   v
Object construction and custom hooks
   |
   v
Potential side effects before business validation
~~~

Never let clients submit class names, module import paths, function names, or serialized native objects for a JSON mapper to instantiate.

### 19.2. Safer: explicit variants

~~~json
{
  "kind": "text",
  "data": { "text": "Hello" }
}
~~~

Application mapping:

~~~text
kind="text"  -> TextBlockInput with fixed shape
kind="image" -> ImageBlockInput with approved assetId
unknown      -> reject
~~~

For `image`, the server must still verify **`assetId` belongs to the actor/tenant and is authorized**. A valid enum discriminator does not permit touching arbitrary assets.

### 19.3. Never swap a JSON parser for unsafe object deserialization

Mechanisms like Python `pickle`, PHP `unserialize`, or Java native `ObjectInputStream` expose a vastly different attack surface from data-only JSON; **never use them on external JSON-adjacent payloads**. For polymorphic mappers or custom revivers, audit exact behavior, because a JSON document can construct object graphs with logic and side effects.

## 20. Parser differentials across gateway, WAF, API, and workers

Requests often cross **CDN, WAF, API gateway, reverse proxy, framework JSON middleware, and services/workers**. Each component runs its own parser or data model.

### 20.1. When two layers interpret identical bytes differently

Example:

~~~json
{
  "tenantId": "tenant-A",
  "tenantId": "tenant-B"
}
~~~

If the gateway selects `tenant-A` to evaluate rules while the backend selects `tenant-B` to query data, security checks ran on a **different object**. Similarly:

- Gateway parses a huge number as an exact integer; backend rounds to float.
- Gateway rejects comments; backend accepts a JSON extension.
- WAF Unicode-normalizes keys; backend does not.
- One tier uses exact-case matching; another binds `Role` onto property `role`.
- A worker re-reads a stored JSON blob using a different mapper/version than the producer API.

### 20.2. Canonical representation must rest on the data contract

For sensitive fields such as `role`, `tenantId`, `ownerId`, `amount`, or `accountId`:

1. Enforce the **same accepted JSON profile** or a vetted transformation boundary.
2. Reject duplicate member names before any layer loses occurrence data.
3. Enforce exact key names/casing or a consistent collision policy.
4. Never let gateway and backend use differing numeric coercion rules that impact authorization.
5. Treat WAF rules as defense in depth; the backend must still validate and authorize independently.
6. If a proxy rewrites/transcodes JSON, test that identities, amounts, keys, and signed bytes retain identical semantics.

### 20.3. Parsing at an upstream layer does not make downstream data trusted

Even when a WAF tags `parsedAsJson=true`, the service must still validate DTOs and resource permissions. WAFs typically lack custom data models, database ownership context, and exact application parser policies.

### 20.4. Stored payloads and second-order risks

An API may store raw JSON for a queue worker to process later. If the producer checked the body with Parser A while the consumer reads it with Parser B, discrepancies surface **at consumption time**, when workers often hold higher privileges. **Persisted data does not automatically become trusted.**

## 21. Signatures, cache keys, and canonical JSON

When an API uses HMAC/signatures or hashes JSON for cache/idempotency keys, distinguish two signing approaches:

- **Signing raw bytes**: the verifier must check the exact signed bytes without parsing and re-serializing arbitrarily.
- **Signing canonicalized JSON**: signer and verifier must use the **exact same canonicalization specification/implementation** and accept only inputs within the defined subset.

### 21.1. Identical data, different raw bytes

~~~json
{"a":1,"b":2}
~~~

~~~json
{
  "b": 2,
  "a": 1
}
~~~

Both documents yield the same data object when keys are unique and number semantics match, yet **raw bytes differ**, so raw-byte signatures differ.

### 21.2. Do not invent "sort keys then stringify" as a universal canonicalizer

A canonicalization scheme must specify:

- Member name ordering and Unicode handling.
- Number formatting and negative zero.
- Escaping rules, whitespace, and control characters.
- Whether duplicate members are rejected.
- Unicode string and unpaired surrogate policies.
- Depth/byte/CPU bounds prior to signing.

Standards like **JSON Canonicalization Scheme (JCS, RFC 8785)** exist, yet should be used via vetted implementations tested across producer/verifier pairs and data models. **Never improvise per-language canonicalization rules expecting signatures to match.**

### 21.3. Verify before unnecessary semantic processing

If the protocol signs raw payloads, bound size and **verify byte authenticity before complex parsing**. If the protocol requires reading JSON metadata to select a key, parse minimally with a strict bounded parser and never let attacker-chosen fields select arbitrary keys.

Never use native object deserialization to extract `keyId` before verifying signatures. Never let `keyId` become an uncontrolled URL or file path.

### 21.4. Cache keys cannot ignore actor/tenant

An API response depending on `tenantId`, credentials, or query variables must never be publicly cached solely by URL `/api/search`. Cache policies must reflect **data classification and all response-determining variables**, never assuming a JSON parser protects privacy.

## 22. PATCH, JSON Merge Patch, and why `null` is not a universal update

Many APIs accept JSON bodies on `PUT`/`PATCH`. Parser config is only the first step; contracts must distinguish **absent field, null field, and valued field**.

### 22.1. Field update example

~~~json
{
  "displayName": "New Name",
  "isAdmin": true
}
~~~

If the endpoint only allows editing `displayName`, `isAdmin` must be **rejected** by the DTO allowlist. A parser can validly decode boolean `true`, yet it **must never modify user roles**.

### 22.2. JSON Merge Patch vs. JSON Patch

- **JSON Merge Patch (RFC 7396)** defines specific semantics where `null` typically deletes the target member when merging onto an object.
- **JSON Patch (RFC 6902)** expresses operations like `add`, `remove`, `replace`, and `test` using JSON Pointer paths.
- A custom `PATCH` endpoint may define completely different rules.

**Never treat a JSON body as a patch and deep-merge arbitrary keys onto domain entities** without defining the protocol, allowed paths, and per-field permissions. With JSON Patch, validate op/path/value and stop paths from touching server-owned resources or fields.

### 22.3. JSON Pointer/path is also syntax

A patch path can use JSON Pointer escaping and array-indexing rules. Never concatenate or repeatedly decode paths in ways that validate one field while the patch engine writes another. Use tested implementations and **allowlist paths**, never accepting arbitrary object traversal.

### 22.4. Check state inside transactions

Parser/schema validation does not eliminate race conditions: a resource can change owner/status before a patch commits. Critical authorization and business constraints belong **inside transactional contexts** where appropriate.

## 23. Streaming JSON, NDJSON, and multiple documents

APIs ingesting large record sets can exhaust RAM if parsing everything into a tree before validation. **Streaming/token parsers** validate structure and size incrementally, provided you choose the right format.

### 23.1. Standard JSON documents vs. NDJSON

A JSON array:

~~~json
[
  {"id": "A"},
  {"id": "B"}
]
~~~

NDJSON is typically **one JSON record per line**:

~~~text
{"id":"A"}
{"id":"B"}
~~~

Never accept both interchangeably on one endpoint by guessing formats when layers apply differing policies. NDJSON requires its own protocol/`Content-Type`, **per-record size limits, batch/total record caps, and per-line parsing**. Escaped newlines inside JSON strings must never be mistaken for record separators.

### 23.2. Streaming decoders must reject trailing data for single documents

Many APIs decode one JSON value and return immediately. When bodies contain **one valid document followed by trailing data**, ensure trailing tokens fail. The Go decoder above read a second time checking `io.EOF`; Jackson provides `FAIL_ON_TRAILING_TOKENS`.

### 23.3. Streaming alone does not stop DoS

A streaming parser can still:

- Read unbounded records if batch caps are missing;
- Encounter a gigantic string token;
- Accept excessively deep nested arrays;
- Grow internal caches or backpressure queues unboundedly;
- Trigger unlimited business writes.

Combine **per-record limits, total request/job budgets, incremental validation, and backpressure**.

### 23.4. Avoid side effects before the full command is validated

If an endpoint reads a JSON array and **writes to the DB item by item while parsing**, a malformed item at the end leaves unintended partial state. Design explicit **transactions/atomicity/idempotency**, or clearly defined partial-success semantics reported accurately to clients.

## 24. Error handling: separating syntax, contract, and authorization

Common error classes:

| Category | Example | Handling |
| --- | --- | --- |
| Media type | Unsupported `Content-Type` | Reject per HTTP/API policy, usually 415. |
| Encoding | Invalid UTF-8 or unsupported `Content-Encoding` | Reject; never fall back to arbitrary decoding. |
| Syntax | Trailing comma, malformed JSON, trailing tokens | Return 4xx input error, zero business side effects. |
| Parser strictness | Duplicate keys, nonstandard numbers | Reject at the parser boundary. |
| Resource limits | Body/depth/string/items over cap | Reject early; status/code per contract, no leaks. |
| Schema | Missing required field, wrong type, unknown field | Return structured validation error. |
| Business | Out-of-range quantity, unsupported enum | Reject command per domain rules. |
| Authorization | Actor lacks permission for record/tenant | Deny per security policy, avoid existence leaks. |
| Downstream | DB/network timeout or conflict | Never leak raw SQL, credentials, or stack traces. |

### 24.1. Never return raw parse exceptions to clients

Parse errors often contain payload snippets. If the body holds PII/tokens, returning raw exceptions or logging full documents leaks sensitive data. Return concise messages and fixed reason codes; keep internal debug details under access control.

### 24.2. Never fall back to permissive parsers when strict parsing fails

An anti-pattern:

~~~text
try strict JSON
catch:
  try permissive JSON / YAML / JavaScript eval
~~~

This opens alternate interpretation paths after strict parsing rejected the input. On public APIs, **fail closed** by default; legacy formats belong on **separate versioned endpoints with dedicated contracts**.

### 24.3. Validation errors must cause zero side effects

When parser or schema rejects a body, **zero repository writes, payments, emails, outbound API calls, or privileged class constructions** may occur. In integration tests, assert spy/mock call counts equal zero.

## 25. Logging, observability, and secrets

Measure parser health and security via telemetry:

- Parser rejection rates by **reason code**;
- Duplicate-key / unsupported-number / invalid-encoding counts;
- Hits against max body bytes / depth / field count;
- Parse latency and memory pressure;
- Requests blocked for unknown fields or schema errors;
- Discrepancies between gateway and backend parse decisions;
- Requests rejected at ingress that somehow still appear in worker queues;
- Retry / poison-message counts when stored JSON is re-parsed.

### 25.1. Structured event example

~~~json
{
  "requestId": "req-example-008",
  "endpoint": "POST /api/orders",
  "decision": "reject",
  "stage": "json_parser",
  "reasonCode": "DUPLICATE_MEMBER",
  "rawBytes": 326,
  "schemaVersion": "order-create-v2"
}
~~~

Illustrative data only; **never log raw bodies, `Authorization`, cookies, card data, or personal info by default**. If incident evidence is needed, apply dedicated retention and access controls.

### 25.2. Log forging via JSON strings

Post-parse, a string containing escaped `\n` contains a real newline. Interpolating it directly into a text log line can **forge log entries**. Use structured logging and avoid raw string interpolation with control characters.

### 25.3. Never deep-serialize whole objects for debugging

A large DTO with cycles or custom getters can slow logging or leak secrets. Bound logged fields and lengths, and avoid calling `toString()` on arbitrary object graphs before sanitizing.

## 26. Case study: gateway and backend disagree on duplicate keys

Suppose a service handles updating a user's payment option. The gateway enforces:

~~~text
Only allow paymentMethod = "standard" for an unverified actor.
~~~

The client sends JSON with **two occurrences**:

~~~json
{
  "paymentMethod": "standard",
  "paymentMethod": "priority"
}
~~~

### 26.1. Architectural flaw

If the gateway applies **first-wins** to enforce policy while the backend parser applies **last-wins**, the backend executes a command different from what the gateway approved. This is a **parser differential**, rather than proof every gateway is flawed; it depends on exact parser configurations and policies.

### 26.2. Where to fix?

1. Gateway **rejects duplicate keys** at all object levels when parsing JSON for policy checks.
2. Backend also enforces strict duplicate policy, never relying solely on the gateway.
3. Share one accepted JSON profile across clients, producers, and consumers.
4. Use a typed DTO with a `paymentMethod` enum and verify whether the actor is authorized for each option.
5. Enforce business authorization at the backend, not only at the WAF/gateway.
6. Test the exact fixture through the **actual deployed protocol, topology, and versions**.
7. Audit stored events and queue workers so no downstream parser interprets bytes differently from the producer.

### 26.3. A testable invariant

~~~text
For every request accepted by gateway:
    gateway.paymentMethod == backend.paymentMethod
    backend.actor can use selected paymentMethod
    no side effects occur when any check fails
~~~

### 26.4. Why string blacklists are insufficient

Blocking the substring `"paymentMethod": "priority"` via regex on raw JSON bodies misses whitespace variations, key ordering, Unicode escapes, or duplicate members. Proper defense is **consistent parsing paired with typed validation and authorization**, never raw-byte pattern matching in place of a parser.

## 27. JSON parser configuration test matrix

Use **small, controlled fixtures** in authorized staging/lab environments. Tests should observe **parser decisions, resulting DTOs, business authorization, and side effects**.

| Category | Input/scenario | Expected |
| --- | --- | --- |
| Valid JSON | Single object matching schema | Parse and DTO mapping succeed. |
| Root primitive | `"hello"`, `42`, `true` | Reject if endpoint expects an object. |
| Root array | `[]` | Reject on object-only endpoints. |
| Multiple roots | `{"x":1} {"x":2}` | Reject trailing JSON documents/tokens. |
| Trailing comma | `{"x":1,}` | Reject under strict grammar. |
| Comments | JavaScript-style comments | Reject; never enable lenient JSON. |
| Single quotes | Member names/values using single quotes | Reject non-standard JSON. |
| Unquoted keys | `{x:1}` | Reject non-standard JSON. |
| Duplicate root key | `{"role":"user","role":"admin"}` | Strict duplicate policy rejects. |
| Duplicate nested key | Two `quantity` entries inside an item | Reject at all nesting levels. |
| Key casing alias | `role` and `Role` | Never map onto the same security field off-policy. |
| Unicode key variation | Precomposed vs. decomposed key text | No policy/mapper mismatch. |
| Missing field | Missing `customerId` | Schema/DTO rejects. |
| Unknown field | Extra `ownerId`, `isAdmin` | Reject or handle via explicit allowlist. |
| Wrong type | `"quantity": "2"` | Do not coerce if schema requires integer. |
| Bool as integer | `"quantity": true` | Reject. |
| Null | Required field set to `null` | Reject per required/non-null contract. |
| NaN/Infinity | Nonstandard JSON number tokens | Parser rejects. |
| Large integer | Value past JS safe integer | Use exact types or reject/constrain IDs. |
| Decimal/exponent | `1e9999` or excessive digits | Parser limits / range checks reject if over cap. |
| Trailing newline | Post-parse string field contains newline | Full-string field validation rejects rather than prefix matching. |
| Escaped newline | Valid JSON `\n`, decoded value holds real newline | Sink/log/header policies block if disallowed. |
| Raw newline | Unescaped newline inside JSON string | Strict parser rejects. |
| Invalid UTF-8 | Broken bytes or truncated sequences | Strict decoder rejects. |
| BOM | UTF-8 BOM under BOM-forbidding profile | Rejected consistently across gateway/backend. |
| Unpaired surrogate | Escape `\uD800` unpaired | Rejected per Unicode input contract. |
| Deep nesting | Deeply nested arrays/objects | Parser depth quota rejects. |
| Wide collection | Thousands of items | Collection/batch cap rejects. |
| Oversized raw body | Exceeds ingress/body budget | Rejected before large parse/allocation. |
| Compressed expansion | Small compressed body, huge decompressed payload | Expanded-size/CPU quota rejects. |
| Unsupported media type | `text/plain` carrying JSON | 415 or equivalent per API contract. |
| Unsupported encoding | Disallowed `Content-Encoding` | Reject without automatic fallback. |
| Large strings | Field exceeds business limit | Reject before downstream regex/DB work. |
| Parser mismatch | Gateway first-wins, backend last-wins | Ambiguous requests blocked. |
| Prototype-sensitive key | `__proto__`, `constructor` | Rejected by exact DTO schema/merge policy. |
| Dynamic class metadata | Off-contract `"className"` | Never resolve arbitrary runtime classes. |
| Overposting | `"approved": true` | Never modifies server-owned fields. |
| Cross-tenant ID | Format-valid ID belonging to another actor | Authorization rejects. |
| JSON Merge Patch | `null` on protected property | Never deletes unauthorized fields. |
| JSON Patch | Path targeting server-owned field | Reject path/action per allowlist. |
| Signature mismatch | Identical data, differing raw bytes | Verify per exact signing contract. |
| Streaming records | Bad record inside batch | Zero side effects violating atomicity policy. |
| Parser error logging | Payload with PII/tokens/newlines | No raw body leaks or forged log lines. |
| Timeout/concurrency | Many payloads near limits | Throttling and worker budgets remain stable. |

### 27.1. Test fixtures must not contain real secrets

Use dummy accounts and synthetic resource IDs, never production credentials. Depth/size/nesting tests must enforce **hard caps and worker isolation**; never send huge payloads to production merely to demonstrate missing parser limits.

### 27.2. Separate assertion categories

**Parser acceptance:** Which JSON bytes count as a valid document per profile?

**DTO acceptance:** Is a valid document mapped into the exact expected fields, types, and ranges?

**Authorization:** Is the actor permitted to act on the real ID/resource?

**No side effects on rejection:** Whenever any stage fails, zero DB writes, emails, payments, or outbound requests run.

**Agreement:** Do gateway, backend, and workers reach the same decision and representation on sensitive fields?

### 27.3. Test positive cases too

Do not test only malformed inputs; verify strict configs still accept:

- Standard JSON documents with valid whitespace.
- Schema-valid Unicode strings.
- `null` on genuinely nullable fields.
- Numbers within allowed ranges and representations.
- Valid arrays/objects within limits.
- Single documents with valid trailing whitespace.
- Contract-compliant media types, charsets, and encodings.
- Published schema versions and backward-compatible inputs.

## 28. Unit tests for the Python strict parser in Section 11

These tests focus on the **input contract** without requiring unsafe deserializers or exploit payloads.

~~~python
import json

def valid_order():
    return {
        "customerId": "C-42",
        "items": [{"sku": "SKU-1", "quantity": 2}],
    }

def to_bytes(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")

def expect_rejected(raw):
    try:
        parse_order(raw)
    except ValueError:
        return
    raise AssertionError("Expected rejection")

def test_valid():
    order = parse_order(to_bytes(valid_order()))
    assert order.customer_id == "C-42"
    assert len(order.items) == 1

def test_duplicate_root():
    expect_rejected(
        b'{"customerId":"C-42","customerId":"C-99",'
        b'"items":[{"sku":"SKU-1","quantity":2}]}'
    )

def test_duplicate_nested():
    expect_rejected(
        b'{"customerId":"C-42",'
        b'"items":[{"sku":"SKU-1","quantity":1,"quantity":2}]}'
    )

def test_unknown_field():
    data = valid_order()
    data["approved"] = True
    expect_rejected(to_bytes(data))

def test_bool_is_not_integer():
    data = valid_order()
    data["items"][0]["quantity"] = True
    expect_rejected(to_bytes(data))

def test_wrong_numeric_shape():
    data = valid_order()
    data["items"][0]["quantity"] = 2.5
    expect_rejected(to_bytes(data))

def test_nonstandard_number():
    expect_rejected(
        b'{"customerId":"C-42",'
        b'"items":[{"sku":"SKU-1","quantity":NaN}]}'
    )

def test_invalid_utf8():
    expect_rejected(
        b'{"customerId":"C-42","items":[]}' + b'\xff'
    )

def test_utf8_bom():
    expect_rejected(b"\xef\xbb\xbf" + to_bytes(valid_order()))

def test_trailing_tokens():
    expect_rejected(to_bytes(valid_order()) + b' {"extra":true}')

def test_oversized_items():
    data = valid_order()
    data["items"] = data["items"] * 21
    expect_rejected(to_bytes(data))

def test_unpaired_surrogate_in_customer_id():
    expect_rejected(
        b'{"customerId":"\\ud800",'
        b'"items":[{"sku":"SKU-1","quantity":2}]}'
    )

def test_unsupported_top_level():
    expect_rejected(b'["not", "an", "order"]')
~~~

### 28.1. Why do these tests check what matters?

- `reject_duplicate_members` preserves duplicate awareness **before** creating dicts.
- `strict_int`/`strict_decimal` and field checks separate numeric grammar from business types.
- BOM and invalid UTF-8 tests verify decoding policies.
- Root shape and unknown fields are verified after data-only parsing.
- Cases with Unicode escapes, numbers, and arrays require zero code-execution hooks.

### 28.2. Additional tests at the integration layer

- The app returns contract-compliant error codes/messages without raw stack traces.
- API body caps apply **before** loading the full body.
- Gateway and backend both reject duplicate keys and invalid encodings.
- On rejected payloads, spies/mocks confirm **zero DB writes** and zero outbound requests.
- Business services look up customers only via **actor-constrained queries**.
- Queue workers do not run weaker decoders than the ingress endpoint.

### 28.3. Bounded property-based testing

Use generators producing JSON trees with max depth, node counts, byte limits, and whitespace/key-order variations to surface parse discrepancies. Never generate unbounded nesting or numeric tokens: test harnesses themselves can exhaust resources. When differential-testing two parsers, compare **accept/reject decisions plus security-critical values**, not merely final JSON serialization.

## 29. Rollout process for a strict parser policy

### Step 1 — Inventory consumers and producers

Catalog mobile/web clients, API partners, CDN/WAFs, application gateways, microservices, queue workers, and batch jobs exchanging JSON. Record **runtimes and parser libraries/versions/options** at each hop.

### Step 2 — Define an accepted-message profile

Lock down grammar, encoding, media type, duplicate-key policy, number representations, root shape, unknown-field policy, and max body/depth/string/array limits. Document compatibility explicitly for older API versions or legacy clients.

### Step 3 — Enforce at entry points and backends

Apply HTTP ingress limits, reject unsupported content encodings/media types, run strict JSON parsing, schema/DTO validation, and backend business authorization. **Never delegate all validation to a WAF.**

### Step 4 — Prefer rejecting ambiguity

Especially for duplicate keys, numeric coercion, malformed encoding, and unknown identity fields, avoid auto-repairing and forwarding a modified representation that another tier might read differently.

### Step 5 — Eliminate dynamic object construction

Map strictly to approved DTOs/subtypes. Never let inputs send `className`/`handler` to invoke arbitrary runtime code. Never deep-merge arbitrary user fields into privileged entities.

### Step 6 — Run compatibility tests

Identify clients sending legacy JSON extensions, duplicate keys, or wrong types. Fix clients to meet the contract; if a migration window is needed, use a controlled version/endpoint **without creating a bypass for the same business action**.

### Step 7 — Canary, metrics, and rollback

Monitor parse error rates, latency, body-size distributions, rejected duplicates, and legitimate client compatibility. A rollback must never re-open dangerous parser leniency across all routes just to reduce 4xx counts.

### Step 8 — Retest on upgrades

Upgrading Node/Express, Python, Jackson, Go, .NET, PHP, gateways/WAFs, or JSON Schema validators can change defaults, alias resolution, depth limits, or duplicate handling. Re-run the **contract + parser differential + authorization regression suite**.

## 30. Common misconceptions

**"Valid JSON means safe data."** No. Parsers only return syntactically valid data; business rules, authz, and downstream sinks still need checks.

**"Enabling strict mode rejects all duplicate keys."** Not by default. For example, Express `strict: true` mainly restricts top-level JSON types; duplicate detection requires separate support.

**"Checking `Object.keys` after parsing detects duplicates."** No. The parser may already have overwritten earlier occurrences.

**"JSON object member names are case-insensitive."** No. JSON names are exact strings; some mappers bind case-insensitively, so policies must be explicit.

**"String `"123"` is a number because the backend can cast it."** Not under JSON grammar. An API may intentionally coerce, yet one tier must not coerce silently while another does not.

**"`NaN` and `Infinity` are standard JSON numbers."** No. Some parsers allow them as extensions; reject them unless explicitly contracted.

**"All JSON integers keep precision in JavaScript `Number`."** No. Large integers lose precision; use string IDs or exact numeric types.

**"JSON-escaped newlines cannot cause CRLF/log injection."** No. Post-parse, `\n` in JSON source becomes a real newline requiring sink validation.

**"JSON parsing itself triggers prototype pollution on `__proto__`."** Not by default. Risk usually occurs in **dynamic merge/path assignment** post-parse.

**"Bodies smaller than the `Content-Length` limit cannot cause DoS."** No. Decompression, deep nesting, high token counts, and downstream work can still overwhelm resources.

**"Enforcing max array length after parsing bounds parser memory."** No. Objects may be allocated before the application checks the count.

**"A 1 MB body cap alone is enough."** No. Small inputs can still carry extreme depth/complexity; quotas need multiple dimensions.

**"Rejecting comments and trailing commas breaks standard JSON."** No. They are outside strict JSON grammar.

**"JSON Schema catches duplicate keys even after the parser overwrote them."** No. Schemas inspect only what the parser returns.

**"Using JSON Schema `pattern` always prevents ReDoS."** No. Regex engines and pattern complexity must be reviewed alongside input limits.

**"Checking `Content-Type` alone proves the bytes are safe."** No. `Content-Type` is client metadata; check bodies, decode strictly, and validate.

**"The WAF's JSON parser already checked it, so the backend doesn't have to."** No. The backend enforces permissions and may run a different parser; alignment and fail-closed checks are still needed.

**"Sorting object keys and calling `JSON.stringify` suffices for cross-language signing."** No. Numbers, Unicode, escapes, duplicates, and canonicalization rules must also align.

**"HMAC makes JSON data automatically business-valid."** No. HMAC authenticates bytes per protocol; it does not verify schemas, tenants, or permissions.

**"Truncation makes input safer."** Not by default. Truncation can let a valid prefix mask an invalid suffix.

**"JSON Patch can update any field the DTO defines."** No. Patch paths and operations must sit inside field/action allowlists alongside authz.

**"A parser exception guarantees zero side effects."** Not if the app already executed part of a job/batch before hitting the error; atomicity and tests are required.

**"Data from an internal queue needs no validation."** No. Stored data may originate from low-privilege users or compromised producers.

**"Changing parser versions doesn't need security regression testing."** No. Defaults and coercion behaviors change; re-test the profile.

## 31. Pre-merge checklist

1. **Trust boundary:** Which producers/clients can control incoming JSON bytes?
2. **Topology:** Which parsers do gateway, WAF, backend, and workers run?
3. **Media type:** Does the endpoint accept only approved `application/json`/`+json` variants?
4. **Charset:** Are UTF-8 rules, invalid byte rejection, and BOM policies explicit?
5. **Content-Encoding:** Are compressed bodies rejected or bounded post-decompression?
6. **HTTP bytes:** Is there an ingress body limit prior to allocation?
7. **Top-level shape:** Are object/array/scalar roots restricted per endpoint?
8. **Single document:** Are trailing tokens and concatenated JSON rejected?
9. **Grammar strictness:** Are comments, trailing commas, single quotes, and unquoted keys blocked?
10. **Duplicates:** Are duplicate members at every depth rejected or governed by explicit policy?
11. **Key casing:** Do mappers avoid off-contract alias collisions?
12. **Unicode keys:** Do normalization/escaped keys avoid parser differentials?
13. **Numbers:** Are `NaN`/`Infinity` rejected, integer precision preserved, and decimal ranges checked?
14. **Bool/int:** Are booleans prevented from passing as integers, and strings from passing as numbers?
15. **Depth:** Does the parser enforce an appropriate hard max nesting depth?
16. **Tokens:** Are max nodes/members and collection item counts bounded?
17. **Strings:** Are field lengths, control characters, and unpaired surrogate policies enforced?
18. **Unknown fields:** Do DTOs block overposting, keeping owner/role/tenant server-owned?
19. **Type binding:** Are arbitrary classes, imports, and constructors blocked from JSON metadata?
20. **Prototype keys:** Are arbitrary keys kept out of merges into privileged objects?
21. **Schema:** Are required/null/enum/range/`additionalProperties` matched to the right dialect version?
22. **Remote refs:** Does JSON Schema `$ref` resolution enforce SSRF/network policies?
23. **Authorization:** Are referenced IDs looked up scoped by actor/tenant/resource?
24. **SQL/HTML/shell:** Are values parameterized/encoded for every downstream interpreter?
25. **PATCH:** Do patch ops/paths/null semantics have dedicated contracts and allowlists?
26. **Signing:** Are raw bytes vs. canonical JSON handled consistently?
27. **Caching:** Do cache keys incorporate tenant/user/privacy policies?
28. **Streaming:** Do NDJSON/array batches enforce per-record/total quotas and backpressure?
29. **Atomicity:** Do invalid batches avoid off-contract partial writes?
30. **Failure mode:** Do parser errors fail closed rather than falling back to permissive parsers or `eval`?
31. **Logging:** Do logs avoid raw secrets, log forging, and unbounded object dumps?
32. **Monitoring:** Are reason codes, rejections, latency, memory, and queue metrics tracked?
33. **Regression:** Do tests cover duplicates, invalid UTF-8, big ints, null, quotas, and cross-tenant checks?
34. **Upgrades:** Are contract tests re-run on parser/runtime/gateway updates?
35. **Ownership:** Do endpoint profiles, serializer configs, and exceptions have clear owner reviews?

## 32. Self-assessment questions

**Question 1.** Why is JSON parser configuration a security concern?

**Answer:** Because parser options determine which objects/values data becomes. Duplicate keys, numeric coercion, encoding, and resource limits can make gateways and backends disagree or trigger DoS.

**Question 2.** If `JSON.parse` returns an object with one `role` key, is it guaranteed the raw JSON had no duplicate `role`?

**Answer:** No. The parser may have overwritten an earlier occurrence; duplicates must be checked at the **parsing/tokenization stage**, not on the post-parse object.

**Question 3.** Is `NaN` a standard JSON number?

**Answer:** No. It is a non-standard extension accepted by some libraries; strict public APIs should reject it unless explicitly contracted.

**Question 4.** Why can using JavaScript `Number` for a large invoice ID be dangerous?

**Answer:** Binary64 does not preserve all large integers accurately. If an ID rounds, lookups or authorization checks can hit the wrong record. Use string IDs or exact numeric types.

**Question 5.** Does a 2 KB body still need a depth limit?

**Answer:** Yes. Small bodies can still nest deeply or exploit aliases/transformations in other formats; depth, nodes, work, and bytes are separate budgets.

**Question 6.** Does JSON Schema replace duplicate-key rejection?

**Answer:** No. Once the parser discards duplicates, schemas cannot recover raw occurrences; parser-level detection is required.

**Question 7.** Does `JSON.parse('{"__proto__":...}')` automatically pollute global prototypes?

**Answer:** Not by default. Risk usually arises during **dynamic merge/assignment/path handling** post-parse. The primary defense is exact DTO field allowlists and avoiding deep merges of arbitrary properties.

**Question 8.** If a valid JSON request contains a regex-valid `customerId`, is placing the order authorized?

**Answer:** Not yet. The backend must authenticate the actor, look up the customer scoped by tenant/permissions, and enforce business rules before side effects.

**Question 9.** Why is checking compressed body size at the gateway insufficient?

**Answer:** Small compressed payloads can inflate dramatically upon decompression. Cap max expanded size as well as parser/resource budgets.

**Question 10.** If verifying an HMAC computed over raw JSON body bytes, may you parse and re-stringify before verifying?

**Answer:** Not by default. When signing raw bytes, verify those exact bytes. When using canonical JSON, all parties must share the exact canonicalization spec and policies for numbers, Unicode, and duplicate keys.

**Question 11.** Why is Go's `DisallowUnknownFields` insufficient for a strict JSON profile?

**Answer:** It does not automatically reject duplicate keys, enforce exact casing in all cases, or perform business authorization. Additional parser/contract checks are needed.

**Question 12.** Which test proves invalid JSON inputs cause zero side effects?

**Answer:** Sending malformed/duplicate/unauthorized bodies through the real API path, verifying the proper error response, and using spies/mocks to confirm zero DB writes, emails, or outbound service calls.

## 33. Key takeaways

**JSON parser configuration is the first line of defense when APIs turn untrusted bytes into data.** Choices around grammar strictness, duplicate keys, numeric types, UTF-8, Unicode, Content-Type/Encoding, depth/tokens/bytes, and object binding dictate whether every tier understands the exact same message.

**Primary strategy:** define an accepted JSON profile; reject ambiguous or over-budget inputs **before allocating large objects**; deploy parsers with the required strictness capabilities; validate exact DTO/schema fields; enforce actor/tenant/resource authorization; and use safe APIs, parameter binding, and output encoding at every downstream interpreter. JSON Schema, WAFs, HMACs, rate limits, and worker isolation are **complementary layers**, never substitutes for the remaining trust boundaries.

This embodies the core principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **low-trust data must never dictate the syntax, interpretation, permissions, or resource budgets of the system**. A request is accepted only when every layer—from HTTP through the JSON parser to the domain action—protects the exact same intended object.
