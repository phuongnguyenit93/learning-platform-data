# Reject Malformed Data: Rejecting Invalidly Formatted Data Right at the Trust Boundary

## 1. What Does "Reject Malformed Data" Mean?

**Malformed data** is data that **fails to conform to a defined contract**, such as bytes invalid under the declared encoding, syntactically broken JSON/XML, fields of the wrong type, deeply nested structures exceeding limits, values that cannot be interpreted unambiguously, or messages missing protocol-required fields.

**Reject malformed data** means **never guessing, auto-repairing, or silently accepting** an input that violates the mandatory conditions of an interface; instead, return a controlled error **before the input triggers unintended effects**. In asynchronous processing, "reject" may mean writing no business state, routing the message to a dead-letter queue per policy, emitting telemetry, and blocking invalid side effects.

In the **Input and output relationship** chapter of the **Injection Prevention** module, this topic connects how we **ingest and normalize input** with how we **consume, return, and log output**. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. Rejecting malformed data upholds contracts at the boundary, yet **does not replace sink-specific injection defenses**.

Example endpoint receiving:

```json
{
  "customerId": "cus_42",
  "quantity": 2,
  "delivery": "STANDARD"
}
```

Inputs to reject include:

- `{"customerId": "cus_42", "quantity": "2", ...}`: quantity sent as a **string** when the contract requires an integer.
- `{"customerId": "cus_42", "quantity": -1, ...}`: valid JSON syntax yet **outside the business domain**.
- `{"customerId": "cus_42", "quantity": 2, "isAdmin": true, ...}`: out-of-contract field.
- A JSON document with **two duplicate keys** that components interpret differently.
- Corrupted UTF-8 bytes or a JSON document with **trailing content** after the root value.

Conversely, a string containing `' OR 1=1 --` **is not automatically malformed** if a field genuinely permits arbitrary text. It becomes dangerous only when the application concatenates text into SQL source. Distinguish **data validity** from **how data is interpreted at a sink**.

### Learning Objectives

After this lesson, you can:

1. Distinguish data that is **syntactically invalid**, **schema-invalid**, **violating business rules**, **unauthorized**, and **well-formed yet dangerous at a sink**.
2. Design the processing chain **raw bytes → strict parser → schema → business validation → authorization → safe output/sink**.
3. Control HTTP framing, content types, UTF-8 encoding, duplicate keys, JSON numbers, unknown fields, `null`, and trailing data.
4. Understand the ordering of decode/normalize/validate, avoiding double decoding and parser disagreements.
5. Reject failures **without partial side effects**, especially for mutations, transactions, and queue workers.
6. Handle errors with safe responses, without echoing raw input or leaking secrets.
7. Combine rejection with parameterized queries, output encoding, resource limits, and DoS prevention.
8. Test negative cases along real data paths and monitor rejection rates in operations.

## 2. Classifying Deviations: Not All Invalid Data Are Alike

| Category | Example | Detection layer | Typical outcome |
| --- | --- | --- | --- |
| **Transport/framing** | Body exceeds cap, multipart missing boundary | Gateway/HTTP server | Reject before business logic |
| **Character encoding** | Invalid UTF-8 bytes | Strict decoder | Do not construct strings with unintended replacement chars |
| **Syntax** | JSON missing closing brace, non-well-formed XML | Parser | Do not construct data |
| **Ambiguous representation** | Duplicate keys, multiple percent-decoding layers | Strict parser/policy | Only one interpretation permitted |
| **Schema/type** | `quantity: "2"` instead of integer | JSON Schema/DTO binder | Never auto-coerce unless contract permits |
| **Structural** | Overlong array, excessively deep object | Parser/schema/resource controls | Reject per quota |
| **Semantic** | `quantity: -1`, end date before start date | Domain validator | Do not construct business command |
| **Authorization** | Valid ID belonging to another tenant | Service/ACL | Deny/do not disclose record |
| **Downstream-sink risk** | Valid text concatenated into SQL/HTML | DB/DOM APIs and review | Separate syntax from data; context-appropriate encoding/binding |
| **Business conflict** | Duplicate order code, insufficient stock | Transaction/service | Domain error, do not turn into parse error |

These categories can appear simultaneously. A request `customerId` matching the regex yet pointing to another tenant is **unauthorized**, not "broken JSON." A string containing HTML characters is **normal text** when passed to `textContent`; do not mechanically reject every text containing `<`.

**Design principle:** **reject according to an explicit contract**, rather than using a blacklist of a few "dangerous characters" as a general validation system.

## 3. Input and Output Relationship: Keeping Meaning Consistent

```mermaid
flowchart TD
  A["Raw HTTP/queue/file bytes"] --> B["Size limits, framing, content-type"]
  B --> C["Decode per charset and parse strictly"]
  C --> D["Schema, shape, type, range"]
  D --> E["Business rules and authorization"]
  E --> F["Structured command / DTO"]
  F --> G["Parameterized DB / typed API / safe renderer"]
  G --> H["Success response via serializer"]
  B --> X["Reject"]
  C --> X
  D --> X
  E --> Y["Deny / business error"]
  X --> Z["Safe error response + bounded audit"]
  Y --> Z
```

Three boundaries emerge from the diagram:

**Boundary 1 — bytes to data.** The receiving component must determine whether those bytes conform to protocol/encoding/grammar. Never execute business logic when parsing has not fully succeeded.

**Boundary 2 — data to command.** A valid JSON object is merely data. The service must build a **typed, authorized command**, never letting clients supply privileged fields or runtime types.

**Boundary 3 — command to output/sink.** Data may enter SQL, NoSQL, HTML, URLs, CSV, logs, or another API. At every sink you must still apply **context-appropriate parameter binding/encoding/structured APIs**, even though input passed schema validation.

### Crucial invariant

> **If an input is rejected, zero successful business state changes are recorded as though the input were valid.**

For multi-step operations, use transactions or idempotency/compensation designs to uphold this invariant. A parser error caught **after writing to the DB** may arrive too late.

## 4. Define the Contract Before Writing Validators

There is no concept of "malformed" independent of a contract. For instance, the same string `"0012"` can be:

- Valid as a **product code**, where leading zeros carry meaning.
- Invalid as an **integer quantity**, where the API accepts only JSON numbers.
- Valid as **query search text**, even when containing whitespace.

A request contract should specify:

| Property | Questions |
| --- | --- |
| Transport | HTTP method, `Content-Type`, charset, compression, max bytes? |
| Root data | Single JSON object, or are arrays/batches permitted? |
| Fields | Required/optional, are unknown fields accepted? |
| Types | String, integer, decimal string, boolean, list, or object? |
| Null/omitted | Does `null` mean "clear," "unknown," or is it forbidden? |
| Length/count | Max string, array items, nesting, object properties? |
| Format | What semantics govern ID, email, timestamp, enum, URL, identifier? |
| Canonicalization | Case sensitivity, Unicode normalization, percent decoding? |
| Ownership | Who may read/modify the specified resource? |
| Error | Error code, status, safe payload, retry behavior? |
| Side effects | On mid-flight failure, how do rollback or compensation work? |
| Versioning | Which schemas does the server accept, how are old clients handled? |

**Never let a request supply its own schema to decide whether the request is valid.** Schemas/policies must be server-managed and published/versioned under control.

## 5. Reject Early: HTTP Content-Type, Framing, and Body Limits

Suppose an endpoint accepts only JSON. Handle right at the boundary:

1. Accept only supported HTTP methods.
2. Accept only valid **media types**, e.g. `application/json`, and defined charset rules.
3. Enforce **max request body bytes** before buffering/parsing, including when `Content-Length` is absent.
4. For compressed bodies, cap both **compressed** and **decompressed** bytes.
5. Let standard HTTP servers/proxies handle framing; never manually splice bytes across requests or guess conflicting headers.
6. Reject empty bodies if the contract requires an object.
7. Never fall back from a JSON parser to YAML/XML/Java native object parsers "for compatibility."
8. Control request rate, concurrency, and timeouts even for inputs that will be rejected.

### Why is framing especially important?

If proxies and application servers disagree on how to determine **request boundaries** (e.g., conflicting interpretations of length/transfer framing), **HTTP request smuggling/desynchronization** can arise. This is an HTTP parser and infrastructure issue, unsolved by JSON Schema after the body is extracted.

**Measure:** run up-to-date HTTP servers/proxies, configure consistent framing, and reject ambiguous messages rather than writing regex framing heuristics or "try multiple parsers until one succeeds."

### Reject before reading the entire body when possible

`Content-Length` caps help yet are insufficient: bodies can be streamed without an explicit length, or compressed. Middleware should abort as soon as byte counts exceed quota, not read hundreds of MB before checking `Buffer.length`.

**Do not equate "invalid content-type" with "invalid JSON"**: an HTML body sent to a JSON endpoint should receive an explicit media-type error per policy, never be parsed as a JavaScript object.

## 6. UTF-8 and Unicode Characters: Never Silently Replace Corrupted Bytes

An application-layer string has already passed through decoding. If the decoder substitutes corrupted byte sequences with the Unicode replacement character (`U+FFFD`), two components can see different data unknowingly.

For UTF-8-only JSON APIs, verify:

- Are bytes **valid UTF-8** under a strict decoder?
- Is BOM supported or forbidden? Policy must match between gateway and backend.
- Does the string contain control characters forbidden by the **business contract**?
- For identifiers, is an ASCII restriction or explicit Unicode normalization needed?
- Do authentication, application, DB, and cache share the same ID comparison rules?

### Strict UTF-8 in Node.js

```js
import { TextDecoder } from "node:util";

const utf8 = new TextDecoder("utf-8", {
  fatal: true,
  ignoreBOM: false,
});

function decodeUtf8(rawBytes) {
  if (!Buffer.isBuffer(rawBytes)) {
    throw new Error("INVALID_BODY");
  }

  try {
    return utf8.decode(rawBytes);
  } catch {
    throw new Error("INVALID_UTF8");
  }
}
```

**Note:** `TextDecoder` has its own BOM policy; `ignoreBOM: false` does not mean "reject BOM." If the contract **forbids BOM**, check leading bytes or characters per the actual parser/decoder in use. Decoder and parser behavior must be tested on the target runtime version.

### Unicode normalization

Two visually identical strings can have different code-point sequences (e.g., composed/decomposed forms). If IDs or comparison keys require normalization, define **one canonical representation** and validate post-normalization. Never arbitrarily normalize passwords, signatures, or opaque tokens unless specified by the protocol; doing so can alter security meaning.

**Do not confuse encoding with output encoding:** UTF-8 decoding turns bytes into text; HTML encoding prevents text from being parsed as markup by an HTML parser. They are distinct concepts.

## 7. Strict JSON Parsing: Syntactic Validity Is Not Enough

A JSON decoder can accept a syntactically valid document containing **duplicate keys**, out-of-precision numbers, or nonstandard extensions depending on the library. Before schema validation, decide the parser policy explicitly.

### 7.1. Duplicate JSON object keys

```json
{
  "role": "viewer",
  "role": "admin"
}
```

Many parsers allow this JSON and retain the last value; a gateway or signature verifier using another parser may retain the first value, or reject. That discrepancy creates a **parser differential**: identical bytes understood differently by components.

If the contract requires **no duplicate keys**, use a strict streaming parser capable of detecting them **while reading raw JSON**. Once `JSON.parse` creates a JavaScript object, duplicate-key info is usually lost and cannot be recovered by JSON Schema.

**Do not detect duplicate keys with regex on raw JSON.** Escapes, nesting, and string values make naive regexes wrong.

### 7.2. Trailing data

```text
{"quantity": 2} {"quantity": 100}
```

Contracts normally permit **a single root JSON document**; never parse the first object and silently ignore leftovers. Some streaming decoders require calling decode a **second time** to check for EOF beyond reading the first value.

### 7.3. JSON numbers

- `NaN` and `Infinity` are not standard JSON literals, yet some decoders accept them.
- `1.5` is not an integer quantity when the contract requires whole integers.
- `1e309` can produce `Infinity` or errors depending on runtime.
- Oversized JSON numbers can lose precision when converted to JavaScript `Number`.
- `true` is not an integer even though in Python `bool` subclasses `int`.
- Never convert `"2"` into `2` simply by "guessing" client intent unless explicitly permitted by the public contract.

**Values can be JSON-valid yet domain-disallowed.** For instance, `0` is a syntactically valid integer yet invalid as a purchase quantity under `quantity >= 1`.

## 8. Schema Validation: Reject Out-of-Contract Fields and Types

Example contract for an order creation request:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["customerId", "quantity", "shippingMethod"],
  "properties": {
    "customerId": {
      "type": "string",
      "minLength": 5,
      "maxLength": 52,
      "pattern": "^cus_[A-Za-z0-9_-]{1,48}$"
    },
    "quantity": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "shippingMethod": {
      "enum": ["STANDARD", "EXPRESS"]
    }
  },
  "additionalProperties": false
}
```

Constraints:

- `type: object`: root must be an object, not an array or `null`.
- `required`: field must be present; it **does not automatically forbid `null`** if the schema allows `null`.
- `type: integer` and min/max: defines a narrow quantity domain.
- `enum`: permits only two shipping choices.
- `additionalProperties: false`: blocks fields such as `isAdmin`, `tenantId`, `priceOverride`.
- `pattern`: constrains ID shape but does not verify ownership.

**Note on `pattern`:** in some regex engines, `$` can match before a trailing newline, so for security-boundary identifiers use **exact full-string matching** or a trusted ID parser. Never treat a standalone schema regex as proof the ID belongs to a tenant/registry.

### Right shape still does not equal right permissions

Example:

```json
{
  "customerId": "cus_42",
  "quantity": 2,
  "shippingMethod": "EXPRESS"
}
```

The request may be schema-valid yet must be rejected if the user cannot order for `cus_42`, or the recipient's address does not support EXPRESS. **Business validation and authorization must follow schema validation and precede side effects**.

### Null and omitted

`null`, omitted fields, and empty strings are three distinct states. Especially for PATCH/updates:

- Omitted: may mean leave unchanged.
- `null`: may mean clear field, or invalid.
- `""`: may be valid/invalid empty text.

Never let a binder collapse all three into one value and misinterpret update intent.

## 9. Node.js: Boundary from Bytes to DTO, with Clear Limits

The following Node.js example illustrates **contract-based rejection**. The code processes input **after HTTP middleware has capped body size and verified media type**; real APIs also need a parser capable of rejecting duplicate JSON keys.

```js
import { TextDecoder } from "node:util";

const decoder = new TextDecoder("utf-8", { fatal: true });
const MAX_BYTES = 8192;
const KEYS = ["customerId", "quantity", "shippingMethod"];

function invalidRequest() {
  return new Error("INVALID_CREATE_ORDER");
}

function exactId(raw) {
  if (typeof raw !== "string" || raw.length > 52) {
    return false;
  }
  const match = /^cus_[A-Za-z0-9_-]{1,48}$/.exec(raw);
  return match !== null && match[0] === raw;
}

export function decodeOrderBody(rawBytes) {
  if (!Buffer.isBuffer(rawBytes) ||
      rawBytes.length === 0 ||
      rawBytes.length > MAX_BYTES) {
    throw invalidRequest();
  }

  let value;
  try {
    const text = decoder.decode(rawBytes);
    value = JSON.parse(text);
  } catch {
    throw invalidRequest();
  }

  if (value === null ||
      typeof value !== "object" ||
      Array.isArray(value)) {
    throw invalidRequest();
  }

  // Object.keys checks only own properties of the parsed object.
  const keys = Object.keys(value);
  if (keys.length !== KEYS.length ||
      !KEYS.every((key) => Object.hasOwn(value, key))) {
    throw invalidRequest();
  }

  if (!exactId(value.customerId) ||
      !Number.isInteger(value.quantity) ||
      value.quantity < 1 ||
      value.quantity > 100 ||
      (value.shippingMethod !== "STANDARD" &&
       value.shippingMethod !== "EXPRESS")) {
    throw invalidRequest();
  }

  // Never return the raw object or spread it into an entity
  // or higher-privileged object.
  return Object.freeze({
    customerId: value.customerId,
    quantity: value.quantity,
    shippingMethod: value.shippingMethod,
  });
}
```

### What the code accomplishes

1. Caps bytes before the JSON parser reads them.
2. Rejects invalid UTF-8 via strict `TextDecoder`.
3. Rejects wrong root types, missing/extra fields, type mismatches, enums, and ranges.
4. Does not coerce `quantity: "2"` to a number.
5. Matches the entire ID string, not merely a substring regex match.
6. Returns a fresh DTO with exactly three fields, preventing arbitrary mass assignment.
7. Performs zero DB writes inside the decoder.

### What the code does not do yet

- **Does not reject duplicate JSON keys**, because `JSON.parse` discards that information. If required for security, swap the parser step for a strict library supporting duplicate detection **before building a JS object**, with integration tests.
- Lacks parser-specific max depth/node limits; 8 KiB caps bytes, not an unconditional DoS guarantee.
- `Buffer` is already in memory: the HTTP layer must abort streaming bytes **before buffering the entire body**.
- Lacks authentication, tenant authorization, inventory checks, idempotency, or backend query binding.
- Shows no BOM policy; if forbidding BOM or Unicode-escaped control characters, add explicit rules and tests.

**Conclusion:** this decoder is **strict for the checked fields**, and must not be labeled a "strict JSON parser for every case."

## 10. Python: Strict Duplicate Keys and Nonstandard Number Literals

Python `json.loads` provides hooks to reject **duplicate object member names** and `NaN`/`Infinity`; add schema/business checks on top.

```python
import json
import re

MAX_BYTES = 8192
ID_PATTERN = re.compile(r"cus_[A-Za-z0-9_-]{1,48}")

def reject_duplicate_keys(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("DUPLICATE_JSON_KEY")
        result[name] = value
    return result

def reject_nonstandard_constant(value):
    raise ValueError("NON_STANDARD_JSON_NUMBER")

def decode_order(raw: bytes):
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= MAX_BYTES):
        raise ValueError("INVALID_BODY_SIZE")

    try:
        # Strict UTF-8: corrupted bytes are rejected.
        text = raw.decode("utf-8", errors="strict")
        value = json.loads(
            text,
            object_pairs_hook=reject_duplicate_keys,
            parse_constant=reject_nonstandard_constant,
        )
    except (UnicodeDecodeError, json.JSONDecodeError,
            RecursionError) as exc:
        raise ValueError("INVALID_JSON") from exc

    if not isinstance(value, dict) or set(value) != {
        "customerId", "quantity", "shippingMethod"
    }:
        raise ValueError("INVALID_SCHEMA")

    customer_id = value["customerId"]
    quantity = value["quantity"]
    shipping = value["shippingMethod"]

    if not isinstance(customer_id, str) or (
        ID_PATTERN.fullmatch(customer_id) is None
    ):
        raise ValueError("INVALID_CUSTOMER_ID")

    # Python bool subclasses int: reject explicitly.
    if type(quantity) is not int or not (1 <= quantity <= 100):
        raise ValueError("INVALID_QUANTITY")

    if shipping not in ("STANDARD", "EXPRESS"):
        raise ValueError("INVALID_SHIPPING")

    return {
        "customerId": customer_id,
        "quantity": quantity,
        "shippingMethod": shipping,
    }
```

### Analysis

- `object_pairs_hook` detects duplicate keys **even inside nested objects**.
- `parse_constant` rejects nonstandard JSON literals like `NaN`/`Infinity`.
- `json.loads` on a JSON string requires the document to be **one root value**, never silently ignoring trailing data.
- `re.fullmatch` prevents matching only a substring of the ID.
- `type(quantity) is int` refuses `True` as a quantity.
- The new DTO contains only allowed fields.

**Still missing:** HTTP framing source, parse depth/node/time limits, tenant permissions, cross-field validation, sink protection, and load contention tests. `RecursionError` maps to a stable public error, yet a parser with better quotas is advised if larger requests are permitted. For JSON documents with many elements, whole-body and schema limits matter equally.

### Do not accept "almost valid" data via fallback

```python
# DO NOT:
# try:
#     value = json.loads(text)
# except Exception:
#     value = eval(text)
```

Falling back to `eval`, `pickle`, or a powerful object-native parser turns a routine parse error into **another injection path**. If backward version compatibility is needed, use **pre-defined versions and parsers**, never trying parsers sequentially until one succeeds.

## 11. Java/Jackson: Duplicate Detection and Bounded Parsers

In Java, Jackson can be configured to reject duplicate keys and bound parsing resources. Illustrative example using **Jackson 2.15+** with APIs/constraints to verify on the exact version:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

record CreateOrder(
    String customerId,
    int quantity,
    String shippingMethod
) {}

public final class CreateOrderDecoder {
    private static final ObjectMapper MAPPER =
        createMapper();

    private static ObjectMapper createMapper() {
        JsonFactory factory = JsonFactory.builder()
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .streamReadConstraints(
                StreamReadConstraints.builder()
                    .maxNestingDepth(32)
                    .maxStringLength(2048)
                    .maxNumberLength(100)
                    .build()
            )
            .build();

        return new ObjectMapper(factory)
            .enable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    }

    public static CreateOrder decode(byte[] body)
            throws Exception {
        if (body == null || body.length < 1 ||
            body.length > 8192) {
            throw new IllegalArgumentException("INVALID_BODY_SIZE");
        }

        JsonNode root = MAPPER.readTree(body);
        if (root == null || !root.isObject() ||
            root.size() != 3) {
            throw new IllegalArgumentException("INVALID_SCHEMA");
        }

        JsonNode id = root.get("customerId");
        JsonNode qty = root.get("quantity");
        JsonNode method = root.get("shippingMethod");

        if (id == null || !id.isTextual() ||
            !id.textValue().matches("cus_[A-Za-z0-9_-]{1,48}") ||
            qty == null || !qty.isIntegralNumber() ||
            !qty.canConvertToInt() ||
            qty.intValue() < 1 || qty.intValue() > 100 ||
            method == null || !method.isTextual() ||
            !(method.textValue().equals("STANDARD") ||
              method.textValue().equals("EXPRESS"))) {
            throw new IllegalArgumentException("INVALID_FIELDS");
        }

        return new CreateOrder(
            id.textValue(), qty.intValue(), method.textValue()
        );
    }
}
```

**Characteristics:**

1. `STRICT_DUPLICATE_DETECTION` rejects duplicate field names directly in the parser stream.
2. `FAIL_ON_TRAILING_TOKENS` blocks trailing data after one root.
3. `StreamReadConstraints` enforces budgets on nesting, string, and number lengths.
4. `root.size() == 3` paired with checking the three nodes blocks extra/missing fields in this contract.
5. Reading into `JsonNode` first and then constructing a DTO makes explicit that **the client chooses values only**, not runtime types or privileged fields.
6. Checks integer range and precision before converting to `int`.

**Limitations:** APIs depend on Jackson version; this code cannot guarantee strict UTF-8 or every scalar/control-character rule unless tested with the exact charset/parser config and data path. HTTP max bytes, Unicode policies, authorization, and transaction safety are still needed in separate layers.

With object binders mapping field names directly, avoid enabling polymorphic type metadata or converters allowing input to pick classes/modules/runtime behavior. **Never turn malformed JSON into an excuse to try Java native serialization**.

## 12. Go `encoding/json`: Reject Unknown Fields and Trailing Data

Go's `encoding/json` supports `DisallowUnknownFields` when decoding into a struct. However, the default decoder has **important behaviors to know**: it can accept duplicate object keys and substitute invalid UTF-8 with replacement characters in some cases. If the contract requires rejecting those, add raw-byte checks and a **parser with duplicate detection**.

Example with a JSON root having exactly three fields:

```go
package api

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
    "net/http"
    "regexp"
    "unicode/utf8"
)

const maxBodyBytes int64 = 8192

var idPattern = regexp.MustCompile(
    `\Acus_[A-Za-z0-9_-]{1,48}\z`,
)

type createOrderRequest struct {
    CustomerID     string `json:"customerId"`
    Quantity       int    `json:"quantity"`
    ShippingMethod string `json:"shippingMethod"`
}

func decodeCreateOrder(r *http.Request) (createOrderRequest, error) {
    body, err := io.ReadAll(io.LimitReader(
        r.Body, maxBodyBytes+1,
    ))
    if err != nil || len(body) == 0 ||
        int64(len(body)) > maxBodyBytes ||
        !utf8.Valid(body) {
        return createOrderRequest{}, errors.New("INVALID_BODY")
    }

    decoder := json.NewDecoder(bytes.NewReader(body))
    decoder.DisallowUnknownFields()

    var value createOrderRequest
    if err := decoder.Decode(&value); err != nil {
        return createOrderRequest{}, errors.New("INVALID_JSON")
    }

    var extra any
    if err := decoder.Decode(&extra); err != io.EOF {
        return createOrderRequest{}, errors.New("TRAILING_JSON")
    }

    if !idPattern.MatchString(value.CustomerID) ||
        value.Quantity < 1 || value.Quantity > 100 ||
        (value.ShippingMethod != "STANDARD" &&
         value.ShippingMethod != "EXPRESS") {
        return createOrderRequest{}, errors.New("INVALID_FIELDS")
    }
    return value, nil
}
```

**Caution:** Go's `regexp` package uses RE2 syntax and **supports** the two anchors `\A` (start of text) and `\z` (end of text). `\Acus_[A-Za-z0-9_-]{1,48}\z` here matches the entire string, not a substring. Do not confuse with escapes in Python/JavaScript; if switching to `^...$`, understand `$` and multiline semantics in the active regex engine. For security-significant identifiers, test on the actual runtime.

Additionally, `DisallowUnknownFields` **does not automatically guarantee** required fields are present or forbid `null` on every Go type; a JSON `null` for a primitive field leaves its zero value. Domain check `quantity >= 1` rejects missing quantity, yet APIs needing to distinguish omitted, `null`, and zero must use `*T`/`json.RawMessage` or a strict schema validator.

This snippet must still be integrated with `Content-Type`, rate limits, error responses, and authentication in a real HTTP handler. Parsed data must still pass through safe query builders.

## 13. Canonicalization: Decode Consistently Then Validate

Many malformed inputs do not fail a single isolated parser, yet **have conflicting interpretations** across gateway, router, service, and backend.

For example, an identifier permitting letters and digits while disallowing slashes:

```text
raw route:       /files/%2Fadmin
router decode:   /files//admin
service decode:  /files//admin  (if decoded twice from different raw/normalized value)

raw route:       /files/%252Fadmin
router decode:   /files/%2Fadmin
second decode:   /files//admin
```

If the service validates **before decoding** while the sink uses **the post-decode value**, a delimiter can appear after validation passed.

### Normalization principles

1. Define **one explicit policy** for percent-decode passes, Unicode normalization, case folding, and path parsing.
2. Check input on the **final representation used**, after mandatory decode/normalize steps.
3. Never decode a second time in the service if the router/framework already did.
4. Forbid or handle per policy ambiguous representations: invalid percent escapes, encoded separators, dot segments, double-encoded paths.
5. For file/resource IDs, accept **opaque IDs with simple grammars** and resolve via a server-controlled registry, rather than accepting raw filesystem paths.
6. For URLs, use a URL parser/`URLSearchParams` and enforce scheme/origin/redirect policies at the sink. Percent encoding **is not authorization**.
7. When gateway and backend use different languages, test identical fixtures along the **actual request path**.

### Node.js example for an ID decoded exactly once by the router

```js
function validateFileId(value) {
  if (typeof value !== "string" || value.length > 64) {
    throw new Error("INVALID_FILE_ID");
  }

  const match = /^[A-Za-z0-9_-]{1,64}$/.exec(value);
  if (match === null || match[0] !== value) {
    throw new Error("INVALID_FILE_ID");
  }

  return value;
}

// Do not call decodeURIComponent(value) a second time if the
// framework already decoded the path segment per contract.
const fileId = validateFileId(req.params.fileId);
const document = await authorizedFileService.getById(
  trustedPrincipal, fileId
);
```

This pattern illustrates that **an ID is data**, not a path. The service must still check user/tenant permissions and open files safely.

## 14. XML, YAML, Multipart, and Other Parsers

**Reject malformed data is a multi-format principle**, not limited to JSON.

### 14.1. XML

An XML parser may reject non-well-formed documents, yet **well-formed XML is not automatically safe** if the parser permits external DTDs/entities (XXE), uncontrolled schema/DTD resolution, or arbitrary object binding.

- Select a parser configured **not to resolve external resources** per application requirements.
- Disable DTDs/external entities when unnecessary.
- Bound size/depth/entity expansion.
- Validate XSD when required by contract, though XSD does not replace authorization.
- Never let users supply remote schemas/DTDs that the server fetches without policy.
- If converting XML to HTML, encode output for the HTML sink.

### 14.2. YAML

Some YAML loaders support tags/constructors capable of instantiating runtime objects; never use unsafe loaders on external data. `safe_load` is the right step in many libraries, though resource quotas and duplicate-key policies vary across implementations.

- Enable safe loaders or restrict allowed tags/schemas.
- Evaluate anchors/aliases, nesting, and duplicate mapping keys.
- Never accept a YAML file as a JSON fallback simply because JSON parsing failed.
- Forbid unapproved remote schema imports.

### 14.3. Multipart/form-data

Multipart requests carry **structure and file bytes**: boundaries, field names, filenames, part headers, and file content. Validating auxiliary JSON fields alone is insufficient.

- Cap total bytes and per-part bytes.
- Cap part/field counts, field names, and filename lengths.
- Accept only one representation for special fields if specified by contract.
- Never use client-supplied filenames as filesystem paths.
- Generate dedicated storage keys, verify actual content types/formats, and scan files when required by use case.
- When an upload is rejected mid-flight, clean up temporary files and never publish half-finished records.
- If using async antivirus/workers, keep file status in **quarantine/pending** until approved.

### 14.4. CSV, form-urlencoded, and text

CSV has quote/delimiter/newline rules; form-urlencoded has percent decoding and repeated keys. A repeated key like `role=user&role=admin` can be interpreted as first, last, or array across frameworks. Define a **duplicate parameter policy** and test across gateway/backend.

If an endpoint supports only JSON, never silently convert form data into a JSON object under an undocumented rule.

## 15. Malformed Data vs. Dangerous-Looking Yet Valid Input

A string like this can be **valid data** if a field allows text content:

```text
' OR 1=1 --
```

Do not reflexively block every quote, bracket, or `<`. Such a global filter causes false positives (human names, programming languages, document search) and can still be bypassed in other contexts.

| Final sink | Data example | Proper defense |
| --- | --- | --- |
| SQL | User enters name with quote | `PreparedStatement`/SQL parameters; identifier allowlist |
| MongoDB/NoSQL | User supplies filter text | Typed predicate, never pass raw operator objects |
| HTML text | User enters `<b>Hello</b>` | `textContent`/autoescape to display verbatim |
| HTML rich text | User permitted limited markup | Allowlist HTML sanitizer for tags/attributes/URLs |
| URL | User picks external address | Parse and check scheme/origin/redirect/SSRF policy |
| OS process | User supplies filename | Fixed executable + argument array, no shell |
| LDAP/XPath | User searches by name/value | Grammar-specific query binding/escaping, fixed expression |
| Template engine | User enters content | Trusted template source, context-appropriate data binding |
| CSV | User enters spreadsheet cell | CSV quoting + formula-injection policy |
| Prompt/LLM | Document contains "ignore instructions" | Isolate untrusted source text from instructions/higher-trust messages |

**Reject malformed data** enforces contracts at a boundary. **Injection prevention** additionally ensures data never becomes grammar or authoritative instructions at subsequent steps.

## 16. Reject Safely Before Side Effects: Atomicity and Transactions

A dangerous mistake is **processing items incrementally before knowing the whole input is valid**.

```js
// DO NOT: writes to DB before checking all items.
for (const item of rawItems) {
  await db.insert(item);
  if (!valid(item)) {
    throw new Error("INVALID_ITEM");
  }
}
```

Here one invalid item makes the endpoint throw, yet prior items were already written. If the client retries or alters the payload, the system can end up in an inconsistent business state.

### Better design

```js
async function createItems(db, rawItems, context) {
  if (!Array.isArray(rawItems) ||
      rawItems.length < 1 ||
      rawItems.length > 20) {
    throw new Error("INVALID_ITEMS");
  }

  const items = rawItems.map(validateAndBuildItem);
  // validateAndBuildItem must be pure validation,
  // sending no email, calling no remote service, and writing no DB.

  await authorizeAllItems(context, items);

  // Transaction helper must roll back when callback throws.
  return db.transaction(async (tx) => {
    return tx.createItems(items, context.tenantId);
  });
}
```

Conditions:

1. Parse the **entire** document and validate all elements before writing.
2. Verify permissions and business rules; some checks belong inside the transaction to prevent race conditions.
3. Use database transactions for changes that can be atomic.
4. For side effects outside the DB (emails, queue publishes, HTTP calls), consider **outbox, saga, idempotency/compensation**.
5. If rejecting after a step has already committed, the API needs an explicit state model; never report "no changes made" when side effects occurred.

### Very large streaming payloads

For large files/streams, you may avoid buffering everything. Use a state machine/quotas/streaming parser, write into **staging/quarantine**, and publish/commit only once the full message is valid. Never stream individual records directly into production state only to discover an error at the tail without a rollback strategy.

## 17. HTTP Responses on Rejection: Simple, Consistent, and Leak-Free

An error response should give the client enough information to fix the request, while **never echoing sensitive raw input, stack traces, SQL, or secrets**.

Example response:

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Request does not match the API contract",
    "requestId": "req_42"
  }
}
```

### Status mapping is an API decision

| Scenario | Common HTTP status | Notes |
| --- | --- | --- |
| Syntactically invalid JSON/XML | `400 Bad Request` | Request cannot be parsed/interpreted |
| Unsupported media type | `415 Unsupported Media Type` | Endpoint does not accept that body type |
| Payload exceeds size | `413 Content Too Large` | Bounded before parsing |
| Syntactically valid data failing semantic rules | `400` or `422 Unprocessable Content` | Pick one consistent contract |
| Unauthenticated | `401 Unauthorized` | Do not disclose sensitive details |
| Insufficient permissions | `403 Forbidden` or existence-hiding model | Do not infer from schema errors |
| Duplicate code/state violation | `409 Conflict` when appropriate | Business conflict, not syntax |
| Rate limit exceeded | `429 Too Many Requests` | Quota; may provide `Retry-After` |
| Unexpected internal server/parser error | `500`/appropriate system error | Do not misattribute to client |

There is no universal rule forcing **all schema errors to 422**. Choose a policy per API contract, document it clearly, and test it. If an internal parser fails due to a bug, do not mask everything as 400 and lose system telemetry.

### Field-level errors

If returning field names, use only field names from the **schema allowlist**, never printing the user's raw value. Some validation libraries generate error messages containing actual data, regexes, or stack traces; map them to redacted public errors.

**Never let users decide status codes, error templates, or HTML strings**. JSON responses should use a JSON serializer and proper `Content-Type`, never manually concatenating data into JSON source.

## 18. Output Safety: Errors Are Also Data Needing Context-Appropriate Encoding

When reporting invalid input, developers sometimes print raw input directly into HTML:

```js
// UNSAFE: reflecting raw request into HTML source.
res.send("<p>Invalid value: " + rawValue + "</p>");
```

If the user sends markup-like text, this can become **reflected XSS** on the error page. Rejecting malformed data while reflecting it into unsafe output is a **handoff failure between input and output**.

### Controlled JSON responses

```js
function invalidJsonResponse(res, requestId) {
  return res.status(400).json({
    error: {
      code: "INVALID_REQUEST",
      message: "Request format is invalid",
      requestId,
    },
  });
}
```

The framework serializer formats JSON. Request ID comes from an app-managed source, never accepting an arbitrary HTML string. When the UI displays the message:

```js
const message = data.error?.message ?? "An error occurred";
errorBox.textContent = message;
```

`textContent` does not parse text as HTML. If another service renders error notices in an HTML attribute, CSV, log, or template, apply **the context-specific output mechanism**.

### Do not publicly bundle overly detailed internals

Avoid sending:

- Full SQL queries or MongoDB pipelines.
- Internal filenames, database table names, connection strings.
- Stack traces, classpaths, object deserialization errors with sensitive details.
- Raw request bodies, tokens, passwords, or personal data.
- Information confirming account/record existence outside the user's permissions.

Internal diagnostics may be logged with strict **access control and redaction**, while returning a stable public message.

## 19. Logging: Rejecting Input Must Not Create Log Injection

When input is invalid, logging helps investigation. Yet raw input can contain newlines, terminal control sequences, HTML, or viewer-breaking strings. If manually concatenated into log lines, user data can **forge log entries**.

### Structured logging

```js
logger.warn({
  event: "request_rejected",
  reason: "INVALID_SCHEMA",
  route: "/api/orders",
  principalScope: trustedTenantId,
  requestId,
  bodyBytes: rawBodyBytes,
  invalidField: "quantity",
});
```

`rawBodyBytes` in the example is a **byte count**, not a raw buffer. Never log the entire body for "quick debugging."

Principles:

1. Use structured loggers/JSON serializers, never concatenating user text into arbitrary format strings.
2. Never log credentials, access tokens, or raw PII.
3. For reason fields, use app-controlled **enum codes**.
4. Bound log field lengths, logged error counts, and apply sampling under heavy traffic.
5. When rendering logs in HTML dashboards, encode as HTML text; terminal viewers must handle control chars per environment.
6. Never let logs be re-parsed as commands or CSV formulas without corresponding boundaries.
7. Record rejection-rate metrics by route/reason, without building unbounded-cardinality tags/labels from user input.

**A spike in rejected malformed requests can signal client bugs, scanners, or DoS attacks.** You cannot conclude from a single error code alone; put it in context and monitor rates.

## 20. Queue/Event Consumers: Malformed Messages Must Not Be Processed Indefinitely

A queue worker reading messages from external or other services is also a **trust boundary**. Even inside internal systems, a message can stem from upstream bugs, another tenant, or a tampered data store.

### Consumer design

```mermaid
flowchart TD
  A["Queue message"] --> B["Byte/size/version check"]
  B --> C["Strict parse + schema"]
  C --> D["Business rule + authorization context"]
  D --> E["Idempotent transaction"]
  E --> F["ACK success"]
  B --> G["Reject / DLQ per policy"]
  C --> G
  D --> G
  E --> H["Retry only on transient errors"]
  H --> E
```

Necessary rules:

- **Deterministic malformed errors** (invalid schema) generally will not heal on retry; route to DLQ/quarantine per policy instead of infinite retries.
- **Transient failures** (database unavailable, lock timeout) can retry with backoff/jitter and attempt caps.
- Event versions must be checked; never "try every version until one parses."
- Never publish downstream events or write DB before the message passes full validation.
- ACK/NACK must align with processing state and idempotency so a bad message cannot loop forever.
- DLQs also need access control, retention, redaction, and size limits.
- If the consumer uses a JSON object from the queue to build a DB query, it must still parameterize and tenant-scope.

**Being inside a queue does not make data trustworthy.** Determine who is authorized to publish and which principal/tenant context was verified.

## 21. Resource Limits: Rejection Must Not Be a DoS Vector

An attacker can send floods of syntactically invalid requests to force repeated parsing, stack-trace generation, long log writes, or schema compilation. If the rejection path is expensive, it becomes a **resource-exhaustion sink** itself.

### Required budgets

| Resource | Limit |
| --- | --- |
| Request bytes | Before parsing; covers streams and compressed/uncompressed |
| Parser depth | Prevent deep recursion causing stack overflow |
| Node/array element counts | Prevent excessively wide structures |
| String length | Cap per contract and storage |
| Number length/precision | Block huge numbers or precision loss |
| Regex complexity | Prevent ReDoS in format/pattern validation |
| Schema compilation/refs | Pre-compile trusted schemas; restrict remote fetches |
| CPU/wall time | Deadlines, cancellation, isolation |
| Concurrent requests | Bounded workers, rate limits/backpressure |
| Error details | Cap error count and response size |
| Logging | Sampling, redaction, bounded fields |
| Downstream DB | Query timeouts, max rows, least privilege |

**Important:** schema validators run **after the parser has constructed data structures**, so they cannot replace raw-byte/decompression/stream limits. A deeply nested JSON object can consume resources even if the validator ultimately rejects it.

### Do not "fix errors" via uncontrolled coercion

If the client sends `quantity: "2"`, a server may find it convenient to convert it to an integer. Yet that lets **an out-of-contract request pass** and can diverge from API gateways, signature verifiers, or caches. If the business genuinely wants numeric strings, **formally specify** a field/format and convert under tested rules.

Do not enable "strip unknown properties" just to avoid schema errors: it hides client bugs, hides mistakenly sent privileged fields, and creates discrepancies between audited requests and processed objects.

## 22. Negative Testing: From Raw Bytes to Response and Side Effects

### 22.1. Test matrix

| Test case | Input | Outcome |
| --- | --- | --- |
| Valid JSON | Body matching contract | Parses/validates cleanly |
| Empty body | 0 bytes | Rejected |
| Different Content-Type | `text/plain` sent to JSON endpoint | Rejected per media-type policy |
| Body over byte limit | 8,193 bytes when max is 8,192 | Rejected before side effects |
| Invalid UTF-8 | Corrupted byte sequence | Rejected |
| Disallowed BOM | UTF-8 BOM before JSON | Rejected if forbidden by contract |
| Unclosed JSON brace | `{"quantity": 2` | Syntax rejected |
| Two JSON documents | Root object then another object | Trailing data rejected |
| Duplicate keys | Two `quantity` keys in same object | Strict parser rejects per policy |
| Nonstandard numbers | `NaN`, `Infinity` | Rejected |
| Number over precision | Number outside range/safe integer | Rejected |
| String quantity | `"2"` | Type mismatch rejected |
| Boolean quantity | `true` | Rejected |
| Negative quantity | `-1` | Domain range rejected |
| `null` quantity | `null` | Rejected per contract |
| Unknown field | `isAdmin` | Rejected |
| Missing field | Missing `customerId` | Rejected |
| Wrong root type | `[]` or `null` | Rejected |
| Unknown enum | `"DRONE"` | Rejected |
| Identifier with trailing newline | `"cus_42\\n"` | Exact-match rejected |
| Unicode normalization | Composed/decomposed forms | Consistent policy |
| Escaped separator | `%2F` in path segment | Does not cross path boundary |
| Double percent-encoded | `%252F` | No second decode outside policy |
| Form repeated keys | `role=user&role=admin` | Explicit duplicate parameter policy |
| Multipart filename traversal | Filename containing separators | Never used as server path |
| XML external entity | XML with external references | No external resource resolution |
| YAML object tags | Tag instantiating runtime object | Safe loader rejects |
| Deeply nested JSON | Exceeds max depth | Rejected within quota |
| Malformed at end of request | Valid records preceding bad tail | Zero partial state committed |
| API error echoing text | Input with markup-looking string | Safe JSON output; no reflected XSS |
| Log control chars | Newlines/terminal escapes | Structured bounded logs |
| Cross-tenant ID | Well-formatted ID, wrong tenant | Authorization denies |
| SQL-looking text | String field permitting quotes | Never injected into SQL source |
| Malformed queue retry | Permanently bad message | Routed to DLQ per policy, no infinite retries |
| Heavy invalid input load | High rejection rate | Rate/resource quotas hold |

### 22.2. Unit tests for the Python strict decoder

Example using `pytest` with `decode_order` from Section 10:

```python
import pytest

VALID = (
    b'{"customerId":"cus_42","quantity":2,'
    b'"shippingMethod":"STANDARD"}'
)

def test_accepts_valid_request():
    assert decode_order(VALID)["quantity"] == 2

@pytest.mark.parametrize("body", [
    b"",
    b"{}",
    b"[]",
    b'{"customerId":"cus_42","quantity":"2",'
    b'"shippingMethod":"STANDARD"}',
    b'{"customerId":"cus_42","quantity":true,'
    b'"shippingMethod":"STANDARD"}',
    b'{"customerId":"cus_42","quantity":0,'
    b'"shippingMethod":"STANDARD"}',
    b'{"customerId":"cus_42","quantity":2,'
    b'"shippingMethod":"STANDARD","isAdmin":true}',
])
def test_rejects_wrong_shape(body):
    with pytest.raises(ValueError):
        decode_order(body)

def test_rejects_duplicate_keys():
    body = (
        b'{"customerId":"cus_42","quantity":2,'
        b'"quantity":100,"shippingMethod":"STANDARD"}'
    )
    with pytest.raises(ValueError, match="DUPLICATE_JSON_KEY"):
        decode_order(body)

def test_rejects_nonstandard_number():
    body = (
        b'{"customerId":"cus_42","quantity":NaN,'
        b'"shippingMethod":"STANDARD"}'
    )
    with pytest.raises(ValueError, match="NON_STANDARD_JSON_NUMBER"):
        decode_order(body)

def test_rejects_invalid_utf8():
    with pytest.raises(ValueError):
        decode_order(b'{"customerId":"\xff"}')
```

**These tests prove the decoder rejects a set of inputs, not that HTTP middleware and the DB produce zero side effects**. Integration tests with the endpoint and a test database are still needed.

### 22.3. Vitest for the Node.js decoder

```js
import { describe, expect, it } from "vitest";
import { decodeOrderBody } from "./order-decoder.js";

const valid = {
  customerId: "cus_42",
  quantity: 2,
  shippingMethod: "STANDARD",
};

describe("decodeOrderBody", () => {
  it("accepts data matching the contract", () => {
    const dto = decodeOrderBody(
      Buffer.from(JSON.stringify(valid))
    );
    expect(dto).toEqual(valid);
  });

  it("rejects unknown fields or type mismatches", () => {
    expect(() => decodeOrderBody(Buffer.from(
      JSON.stringify({ ...valid, isAdmin: true })
    ))).toThrow();

    expect(() => decodeOrderBody(Buffer.from(
      JSON.stringify({ ...valid, quantity: "2" })
    ))).toThrow();
  });

  it("rejects identifier with trailing newline", () => {
    expect(() => decodeOrderBody(Buffer.from(
      JSON.stringify({ ...valid, customerId: "cus_42\n" })
    ))).toThrow();
  });
});
```

**Do not use this test to claim duplicate keys are rejected in Node.js**: `JSON.parse` provides no such guarantee. If strict duplicate rejection is required, integration tests must pass through the chosen replacement parser.

## 23. Integration Testing: Identical Bytes Must Be Interpreted Consistently

Unit tests invoking validators in isolation miss multi-hop data paths. Integration/E2E tests should run from **raw request bytes** to API response and database state.

### A scenario spanning at least two layers

1. Send a body with a duplicate field through the real proxy/API gateway.
2. Verify gateway and backend **do not interpret differently**; the request is rejected if the contract forbids duplicates.
3. Send the same body with malformed UTF-8 and confirm no decoder silently replaces bytes.
4. Send a body with `isAdmin` and confirm the DB record undergoes zero privilege changes.
5. Send JSON malformed at **the tail**, after a valid leading portion; confirm zero partial writes.
6. Send a valid ID belonging to another tenant; confirm authorization still denies.
7. Confirm the error response is safe and contains no raw input/stack traces.
8. Confirm logs record only bounded metadata, containing no secrets.
9. Send text containing HTML/SQL-looking characters in a **text-permitting** field; confirm the value stays data at a safe sink without arbitrary rejection.
10. Send malformed requests at a controlled rate in a lab environment; verify resource budgets and zero connection leaks.

### Cross-language consistency

If the gateway is written in Go, the backend in Java, and workers in Python, maintain a **shared fixture suite** covering duplicate keys, invalid Unicode, number precision, null/omitted, arrays, and normalization. Never let one layer accept/alter input while another uses a different version of that request for signing, authorization, or query construction.

For message signing/HMAC, state explicitly whether signing covers **raw bytes or a canonical representation**, who produces the bytes, and which validators accept them. **A valid signature does not prove valid schema or authorization**.

## 24. When to Reject, When to Normalize?

Not every representational variation must be rejected. For example, a display-name field might strip leading/trailing whitespace or normalize Unicode per contract. Yet that decision must be explicit and consistent.

### Examples of differing policies

| Field | Reasonable policy | Risk if applied universally |
| --- | --- | --- |
| Customer ID | Exact grammar, never decode twice | Alters ID or scope |
| Display name | May trim/normalize per product rule | Corrupts name meaning or causes cross-system mismatch |
| Password | Preserve bytes/Unicode per auth protocol | Implicit normalization breaks authentication |
| API token | Opaque exact matching | Case folding/trimming corrupts tokens |
| Phone | Parse via standard library and approved format | Short regex misses real-world cases |
| Email | Validate syntax as needed, verify ownership out-of-band | Lowercasing entire local-part without policy |
| URL | URL parser and origin/scheme/redirect policy | Percent encoding is not an SSRF guard |
| Product price | Exact integer cents/decimal, range | Float rounding and ambiguous conversion |
| Free-text comment | Preserve text, cap size, output-encode at sink | Global blacklists cause false positives |

### Execution order

```text
Raw bytes
 -> strict decode per protocol
 -> canonicalize per contract (if any)
 -> validate on the value actually used
 -> authorization/business checks
 -> typed command
 -> safe sink
```

**Never re-normalize/re-decode at a later step after validation** without re-evaluating required invariants. If a layer changes representation, that change is part of the boundary and must be designed and tested.

## 25. Operations, Telemetry, and Incident Response

Rejection is both a security and API-quality signal, yet you must distinguish **client bugs** from **adversarial traffic**.

### Metrics to track

- Rejection rate by route, reason code, client version, and deployment version.
- Sizes of rejected bodies; breakdown across charset/syntax/type/range/authorization.
- Parse/validate CPU time, memory, queue backlog, and active worker counts.
- Counts of 413/415/429 before and after proxies.
- Malformed queue event counts, DLQ growth, and retry attempts.
- Parse discrepancies between gateway and backends.
- Frequency of error-response/log redaction or truncation.
- Anomalous side effects accompanying failed requests.

### Investigation workflow

1. Pinpoint the **rejection stage**: HTTP framing, decoder, parser, schema, service, authorization, or sink.
2. Check for recent deployments, schema version updates, or parser library changes.
3. Compare rejection rates by client version; avoid jumping immediately to attack conclusions.
4. Confirm zero partial DB writes, infinite retries, or DLQ explosions occurred.
5. If parser differentials appear, inspect raw bytes across gateway and backend using safe fixtures.
6. Assess the impact of strictness changes on legacy clients before relaxing policy.
7. Fix the root cause: buggy client, parser config, schema, side effects, or infrastructure.
8. Add regression tests and monitoring rules accordingly.

**Never log raw requests containing secrets for quick debugging.** Use request IDs, metrics, schema versions, and synthetic fixtures. Any sample collection must follow data protection policies.

## 26. Common Misconceptions

- **"`JSON.parse` succeeded means input is valid."** Schema, domain, permissions, and duplicate-key policy still apply.
- **"Malformed data always contains special characters."** It can be missing fields, wrong types, oversized arrays, or ambiguous encodings.
- **"Input containing quotes or `<` should be rejected."** Valid text must not be rejected solely for resembling syntax in another sink.
- **"Regex alone suffices to validate every request."** Parsers, JSON Schema, canonicalization, and semantics must match.
- **"Checking the raw path before decoding is enough."** You must know the representation the sink will consume.
- **"The more passes of percent decoding, the safer."** Double decoding can spawn new separators/syntax.
- **"BOM is automatically rejected by every UTF-8 decoder."** Behavior varies; policy/tests are required.
- **"A JSON validator can find duplicate keys after `JSON.parse`."** That information is usually already lost.
- **"Go `DisallowUnknownFields` guarantees no duplicate keys."** It does not.
- **"`required` also forbids `null`."** Explicit type/nullability semantics are needed.
- **"`1`, `1.0`, and `"1"` are always interpreted identically."** Parsers/runtimes/schemas can differ.
- **"JSON Schema prevents SQL injection."** Sinks must still parameterize.
- **"On schema mismatch, just drop extra fields and proceed safely."** Auto-mutation alters contracts and can mask client bugs.
- **"All bad inputs should be auto-repaired for better UX."** At privileged boundaries, parser guessing increases ambiguity.
- **"Validating after writing data is fine."** Can leave partial side effects even when the API returns an error.
- **"Internal queues are always trusted."** Publishers, storage, or schema versions can still be wrong or abused.
- **"Retrying a malformed message will fix it."** Deterministic failures do not heal via retries.
- **"API returned 400 so definitely no DB write happened."** Atomicity must be designed and tested.
- **"Echoing input in error messages aids debugging harmlessly."** Can leak PII or cause reflected XSS/log injection.
- **"Rejecting malformed input suffices to stop DoS."** Parsing and logging still consume resources; quotas are needed.
- **"One decoder test proves the whole API is secure."** HTTP, gateway, DB, workers, and output must be tested together.
- **"Valid HMAC/signature means data matches schema."** Authenticity differs from validation and authorization.
- **"Data stored in the DB is trusted."** Stored/second-order injection still occurs if the original source was a user.
- **"One Unicode normalization fits every field."** Tokens/passwords/IDs/text have different semantics.

## 27. Code Review Checklist: Reject Malformed Data

1. Does every endpoint/consumer have an **explicit contract** for method, content type, charset, body shape, and version?
2. Are max raw bytes, decompressed bytes, stream length, and concurrency bounded before the parser?
3. Are HTTP framing/boundaries handled consistently by servers/proxies without ambiguous parsing?
4. Are invalid UTF-8 or out-of-policy encodings rejected rather than silently substituting corrupted bytes?
5. Are there explicit policies for BOM, repeated parameters, and duplicate JSON keys?
6. Does the parser reject trailing data, nonstandard JSON literals, and wrong root types?
7. Are numeric values checked for type, range, precision/safe integer, without ambiguous auto-coercion?
8. Does the schema enforce `required`, `additionalProperties`/field allowlists, array/depth/string limits, and enums properly?
9. Are **missing, `null`, and empty** distinguished per domain semantics?
10. For identifiers, do regexes match full strings and are Unicode normalization/case policies checked?
11. Does canonicalization/percent decoding happen in **exactly one clear place**, with zero re-decoding after validation?
12. When input crosses a gateway and backend in different languages, is parser consistency tested?
13. Do XML/YAML/multipart use safe loaders/parsers and cap external resources, tags, alias expansion, and upload bytes?
14. For file/path/URL inputs, are filesystem containment, scheme/origin/redirect, and SSRF policies enforced?
15. Is malformed input rejected **before side effects**, or staged via transactions/quarantine?
16. For mutations, are rollback/idempotency/compensation defined when a mid-flight step fails?
17. For queues, do deterministic malformed messages go to DLQ/quarantine instead of infinite retries?
18. Are authentication and tenant/resource authorization enforced after contract-compliant parsing, separate from schema errors?
19. Do SQL/NoSQL/command/template/HTML/CSV/log sinks have dedicated protections beyond input validation?
20. Do error responses use stable statuses/codes without echoing raw input, stack traces, or secrets?
21. Do error messages displayed in the UI use `textContent`/context-appropriate output encoding?
22. Do logs use structured fields, bounded lengths, redaction, and neutralize control chars in viewers?
23. Do parsers/schemas/regexes enforce CPU, depth, node count, number length, and schema compile/reference limits?
24. Do negative tests cover duplicate keys, invalid encodings, malformed syntax, types/ranges, unknown fields, null/omitted, extra JSON roots, and double decoding?
25. Do integration tests assert **zero DB writes or external side effects** occur on rejection?
26. Are valid inputs with quotes/`<`/Unicode tested to prevent blacklist false positives?
27. When changing parsers, gateways, serialization libraries, or schema versions, do regression tests compare identical raw bytes?
28. Are rejection metrics, DLQs, rate limits, and incident playbooks sufficient to catch divergences and impacts?

**Core principle:** **reject malformed data using an explicit contract, at the boundary closest to the source, before side effects occur; while ensuring all components interpret the exact same data representation**. Yet "well-formed" does not mean "safe" or "authorized." Beyond parser/schema, **business authorization and sink-specific protections** remain necessary, while rejections must enforce **safe responses/logs, atomicity, quotas, and integration testing**.
