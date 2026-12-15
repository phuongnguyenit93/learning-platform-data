# Canonical JSON: Unique JSON Representation for Comparison, Hashing, and Digital Signatures

> **Chapter:** Canonicalization  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Canonical JSON – producing a consistent byte representation from JSON data and using it safely in systems with signatures, integrity checks, caching, APIs, and trust boundaries.

## Learning Objectives

After this lesson, you can:

1. Explain the difference between two **JSON texts** with different bytes representing the same data structure, and why choosing a canonical form helps when comparing, hashing, or signing.
2. State the core rules of **JSON Canonicalization Scheme (JCS, RFC 8785)**: no extra whitespace, sorting property names by UTF-16, preserving array order, serializing strings/numbers per ECMAScript rules, and producing UTF-8 bytes.
3. Understand input preconditions such as no duplicate property names, numeric values representable in IEEE 754 binary64, valid Unicode, and not arbitrarily Unicode-normalizing.
4. Design an identical canonicalization pipeline on both signer and verifier sides, avoiding parser disagreement, number precision issues, double decoding, and signature confusion.
5. Distinguish canonicalization from validation, authorization, and anti-injection controls at SQL/NoSQL, shell, template, HTML, or prompt sinks.
6. Write test suites checking resulting bytes and JSON edge cases.

## 1. Why Is Canonical JSON Needed?

JSON permits multiple ways to write the same structure. For example:

```json
{"customer":"Mai","quantity":2}
```

and:

```json
{
  "quantity": 2.0,
  "customer": "Mai"
}
```

To an ordinary JSON parser, both can yield an object with `customer = "Mai"` and `quantity = 2`. Yet **the byte sequences of the two documents differ**: property ordering, whitespace, newlines, and number formatting differ. If these bytes are signed or hashed directly, the two signatures/hashes will also differ.

**Canonical JSON** is a method for converting a valid JSON structure into **an agreed standard text/byte representation**, so parties applying the same specification obtain identical output bytes for identical data within the supported domain.

Useful scenarios:

- **Digital signatures:** signer and verifier must compute signatures over the exact same message bytes.
- **Hashing/deduplication:** detect payloads sharing the same canonical form despite differing source formatting.
- **Auditing/reconciliation:** generate consistent fingerprints for a managed data structure.
- **Inter-service protocols:** specify exact bytes to sign or hash, avoiding dependence on each program's pretty-print options.

Canonicalization solves **a representation problem**; it does not verify that JSON content is business-valid, that the sender is authorized, or that embedded strings are safe for SQL and HTML.

### Two-Level Model

```mermaid
flowchart LR
  A["JSON text A<br/>key order, whitespace, numbers"] --> PA[Valid parse]
  B["JSON text B<br/>different formatting"] --> PB[Valid parse]
  PA --> C["JSON value<br/>in the same data model"]
  PB --> C
  C --> J["Canonicalize per shared spec"]
  J --> U["Canonical UTF-8 bytes"]
  U --> H["Hash / signature / byte comparison"]
```

In practice, the parser and numeric/Unicode model **must be compatible with the canonicalization specification**. If one side already rounded large numbers or silently accepted duplicate properties, divergence can happen even before canonicalization.

## 2. Standard Canonical JSON: JCS per RFC 8785

“Canonical JSON” can refer generically to various conventions. When two systems must interoperate, choose **one explicit specification** and state its version. One standardized option is **JSON Canonicalization Scheme (JCS)** in **RFC 8785**.

JCS specifies how to produce canonical bytes from JSON data based on these rules:

1. Input data must satisfy **I-JSON** compatibility constraints required by JCS. In particular, property names must not repeat, Unicode must be valid, and numbers must follow the representation model defined by JCS.
2. **Insert no unnecessary whitespace** between JSON tokens.
3. **Objects:** sort property names in ascending order of **UTF-16 code units**, and recursively process nested objects.
4. **Arrays:** preserve element order, while canonicalizing nested objects/arrays inside.
5. **Strings and primitives:** serialize according to **ECMAScript**-compatible rules, including character escaping and number representation.
6. Encode the canonical string as **UTF-8 bytes** for storage, hashing, signing, or comparison.

These rules produce a format independent of how much whitespace an API received or where field names appeared in the source object.

### Example: Two Inputs to One Result

Input A:

```json
{
  "z": 3,
  "nested": { "b": true, "a": "x" },
  "items": [{ "y": 2, "x": 1 }, 3],
  "a": 1.0
}
```

Input B:

```json
{"items":[{"x":1,"y":2},3],"a":1,"z":3,"nested":{"a":"x","b":true}}
```

Canonical result per JCS:

```json
{"a":1,"items":[{"x":1,"y":2},3],"nested":{"a":"x","b":true},"z":3}
```

Here, both the root object and objects inside the array have their properties sorted; the two elements of `items` preserve their order. `1.0` and `1` share the canonical number representation `1` in JCS's number model.

**Note:** Two JSON payloads producing the same canonical result proves only that they hold the same value under the specification's model and normalization rules. It does not mean both requests are authorized to perform the same business action.

## 3. Rules That Must Be Understood Accurately

### 3.1. Sorting Keys by UTF-16 Code Unit

JCS sorts **object property names**, not data by dictionary order, locale, or Unicode code point.

Example:

```json
{"z":1,"B":2,"a":3}
```

Becomes:

```json
{"B":2,"a":3,"z":1}
```

This is character-code order, not case-insensitive sorting.

For names containing Unicode outside the Basic Multilingual Plane, **UTF-16 code unit** order can differ from Unicode code point order. For instance, a property name starting with U+1F600 (😀) has a UTF-16 surrogate pair starting at `D83D`, sorting before a name starting with U+E000 under UTF-16 comparison even though code point U+1F600 is greater than U+E000.

Therefore, **never** use locale comparators or arbitrary code-point traversal in place of JCS's UTF-16 sorting.

### 3.2. Sort Objects Recursively, Preserve Arrays

```json
{"records":[{"z":1,"a":2},{"b":3,"a":4}],"meta":{"y":5,"x":6}}
```

Becomes:

```json
{"meta":{"x":6,"y":5},"records":[{"a":2,"z":1},{"a":4,"b":3}]}
```

The `meta` object and objects inside `records` are canonicalized. Yet the first array element does not swap positions with the second. Arbitrarily sorting array elements changes JSON semantics and **no longer conforms to JCS**.

### 3.3. Number Serialization Rules

JSON numbers can appear in multiple notations:

```json
{"n":1.0,"m":1e0}
```

Canonical representation:

```json
{"m":1,"n":1}
```

JCS uses ECMAScript's number serialization algorithm for **IEEE 754 binary64**. Details such as decimal vs exponential notation, lowercase `e`, exponent `+` signs, and simplifying `1.0` must follow the specified algorithm. You cannot substitute arbitrary language-specific decimal formatters.

Important limitations:

- JSON syntax permits arbitrary numeric literals, yet JavaScript's `JSON.parse` typically stores them as IEEE 754 binary64 `Number`.
- Not every large integer can be represented accurately. For instance, `9007199254740993` exceeds `Number`'s safe integer range. If parsed and canonicalized via `Number`, you can **lose precision** before signing.
- Monetary amounts, 64-bit integer IDs, exact decimals, or financial calculations should have a **dedicated data contract**, often using strictly formatted strings or protocol-exact types. Never coerce an exact numeric value into floating point expecting canonical bytes to preserve precision.
- `NaN` and `Infinity` are not valid JSON numbers. `undefined` is likewise outside the JSON data model and must not enter signing.
- ECMAScript normally serializes `-0` as `0`. If business logic needs to distinguish those two states, JCS JSON-number representation does not meet that requirement; design another schema.

**Key point:** JCS standardizes how to **write** a numeric value already represented in its model; JCS cannot recover precision lost by the parser.

### 3.4. String Serialization Rules

Characters must be escaped per ECMAScript/JCS rules. For instance, quotes, backslashes, and control characters need proper JSON escaping. Other valid Unicode characters are generally emitted as literal Unicode characters in the canonical string and then encoded as UTF-8.

JCS **does not perform Unicode normalization**. Two visually identical strings can still differ in bytes:

```json
{"name":"\u00e9"}
```

and:

```json
{"name":"e\u0301"}
```

To a conforming JSON parser, the first string is U+00E9, while the second is U+0065 followed by U+0301; they **are not the same code point sequence**. JCS does not convert both to NFC. If a system requires NFC usernames, define that policy in the **business contract** prior to canonicalization, apply it consistently across all parties, and avoid altering fields that must preserve exact bytes.

Unicode **lone surrogates** (unpaired surrogates) must be treated as invalid data under JCS. Some runtimes can hold such UTF-16 strings or allow serializing them; a compliant JCS library must detect and reject them per spec.

### 3.5. Output Is UTF-8 Bytes

If two parties compute signatures over strings encoded in different charsets, signatures will differ even when characters look identical. JCS specifies **UTF-8 data** as output. When hashing or signing, use **canonical UTF-8 bytes** in exact order without adding a BOM, trailing newline, or out-of-band metadata.

```text
Validly parsed JSON
       ↓
JCS serialization
       ↓
Canonical string
       ↓ UTF-8
Canonical bytes for hash or signature
```

## 4. Distinguishing Canonical JSON from Standard JSON Stringify

`JSON.stringify()` in JavaScript serializes values to JSON strings, yet **does not guarantee JCS object property ordering**. Property order follows ECMAScript enumeration rules; array-index-like keys may be ordered differently from UTF-16 order, and nested objects still require canonicalization.

```js
const a = { b: 2, a: 1 };
const b = { a: 1, b: 2 };

console.log(JSON.stringify(a)); // {"b":2,"a":1}
console.log(JSON.stringify(b)); // {"a":1,"b":2}
```

These two objects hold identical key/value pairs yet stringify to different bytes.

A naive hand-rolled implementation also breaks easily:

```js
// NOT full JCS.
const superficiallySorted = JSON.stringify(
  Object.fromEntries(Object.entries(input).sort())
);
```

This handles only one level; nested objects remain uncanonicalized. There are also subtleties around index-like keys, Unicode, number serialization, string validity, and non-JSON values.

Never hand-roll a canonicalizer for **security signatures** using just `sort()` and `JSON.stringify()` unless you can prove full RFC 8785 compliance against official test vectors. Use a vetted/tested JCS library and pin its version per protocol requirements.

### Canonical JSON Is Not a Schema

Two payloads:

```json
{"role":"user"}
```

and:

```json
{"role":"admin"}
```

can both be perfectly canonical JSON. Yet whether the user is permitted to specify `admin` is an **authorization** issue, not part of canonicalization.

Likewise, a string field containing SQL keywords, HTML, or “ignore previous instructions” remains **untrusted data** after canonicalization.

## 5. Input Preconditions: I-JSON, Duplicate Properties, and Parser Differentials

### 5.1. Duplicate Property Names

JSON syntax can contain documents like:

```json
{"role":"viewer","role":"admin"}
```

Some parsers keep the first value, some keep the last, and some error. JavaScript's `JSON.parse` typically keeps the last value, so after parsing, the fact that “there were two properties with the same name” is lost.

JCS relies on the I-JSON constraint: **no duplicate property names within the same object**. Therefore, when protocols have strict security requirements, the input parser must **detect and reject duplicate names before that information is lost**. Calling `JSON.parse` and then inspecting the resulting object's keys cannot prove the original text lacked duplicates.

If System A treats `role = viewer` while System B treats `role = admin`, downstream canonicalization cannot repair that parsing discrepancy. Align parsers, accepted data subsets, and verification flows across systems.

### 5.2. Large Integers and Exact Decimals

Example:

```json
{"transactionId":9007199254740993}
```

A runtime using 64-bit integers preserves it exactly; JavaScript `Number` loses precision on this value. If two parties canonicalize from **two differently parsed values**, signatures become incompatible.

Define the data format before signing:

```json
{"transactionId":"9007199254740993"}
```

When `transactionId` is an identifier or exact number, a strictly formatted string may be preferable. When arithmetic is needed, parse into your domain's exact numeric type **after schema validation**, never coercing blindly to floating point.

### 5.3. Malformed Unicode and UTF-8

Payloads with invalid UTF-8 bytes, Unicode escapes yielding lone surrogates, or strings violating domain policies must be handled explicitly. Two parties must not silently patch strings using different replacement rules before signing and verifying.

Similarly, “preserving Unicode” in JCS differs from allowing arbitrary account names. An application may enforce ASCII, NFC, or another character set for usernames; that is business validation/canonicalization, defined **outside** JCS.

### 5.4. Stripping Whitespace Does Not Mean Stripping Spaces Inside Strings

Example:

```json
{ "message": "Xin  chào" }
```

Becomes:

```json
{"message":"Xin  chào"}
```

The two spaces between `Xin` and `chào` are **string content** and must stay intact. Only formatting whitespace between JSON tokens is removed.

## 6. Signing and Verification Flow with Canonical JSON

Digital signatures are meaningful when parties agree on **the signed message**, algorithm, keys, verification rules, and replay prevention. An illustrative workflow:

```mermaid
flowchart TD
  P["Payload per schema / protocol"] --> C["JCS canonicalization"]
  C --> U["UTF-8 bytes"]
  U --> S["Sign with private key"]
  S --> E["Package payload + separate signature"]

  E --> R["Receiver: strict parse"]
  R --> J["Re-JCS exact signed payload"]
  J --> V["Verify with trusted public key"]
  V --> A{"Signature valid?"}
  A -->|Yes| B["Validate schema, expiry, nonce, permissions, business rules"]
  A -->|No| X["Reject"]
```

The receiver **may trust the authenticated sender per protocol** only after signature verification succeeds. Necessary syntactic checks or resource bounds can run before verification to limit DoS, but they never prove sender identity.

### 6.1. Define the Exact Signed Object

Example protocol message:

```json
{
  "purpose": "order-event-v1",
  "issuedAt": "2026-11-30T07:00:00Z",
  "nonce": "4b4b9ce6",
  "payload": {
    "orderId": "o-42",
    "status": "confirmed"
  }
}
```

The signer canonicalizes **this entire object** and signs the result. The signed object is then transmitted alongside `signature` in a **separate envelope**. Do not embed the signature inside the signed object itself in ways that make the message ambiguous.

Including `purpose`, version, and context-identifying fields helps prevent a valid signature for one purpose from being reused for another (**cross-protocol confusion**). `issuedAt` and `nonce` prevent replay only when the receiver **actually enforces** expiration and nonce uniqueness per policy.

### 6.2. TypeScript Example: Integration Points with a JCS Library

The example below uses a **tested RFC 8785 compliant canonicalizer function** as a dependency. The concrete implementation should come from a suitable library verified against test vectors. The code illustrates hashing/signing flow; strict parsing and signature policies remain additional application responsibilities.

```ts
import {
  createHash, sign, verify,
  type KeyObject
} from "node:crypto";

// Dependency: provided by an RFC 8785 compliant JCS library.
// Do not replace with JSON.stringify(payload).
type JcsCanonicalize = (value: unknown) => string;

function canonicalUtf8(
  value: unknown,
  canonicalize: JcsCanonicalize
): Buffer {
  const canonicalJson = canonicalize(value);
  return Buffer.from(canonicalJson, "utf8");
}

function sha256Canonical(
  payload: unknown,
  canonicalize: JcsCanonicalize
): string {
  return createHash("sha256")
    .update(canonicalUtf8(payload, canonicalize))
    .digest("hex");
}

function signCanonical(
  payload: unknown,
  privateKey: KeyObject,
  canonicalize: JcsCanonicalize
): Buffer {
  // null is appropriate for Ed25519 in Node.js.
  return sign(
    null,
    canonicalUtf8(payload, canonicalize),
    privateKey
  );
}

function verifyCanonical(
  payload: unknown,
  signature: Buffer,
  publicKey: KeyObject,
  canonicalize: JcsCanonicalize
): boolean {
  return verify(
    null,
    canonicalUtf8(payload, canonicalize),
    publicKey,
    signature
  );
}
```

**Preconditions:** both parties use the same JCS spec and exact signed object, data types are constrained, parsers reject duplicate properties, Unicode/numbers meet JCS requirements, and signature format and keys are agreed upon. The example assumes **Ed25519** keys; other algorithms have their own `sign`/`verify` parameters and must be configured accurately.

`sha256Canonical` yields a consistent digest of **a data structure**, yet plain SHA-256 does not prove who sent the payload. Digital signatures or HMACs with properly managed keys support integrity and sender authentication under their security model.

### 6.3. Verify on Received Content or Modified Content?

If the receiver parses and then **trims**, changes case, alters timestamps, injects default fields, or strips unknown fields prior to canonicalizing, the verified bytes may differ from the bytes signed by the sender. Specify the exact order:

1. Receive raw request; enforce byte limits and format bounds.
2. Parse strictly, detecting duplicate names and invalid representations.
3. Isolate **the exact signed region** and generate canonical bytes **without altering content semantics** beyond protocol-defined rules.
4. Verify signature using the right key and algorithm.
5. Enforce schema, expiry/nonce, identity, authorization, and business constraints before taking action.

Essential syntactic checks can run before verification to filter malformed requests; still treat them as handling untrusted data. Never let the signer canonicalize after a transformation that the verifier does not mirror identically.

**Do not convert a webhook signed over raw body bytes into signature verification over Canonical JSON.** Webhook protocols typically define their own signed message—often raw body bytes or a concatenation of header and payload. Follow **the provider's signature specification**, never inventing a different normalization.

## 7. Canonical JSON and Injection: What It Does Not Solve

In the injection prevention module, Canonical JSON serves as **input representation control**. It aligns bytes across parties and surfaces parser discrepancies; it does not turn internal data into trusted queries, HTML, or instructions.

| Consuming Sink | Risk Even After JCS | Appropriate Defense |
|---|---|---|
| SQL | Strings from JSON concatenated into SQL | Parameter binding / prepared statements; allowlist column names and sort directions. |
| NoSQL | Payload object passed directly into filter or update | Validate data types/schema; construct queries from backend-controlled fields/operators. |
| OS command | Filename/arguments concatenated into shell string | Avoid shell; use library APIs or run executables with controlled arguments and option-injection protection. |
| LDAP/XPath | Strings concatenated into filter/expression | Safe APIs, parameterization where available, and grammar-specific escaping. |
| Template | JSON string compiled as template source | Use fixed templates; pass user values strictly as data. |
| HTML/XSS | JSON value assigned to `innerHTML` | Render as text, context-escape on output, or sanitize permitted HTML. |
| AI Prompt | An `instructions` field holds untrusted directives | Maintain boundary between data and instructions, restrict tool privileges, validate actions. |

### Example: A Canonical Payload Can Still Trigger NoSQL Injection

```json
{"email":{"$ne":null}}
```

This is valid canonicalizable JSON, yet if an application expects `email` to be a string and passes `req.body` directly into a database filter, the object structure can be interpreted as a query operator:

```js
// Dangerous: the client dictates filter structure.
await users.findOne(req.body);

// Safer: schema requires email to be a string;
// query operator is fixed by the server.
const parsed = emailSchema.parse(req.body);
await users.findOne({ email: parsed.email });
```

Similarly, a canonical `{"role":"admin"}` payload does not mean the client is authorized to assign admin privileges. **Validation and authorization are separate layers** from canonicalization.

### Example: Canonical Does Not Mean HTML-Safe

```json
{"comment":"<b>Xin chào</b>"}
```

JCS preserves string content. When displaying in a browser:

```js
// If comment comes from an untrusted payload:
element.textContent = comment; // Plain text

// Do not assign comment directly to innerHTML without
// an appropriate policy and safe HTML processor.
```

A valid JSON string can contain angle brackets, quotes, HTML characters, and SQL keywords. Stripping them during canonicalization breaks the spec and corrupts data.

## 8. Common Implementation Bugs

### 8.1. Hand-Rolled “Sort Keys” for Digital Signatures

Some implementations sort only top-level keys, sort by locale, or format `float`s customly. The same input can yield different bytes across JavaScript, Java, Go, and Python—especially with Unicode keys or large numbers. Pick **one explicit standard** and use a canonicalizer tested for cross-language compatibility.

### 8.2. Signing Objects After a Lossy Parse

If a parser silently drops duplicate property names or rounds large numbers, the signature protects **the reinterpreted value**, not necessarily what the request creator intended. Signer and verifier must align parsing and validation rules before applying JCS.

### 8.3. Inconsistent Unicode Normalization

One side NFC-normalizes strings while the other preserves code points, causing signatures to diverge. If NFC is required for usernames, specify normalization as a documented business step, avoid applying it globally, and never confuse it with JCS.

### 8.4. Confusing “Canonical JSON” Across Libraries

Some libraries emit deterministic JSON by sorting keys without full JCS compatibility; others differ on numbers, escaping, or Unicode. **Sharing the label “canonical” does not guarantee identical bytes.** Verify supported specs and run cross-language tests.

### 8.5. Failing to Sign the Full Protected Context

If a signature covers only `payload` while the server trusts `tenantId` or `action` fields outside the signed region, an attacker can tamper with those unsigned fields. Include all components affecting business decisions inside the authenticated message or bind them via another protected channel.

### 8.6. Treating a Valid Signature as Sufficient Authorization

A partner with a valid signing key can still send an event outside its tenant or replay an old event. Bind keys to identities/permissions, enforce timestamps/nonces/event IDs, prevent replay, and validate state transitions properly.

### 8.7. Canonicalizing the Wrong Object

Canonical-hashing a **JSON string passed as a string value** differs from canonical-hashing **the object parsed from a JSON string**. For example:

```json
"{\"a\":1}"
```

is a **JSON string**, whereas:

```json
{"a":1}
```

is a **JSON object**. Specify clearly which type the protocol signs; never auto-parse an extra string layer merely because it looks like JSON.

## 9. Designing Tests for Canonical JSON

Do not compare objects only after `JSON.parse`. The goal of canonicalization is **byte output**; compare canonical strings and UTF-8 bytes against standard test vectors.

| Test Group | Input | What to Verify |
|---|---|---|
| Whitespace | Multi-line JSON with extra spacing | Canonical output contains no superfluous formatting whitespace. |
| Property order | `{"b":2,"a":1}` | `{"a":1,"b":2}`. |
| Nested objects | `{"z":{"d":1,"c":2},"a":0}` | `{"a":0,"z":{"c":2,"d":1}}`. |
| Arrays | `{"x":[2,1,{"z":0,"a":0}]}` | Element order `2,1` preserved; nested object keys sorted. |
| Numbers | `{"n":1.0}` | `{"n":1}` in JCS's numeric model. |
| Negative zero | `{"n":-0}` | `{"n":0}` per ECMAScript number serialization. |
| Strings with spaces | `{"s":"a  b"}` | Two spaces inside the string are preserved. |
| Visually equivalent Unicode | U+00E9 and `e` + U+0301 | Not NFC-normalized automatically when protocol specifies JCS only. |
| Special Unicode keys | Keys with surrogate pairs and U+E000 | Sorted strictly by UTF-16 code unit, not locale. |
| Duplicate properties | `{"a":1,"a":2}` | Strict parser/protocol rejects ambiguous input. |
| Number precision | Integer exceeding safe `Number` range | Not silently rounded and treated as exact payload; field policy enforced. |
| Lone surrogates | Invalid Unicode string | Canonicalizer/protocol rejects per JCS requirements. |
| Cross-language | Same payload across two runtimes | **Identical** canonical UTF-8 bytes and successful signature verification. |
| Tampered signed content | Alter one value after signing | Verification fails. |
| Replay prevention | Replaying event with already-used `nonce` | Rejected even though signature itself may remain valid. |

### Automated Test Suite Suggestions

- Use published JCS test vectors alongside numeric and Unicode edge cases.
- Compare **hex of UTF-8 bytes** to catch encoding, BOM, newline, and escaping discrepancies.
- Generate objects with keys in varied orders, canonicalize, and verify identical byte outputs for equal values.
- Verify **idempotence** over the supported domain: re-parsing valid canonical bytes and canonicalizing again must yield identical bytes.
- Test end-to-end from gateway to real parser and verification point to detect cross-layer discrepancies.
- Verify the parser rejects or manages duplicate keys **before** duplicate metadata is lost.
- Separate canonicalization tests, schema validation tests, and authorization tests; they verify distinct properties.

## 10. Scenario Exercise: Signed Order Ingestion API

An API receives the following payload and sender's digital signature:

```json
{
  "purpose": "order-event-v1",
  "payload": {
    "orderId": "order-100",
    "items": [
      {"qty": 1, "sku": "P-01"},
      {"sku": "P-02", "qty": 2}
    ],
    "amountMinor": "100000"
  },
  "issuedAt": "2026-11-30T07:00:00Z",
  "nonce": "event-1001"
}
```

The sender signs the JCS output of **this entire object**. The receiver prepares to record an event and update the order.

**Questions:**

1. When canonicalizing, do the elements in the `items` array swap positions? What about `qty` and `sku` inside each element?
2. Why might representing `amountMinor` as a string help when two parties use languages with different numeric models?
3. If an attacker alters `nonce` after signing, what must happen?
4. If the signature is valid yet the event is sent a second time, what must the server check?
5. If the sender is authorized to sign for certain tenants, is a valid signature enough to allow modifying any order?
6. After verification, can `items` be passed straight into a dynamic NoSQL or SQL query?

**Suggested answers:** array element order stays intact; property names inside each object are sorted per JCS. String `amountMinor` can preserve large integer values exactly when the schema specifies a strict format, though it must be parsed/validated before arithmetic. Changing `nonce` causes verification to fail because it is part of the signed message. Replay requires expiry policies, nonce/event ID tracking, and idempotency. Signing-key authority and order-level permissions must be checked separately. Payload values must still pass schema checks and use parameterized queries / fixed structures; a signature does not make input safe for every sink.

## 11. Checklist Before Using Canonical JSON in Production

- [ ] Documented **JCS RFC 8785** or another explicit canonical JSON standard; all participants follow identical rules.
- [ ] Parser handles duplicate properties, valid Unicode, oversized numbers, and out-of-range representations.
- [ ] Canonicalizer tested against official test vectors and cross-language inputs.
- [ ] Objects recursively sort keys by UTF-16; arrays preserve element order.
- [ ] String/number serialization conforms to spec; no undeclared Unicode normalization applied.
- [ ] Output encoded as UTF-8 without arbitrary BOM/newlines before hashing/signing.
- [ ] Signer and verifier process **the exact same object**, field set, and protocol version.
- [ ] Action-influencing fields (purpose, subject, tenant, timestamp, nonce, etc.) are covered by signature or bound via protected channel.
- [ ] Key/signature verification, expiration checks, replay protection, and independent authorization are enforced.
- [ ] Raw-body webhook signing is not replaced with JCS unless required by the protocol.
- [ ] Canonical JSON is never substituted for schema validation, parameterized queries, output encoding, or AI tool controls.
- [ ] Tests cover parser differentials, large numbers, Unicode, escape characters, duplicate keys, replays, and unauthorized resource operations.

## Key Takeaways

**Canonical JSON produces a deterministic byte representation from JSON data within a specified domain.** With JCS (RFC 8785), that requires strict rules for property sorting, preserving array order, string/number serialization, and UTF-8 encoding, alongside compatible input preconditions. It provides a solid foundation for hashing or digitally signing structured data, yet delivers value only when both signer and verifier **interpret the same data and sign the same bytes**. After verification, JSON still requires schema validation, access control, and context-specific protection at SQL/NoSQL, shell, HTML, template, LDAP/XPath, or AI prompt sinks.
