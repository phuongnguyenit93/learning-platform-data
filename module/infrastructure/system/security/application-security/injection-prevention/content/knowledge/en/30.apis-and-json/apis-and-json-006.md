# JSON number limits: bounding numeric values, precision, and processing cost in APIs

## Learning objectives

After completing this lesson, readers will be able to:

1. Distinguish **JSON numeric syntax**, mathematical values, and the actual numeric types created by parsers and runtimes.
2. Explain why `9007199254740993`, `1e400`, `0.1`, `-0`, and a very long numeric token cause **distinct problems** even though all involve JSON numbers.
3. Define **JSON number limits** across dimensions: token length, significant digits, fractional digits, exponent magnitude, value range, sign, and per-request budgets.
4. Apply **strict type checking**, `min/max` bounds, `safe integer` checks, exact decimals, and business rules for non-negativity, non-zero values, or maximum page sizes.
5. Distinguish how JavaScript/Node.js, Python, Go, and Java behave with overflow, underflow, precision, `NaN`/`Infinity`, and large integers.
6. Know when to design APIs using **schema-validated decimal strings** for money, identifiers, or large values instead of JSON numbers.
7. Understand that numeric limits defend against **resource exhaustion, business logic abuse, and type-conversion bugs**, without replacing authorization, SQL parameterization, or permission checks when numbers serve as parameters to other parsers.
8. Write unit/integration tests covering boundary values, numeric representation, pagination, monetary amounts, quantities, parser behavior, and persisted data from external systems.

This lesson belongs to the **APIs and JSON** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module investigates injection when untrusted data is interpreted as commands, queries, or executable syntax, spanning SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defenses. The direct focus here is **JSON number limits**: controlling numeric values across parser, data-type, business, and resource boundaries rather than letting assumptions about numeric types enable API abuse.

## 1. Why can a JSON number be a security issue?

An API receives a request:

~~~http
POST /api/reports/export HTTP/1.1
Content-Type: application/json

{"reportId":"report-42","pageSize":20,"copies":1}
~~~

Intended purpose: export only data the user is authorized to access, with bounded page size and copy count. If the backend fails to constrain `pageSize` or `copies`, an input can generate millions of queries or copies, overloading the DB, CPU, disk, or queue.

Another failure class: a user sends a number whose magnitude or precision exceeds what the runtime can represent; the backend rounds or casts it, then uses it as an ID, unit price, or balance. Here the issue is not necessarily **syntax injection**: it may be **integer precision loss, overflow, authorization mismatch, or business logic abuse**.

### Overall boundaries

~~~mermaid
flowchart TD
    A["HTTP/JSON bytes"] --> B["Body byte/depth limits"]
    B --> C["JSON lexical parsing"]
    C --> D["Runtime numbers / decimal representation"]
    D --> E["Schema: type + precision + range"]
    E --> F["Business invariants + authz"]
    F --> G["DB/queue/CLI/search/financial calculations"]
    G --> H["Bounded execution + safe serialization"]
~~~

Each layer asks a different question. A string being **valid JSON** does not mean the value is **represented accurately**, falls within the **permitted business domain**, or that the user is authorized to perform the corresponding action.

## 2. A JSON number is a grammar token

JSON describes a `number` with an integer part, optional fractional part, and optional exponent. Conceptual grammar:

~~~text
number = [ "-" ] int [ frac ] [ exp ]
int    = "0" | (digit1to9 *digit)
frac   = "." 1*digit
exp    = ("e" | "E") ["+" | "-"] 1*digit
~~~

Examples:

| Numeric token | JSON lexical syntax | Notes |
|---|---|---|
| `0` | Valid | Zero |
| `-0` | Valid | Negative sign in text; runtime effect depends on parser |
| `17` | Valid | Integer |
| `-17` | Valid | Negative number |
| `0.125` | Valid | Decimal |
| `2e3` | Valid | Exponent form, mathematical value 2000 |
| `1E-6` | Valid | Negative exponent |
| `1e400` | Syntactically valid | May exceed runtime floating-point range |
| `01` | Invalid | Leading zero |
| `+1` | Invalid | Leading `+` sign is outside JSON number grammar |
| `.5` | Invalid | Missing integer part before decimal point |
| `1.` | Invalid | Missing digits after decimal point |
| `1e` | Invalid | Exponent missing digits |
| `NaN` | Invalid | Not a standard JSON number literal |
| `Infinity` | Invalid | Not part of JSON |
| `0x10` | Invalid | JSON does not use hexadecimal literals |

**Distinguish pre-parse lexical form from post-parse value:** `1`, `1.0`, and `1e0` share the same mathematical value yet have distinct text representations. Once a parser builds a numeric type, the original text form may **not be preserved**.

## 3. JSON has no native `BigInt`, `Decimal`, or `int64` syntax

Standard JSON defines one **number syntax**, without mandating that every implementation use the same machine numeric type. Runtimes may choose:

- IEEE-754 binary64 floating point;
- signed/unsigned machine-bounded integers;
- arbitrary-precision integers;
- library-managed decimals/big-decimals;
- a raw numeric token preserved as text and parsed per schema.

Example:

~~~json
{
  "count": 12,
  "unitPrice": 19.99,
  "referenceId": 9007199254740993
}
~~~

In some runtimes, `referenceId` may be rounded **before** business validation runs. `unitPrice` may not be represented exactly in binary. `count` may be fine if the schema restricts it to a small range.

**An API contract must define more than the word `number`:** value range, units, precision, scale, integer vs. decimal, whether negative/zero are allowed, rounding rules, and transmission/serialization format. Never treat a library's ability to parse a token as a business specification.

## 4. JavaScript `Number` and the safe integer boundary

JavaScript `Number` is IEEE-754 binary64. For integers, the range guaranteed to represent and compare every consecutive integer accurately is:

~~~text
Number.MIN_SAFE_INTEGER = -9007199254740991
Number.MAX_SAFE_INTEGER =  9007199254740991
                     = ±(2^53 - 1)
~~~

Illustrative example in Node.js/browser:

~~~javascript
console.log(Number.MAX_SAFE_INTEGER);           // 9007199254740991
console.log(Number.isSafeInteger(42));           // true
console.log(Number.isSafeInteger(9007199254740992)); // false

const parsed = JSON.parse('{"id":9007199254740993}');
console.log(parsed.id);                         // may be 9007199254740992
console.log(Number.isSafeInteger(parsed.id));    // false
~~~

`9007199254740993` is not "invalid JSON syntax". The issue is that **JavaScript `JSON.parse` produces a `Number` and precision is already lost**. Once the parser rounds it, calling `Number.isSafeInteger(parsed.id)` cannot recover the original number.

### Risk for IDs and authorization

A large ID identifying Object A that rounds to Object B's ID can cause mismatches during lookups, audit logging, signing/checksums, or permission checks. Even if the backend rejects unsafe values after parsing, **avoid sending large numeric IDs as JSON numbers in the first place**.

Better design:

~~~json
{
  "invoiceId": "9007199254740993"
}
~~~

Client and server treat `invoiceId` as an **opaque string**, validating format, length, and permissions. If an ID requires 64-bit integer arithmetic, convert with BigInt/BigInteger in the service layer after validating the decimal string—never pass it through a JSON Number expecting every hop to preserve precision.

## 5. Decimals are not exact when using binary floats

Many decimal numbers like `0.1` and `0.2` have no exact binary64 representation. In JavaScript:

~~~javascript
console.log(0.1 + 0.2 === 0.3); // false
console.log(0.1 + 0.2);         // typically displays 0.30000000000000004
~~~

This is **floating-point representation error**, not injection and not a JSON syntax parser bug. Yet when numbers represent payments, quotas, interest rates, or prices, rounding drift causes business errors or disputes.

### Two common models

1. **Bounded integer minor units**: e.g., cents, millicents, or discrete units; verify the safe integer range of every runtime. Specify currency/exponent and bound cumulative arithmetic.
2. **Decimal string + exact decimal library**: the API accepts `"19.99"`, validates precision/scale/range, then converts to a Decimal type in the service/DB.

Example contract for a monetary amount:

~~~json
{
  "amount": "19.99",
  "currency": "USD"
}
~~~

A JSON string is no longer a numeric token, but **that is an intentional schema choice** to prevent parsers from rounding numbers before validation. It does not mean any arbitrary string is accepted: constrain lexical regex format, digit count, max decimal places, range, currency, and authorization.

## 6. Confusing numeric forms: `-0`, exponents, underflow, and overflow

| Input | Possible post-parse result | Risk |
|---|---|---|
| `-0` | Some runtimes distinguish negative zero; others drop the sign | Comparison/serialization diverges from expectations |
| `-0.0` | IEEE-754 negative zero | Special behavior during division or stringification |
| `1e400` | Binary64 runtimes may produce `Infinity` | Non-finite value enters business logic |
| `-1e400` | May become `-Infinity` | Range calculations, downstream serialization |
| `1e-9999` | May underflow to `0` | Tiny positive input interpreted as zero |
| `9.999999999999999e17` | Low digits may be lost | Precision loss |
| `999999999999999999999` | Parsed as float or big integer depending on runtime | Cross-service mismatch |

JavaScript example:

~~~javascript
const tooLarge = JSON.parse("1e400");
console.log(tooLarge === Infinity); // true in JS Number
console.log(Number.isFinite(tooLarge)); // false

console.log(JSON.stringify({ value: Infinity })); // {"value":null}
console.log(JSON.stringify({ value: NaN }));      // {"value":null}
~~~

In JavaScript, `NaN` and `Infinity` **are not valid JSON tokens**, yet **they can appear at runtime** from parse overflow or arithmetic. When stringified inside an object, non-finite values become `null` per `JSON.stringify` semantics—a dangerous mutation if the application gives `null` a distinct business meaning.

**Never treat `Number.isInteger(value)` as sufficient**: `Number.isInteger(9007199254740992)` returns `true` even though it is no longer a safe integer. Use `Number.isSafeInteger` when contracts expect small/exact integers.

## 7. JSON number length vs. value range vs. precision

A validation policy typically requires several independent thresholds:

| Limit | Example | Goal |
|---|---|---|
| **Raw numeric token bytes** | Max 32 or 64 ASCII characters | Reduce parser/CPU/memory cost |
| **Significant digits** | No more than 18 digits | Avoid excessive integer/decimal precision |
| **Fraction digits/scale** | 2 decimal places for a given currency | Match business precision |
| **Exponent magnitude** | Disallow scientific notation or cap \|exp\| | Prevent overflow/underflow and oversized work |
| **Min/max value** | `1 <= pageSize <= 100` | Block business abuse |
| **Finite only** | Reject `NaN`/`Infinity` after parsing | Prevent invalid arithmetic/serialization |
| **Integer only** | `Number.isSafeInteger` | Reject `1.5` / unsafe ints |
| **Total request bytes** | 8 KiB for that endpoint | Stop many small tokens from accumulating |
| **Array/object element count** | Max N items/batch | Limit fan-out |
| **Work budget** | Max N rows/queries/jobs | Prevent downstream overload |

The thresholds in the table are **examples**, not universal standards. Banking, reporting, IoT, and scientific APIs require different ranges and precisions.

### Why checking `min`/`max` only after parsing is not enough

If a numeric token is very long or has a huge exponent, the parser already spent resources processing it **before** application validation. If the parser rounds the value to `0` or `Infinity`, validation sees only the altered result rather than the original representation. Therefore, combine **HTTP body / parser numeric token limits** with **business schema checks on accurate values**.

## 8. Numeric token length can be a denial-of-service vector

A request can contain a numeric token made of huge numbers of digits:

~~~text
{"value": [a very long sequence of digits]}
~~~

This example illustrates **parser cost**, not a payload to stall systems. If a parser constructs an arbitrary-precision integer or decimal, conversion/multiplication/division/serialization cost can grow with length. Even if a parser produces binary64, scanning tokens, validating syntax, and buffering the body still carry cost.

### Layered controls in order

1. **Cap HTTP body bytes before parsing**: a coarse layer preventing huge requests.
2. When supported by the framework/parser, **cap numeric token length** or apply **stream parser constraints**.
3. Validate schemas and numeric values before invoking DB queries, calculations, report generation, or queues.
4. Reject tens of thousands of small numbers inside an array merely because each individual token is under max.
5. Enforce concurrency, rate, total-work, and worker memory quotas.

Never run a long regex over raw request text and call it a JSON parser: tokens like `1e400` can appear **inside a JSON string** or amid escapes/whitespace. If true lexical number constraints are needed, use a **parser supporting token-level limits** or accept decimals as schema-validated strings instead of scanning whole bodies with regex.

## 9. Syntactically valid numbers may still be business-invalid

Example pagination, ordering, and rate-tuning API:

~~~json
{
  "pageSize": 25,
  "quantity": 2,
  "retryAfterSeconds": 10
}
~~~

Appropriate rules might be:

- `pageSize`: **integer, 1–100**, disallow 0 or negatives.
- `quantity`: **integer, 1–999**, and not exceeding inventory.
- `retryAfterSeconds`: **integer, 0–300**, or server-determined.
- `year`: business-relevant year range, not an arbitrary `1e9`.
- `latitude`: finite, -90 to 90; `longitude`: finite, -180 to 180.
- `percentage`: contract-defined range, e.g., 0–100, with scale if needed.
- `money`: avoid binary float when exact decimals matter; use decimal-string schemas or integer minor units.
- `resourceId`: usually a **string ID**, not a number meant for arithmetic.

A JSON numeric token like `0` is syntactically valid yet invalid for `quantity` requiring at least 1. Conversely, `0` may be valid for `retryAfterSeconds`. **Never apply one generic "positive number" validator across all business fields.**

### Rules must match actual execution

If `pageSize=100` is valid, the backend must still query with `LIMIT 100` (or equivalent API) **right at data access**, rather than loading a million rows and slicing an array afterward. If `quantity=999` is schema-valid while inventory is 50, the transaction must enforce inventory/capability checks at write time.

## 10. JavaScript: enforcing small integers via strict types and ranges

A helper for `pageSize`:

~~~javascript
function requirePageSize(raw) {
  if (typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 1 ||
      raw > 100) {
    throw new TypeError("pageSize must be an integer from 1 to 100");
  }
  return raw;
}

console.log(requirePageSize(20)); // 20
~~~

This function rejects:

- `"20"`: JSON **string**, not a number per contract.
- `null`, `true`, arrays, objects.
- `1.5`, `0`, `-1`, `101`.
- `Infinity`, `NaN`, unsafe integers.

This validates **post-parse values**. It does **not** distinguish text `20`, `20.0`, and `2e1` if the parser turns all three into `Number(20)`. If the product genuinely requires **forbidding scientific notation at the lexical layer**, use a decimal string with its own grammar or a parser exposing raw number tokens.

### Never use `parseInt` for "sanitization"

~~~javascript
// WRONG: parseInt accepts prefixes and silently drops trailing junk.
const pageSize = parseInt(raw, 10);

console.log(parseInt("20garbage", 10)); // 20
console.log(parseInt("1e2", 10));       // 1
console.log(Number(""));               // 0
console.log(Number(true));             // 1
~~~

If the schema requires a JSON number, **never coerce strings/objects/booleans into numbers to pass checks**. If legacy clients may send numeric strings, build a string parser that validates the entire representation before conversion.

## 11. Node.js/Express: bounded pagination with JSON input

Example endpoint reading a JSON body to list reports:

~~~javascript
import express from "express";

const app = express();

app.use(express.json({
  limit: "8kb",
  strict: true
}));

app.post("/api/reports/search", async (req, res, next) => {
  let pageSize;
  try {
    // Contract: pageSize must be present and a number.
    pageSize = requirePageSize(req.body?.pageSize);
  } catch {
    return res.status(400).json({
      error: "INVALID_PAGE_SIZE"
    });
  }

  try {
    // Authentication/authorization context is verified by middleware.
    const reports = await listVisibleReports({
      principal: req.auth,
      limit: pageSize
    });
    return res.json({ reports });
  } catch (error) {
    return next(error);
  }
});
~~~

`listVisibleReports` is a hypothetical service that must actually **scope by principal/tenant** and enforce `LIMIT`/pagination in the database query. `req.auth` must come from authentication middleware, never from `tenantId` in JSON.

### Limitations of `express.json`

`limit: "8kb"` bounds the **HTTP request body**; it does not ensure individual numeric tokens are at most 32 characters or that the parser preserves precision on huge numbers. Default `JSON.parse`/Node number representation can round large integers **before** `requirePageSize` runs.

For `pageSize` bounded to 1–100, the validator rejects huge values. For precision-sensitive fields like `invoiceId` or `amount`, never parse via binary64 and expect to recover the original text.

## 12. Decimal amounts: strictly formatted strings and BigInt minor units

Suppose a payment API supports a currency with **2 decimal places** and positive non-zero amounts. Choose contract:

~~~json
{
  "amount": "1234.50",
  "currency": "USD"
}
~~~

Illustrative conditions:

1. `amount` must be a string; reject JSON numbers.
2. Only ASCII digits `0–9` and an optional dot, at most 2 fractional digits.
3. No `+`, `-`, exponent, commas, or whitespace.
4. No leading zeros except `0`.
5. Up to 7 integer digits, max 100,000,000 minor units per this example's business policy.
6. Strictly greater than zero.
7. Never convert prices to cents through binary64.

~~~javascript
// Example policy only for currencies with 2 decimal places.
const MONEY_LITERAL =
  /^(0|[1-9][0-9]{0,6})(?:\.([0-9]{1,2}))?$/;

function parseAmountToMinorUnits(raw) {
  if (typeof raw !== "string" ||
      raw.length === 0 ||
      raw.length > 10) {
    throw new TypeError("Invalid amount type or length");
  }

  const match = MONEY_LITERAL.exec(raw);
  if (!match) {
    throw new TypeError("Invalid money decimal format");
  }

  const integerPart = BigInt(match[1]);
  const fractionalPart = BigInt(
    (match[2] ?? "").padEnd(2, "0")
  );
  const cents = integerPart * 100n + fractionalPart;

  if (cents < 1n || cents > 100_000_000n) {
    throw new RangeError("Amount outside approved range");
  }
  return cents;
}

console.log(parseAmountToMinorUnits("1234.50")); // 123450n
console.log(parseAmountToMinorUnits("0.01"));    // 1n
~~~

**Note:** `"1000000.00"` equals the exact maximum and is accepted; `"1000000.01"` is validly formatted yet exceeds max minor units and is rejected. Bounding digits ensures `BigInt` is constructed only after size and grammar checks pass. To support multiple currencies, specify **per-currency scale, min/max, and rounding policies** rather than assuming every currency uses two decimal places.

### Passing results across JSON

~~~javascript
const amountMinor = parseAmountToMinorUnits("1234.50");

// JSON has no native BigInt literal.
// JSON.stringify({ amountMinor }) throws TypeError in standard JS.

const response = JSON.stringify({
  amountMinor: amountMinor.toString()
});
console.log(response); // {"amountMinor":"123450"}
~~~

Never let a service serialize BigInt as a JSON number if clients include JavaScript needing full precision. **Decimal string** contracts must be documented clearly and kept consistent across services.

## 13. Quantities and arithmetic: check multiplication before using results

Suppose `quantity` and `unitPriceMinor` are validated:

~~~javascript
function parseQuantity(raw) {
  if (typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 1 ||
      raw > 999) {
    throw new TypeError("Invalid quantity");
  }
  return raw;
}

function calculateTotalMinorUnits(rawQuantity, unitPriceMinor) {
  const quantity = parseQuantity(rawQuantity);
  if (typeof unitPriceMinor !== "bigint" ||
      unitPriceMinor < 0n) {
    throw new TypeError("Invalid unit price");
  }

  const total = BigInt(quantity) * unitPriceMinor;
  const MAX_ORDER_MINOR = 100_000_000n;
  if (total > MAX_ORDER_MINOR) {
    throw new RangeError("Order total exceeds business limit");
  }
  return total;
}
~~~

With fixed-width integer types like Java `long` or Go `int64`, **check for overflow beforehand or use checked arithmetic**. With JavaScript `BigInt`, multiplication does not wrap like fixed-width integers, yet values can grow huge, so operands and totals still need bounds.

### Validation does not replace transactions

A request with schema-valid `quantity: 2` does not prove the user has enough balance or inventory exists. Quantities, prices, discounts, and currencies must be **verified inside an authorized transaction/service**, especially when clients could modify prices or replay requests. Never trust a client-computed `totalPrice` when the backend owns pricing.

## 14. Decimal strings vs. arbitrary raw numeric strings

These representations should not be accepted blindly for a monetary field:

~~~text
"01.20"
"1.200"
"1e3"
"+12.00"
"-0.00"
" 1.50 "
"1,50"
"Infinity"
"NaN"
""
~~~

Some of these make sense in **other locales, measurement systems, or applications**, yet if the API contract mandates **ASCII decimal with a dot and scale 2**, reject them or run a **contracted conversion** in the UI before sending.

If the UI accepts localized numbers (e.g., decimal commas), convert to canonical format at the **client display layer** while the backend still validates canonical input against the API schema. Never let the backend guess locales from strings mixing dots and commas.

### Cap digits before calling numeric libraries

Crucially, never call `BigInt(raw)`, `Decimal(raw)`, or `BigDecimal(raw)` on a gigantic string and **only then** check length. Enforce length and grammar **before** allocating resources in a numeric parser.

## 15. Numeric fields used as indexes, offsets, or array sizes

An API may accept:

~~~json
{
  "offset": 100,
  "limit": 20
}
~~~

If `offset` or `limit` goes unbounded, the system may scan/sort vast numbers of rows only to discard them, allocate huge arrays or buffers, spawn external tools with excessive threads/pages, or enqueue more background jobs than quota allows.

### Bound both fields and their sum

~~~javascript
function parseWindow(rawOffset, rawLimit) {
  if (typeof rawOffset !== "number" ||
      !Number.isSafeInteger(rawOffset) ||
      rawOffset < 0 ||
      rawOffset > 10_000) {
    throw new TypeError("Invalid offset");
  }
  if (typeof rawLimit !== "number" ||
      !Number.isSafeInteger(rawLimit) ||
      rawLimit < 1 ||
      rawLimit > 100) {
    throw new TypeError("Invalid limit");
  }
  if (rawOffset + rawLimit > 10_100) {
    throw new RangeError("Window too large");
  }
  return { offset: rawOffset, limit: rawLimit };
}
~~~

Because both operands have small maxima, addition stays within `Number`'s safe range. In domains using large integers, check overflow/precision per runtime types. For large databases, **cursor-based pagination** often avoids high offset scan costs, though cursors still need authentication, length bounds, and scoping.

## 16. JSON Schema: `minimum`, `maximum`, `multipleOf`, and `integer`

JSON Schema provides keywords for numeric constraints:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "properties": {
    "pageSize": {
      "type": "integer",
      "minimum": 1,
      "maximum": 100
    },
    "discountRate": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "multipleOf": 0.01
    }
  },
  "required": ["pageSize"],
  "additionalProperties": false
}
~~~

Under JSON Schema semantics, instances like `1.0` or `1e0` have **integral mathematical values** and can satisfy `type: "integer"` in spec-compliant validators despite having a decimal point or exponent. Implementations and runtimes vary depending on number representation and libraries.

### Caveats with `multipleOf`

With **binary floating point**, `multipleOf: 0.01` can suffer rounding issues in libraries implementing it via floating-point division without tolerances. When high precision is required for money, **decimal strings + decimal/arbitrary-precision libraries** or integer minor units are easier to reason about.

**JSON Schema validators do not limit raw numeric tokens before JSON parsing.** If the parser already lost integer precision, the validator receives the altered value. Verify your actual validator settings—type coercion, defaults, removeAdditional, strict mode, custom formats, and version—never equating a schema declaration with enforcement.

## 17. Checking `NaN`, `Infinity`, and numeric coercion in JavaScript

Certain checks behave surprisingly:

~~~javascript
console.log(typeof NaN);                  // "number"
console.log(Number.isInteger(Infinity));  // false
console.log(Number.isSafeInteger(NaN));   // false
console.log(isNaN("not-a-number"));       // true due to coercion
console.log(Number.isNaN("not-a-number"));// false
console.log(Number.isFinite("10"));       // false
~~~

Use `Number.isFinite`/`Number.isSafeInteger` after checking `typeof raw === "number"`, rather than global `isFinite`/`isNaN` on arbitrary types when the contract demands strict types.

~~~javascript
function requireFinitePercentage(raw) {
  if (typeof raw !== "number" ||
      !Number.isFinite(raw) ||
      raw < 0 ||
      raw > 100) {
    throw new TypeError("Percentage outside contract");
  }
  return raw;
}
~~~

When negative zero must be excluded, add `Object.is(raw, -0)` to **reject -0 specifically**. Do not apply that arbitrarily: in some measurements `-0` carries meaning, while in typical business fields `0` and `-0` may be treated equivalently per contract.

## 18. `parseFloat`, `Number`, and unary `+` are not schema validators

Common conversion routines:

~~~javascript
parseFloat("12.5garbage"); // 12.5, ignores suffix
Number("  ");             // 0
Number(null);             // 0
Number(true);             // 1
"4" + 1;                 // "41"
4 + 1;                   // 5
~~~

Number-parsing helpers are fine in **internal code** once input format is already verified. Never run them directly on untyped JSON data just to "get a number".

### Rules for checking JSON bodies

1. Check `typeof` or schema type **first**.
2. Check finiteness and integer/precision/range per field.
3. When a field is designed as a decimal string, **check full-string grammar** before parsing with the proper library.
4. Never treat `null`, `false`, `""`, or `"10x"` as valid numbers merely because coercion yields a number.
5. Keep semantics aligned across frontend, API, DB, workers, and response serialization.

## 19. Watch out for numbers disguised as JSON objects/arrays and type coercion

Avoid:

~~~javascript
// WRONG: converts strings, booleans, and null into Numbers.
const quantity = Number(req.body.quantity);
if (quantity > 0) {
  // process...
}
~~~

Some schema validators offer **coercion modes** that convert `"20"` into `20`, or fill defaults when fields are absent. While convenient for UI forms, if the API contract relies on strict JSON types, **disable or tightly configure coercion**. In particular, never:

- Treat a JSON array `[20]` as the number 20 due to runtime coercion.
- Treat boolean `true` as the number 1.
- Turn `null` into 0.
- Turn `"1e400"` into `Infinity` and treat it as a normal number.
- Accept an arbitrary object with a `value` field and let math or database libraries cast it.

### Cross-service communication case

Service A is JavaScript, Service B is Python. A converts `9007199254740993` into an imprecise `Number`; B has arbitrary-precision `int`, yet **receives only the rounded value from A**. A stronger target type **cannot repair** precision already lost at the source. Contracts using decimal strings or precision-preserving minor units must be agreed upon upfront.

## 20. Python: `json.loads`, arbitrary-precision integers, and float overflow

Python 3's `int` supports very large values (within resource limits and implementation constraints), whereas `float` is typically binary64.

~~~python
import json
import math

large = json.loads("9007199254740993")
assert isinstance(large, int)
assert large == 9007199254740993

large_float = json.loads("1e400")
assert isinstance(large_float, float)
assert math.isinf(large_float)
~~~

**Key difference from JavaScript:** Python can keep large integers exact in `int`, yet `1e400` parses as a non-finite `float` in standard implementations. Moreover, Python `json` by default **allows non-standard constants** `NaN`, `Infinity`, and `-Infinity` even though they are outside standard JSON grammar.

~~~python
assert math.isnan(json.loads("NaN"))   # Accepted by Python json by default.
assert math.isinf(json.loads("Infinity"))

print(json.dumps({"value": math.inf}))
# By default may emit {"value": Infinity}, non-standard JSON.
~~~

To serialize compliant JSON:

~~~python
json.dumps({"value": math.inf}, allow_nan=False)
# Raises ValueError instead of emitting Infinity.
~~~

**Never equate "Python can parse it" with "RFC-valid JSON".** Strict APIs must reject non-standard constants and check finiteness after parsing.

## 21. Python: `parse_int`, `parse_float`, and `parse_constant` to inspect tokens

Python's `json.loads` provides callbacks receiving the **raw numeric token string before number creation**:

~~~python
import json
import re
from decimal import Decimal

MAX_NUM_TOKEN_CHARS = 32
MAX_INT_DIGITS = 18
MAX_EXPONENT_ABS = 18

INT_TOKEN = re.compile(r"-?(?:0|[1-9][0-9]*)\Z")
EXP_SUFFIX = re.compile(r"[eE]([+-]?)([0-9]+)\Z")


def checked_integer_token(source: str) -> int:
    if len(source) > MAX_NUM_TOKEN_CHARS:
        raise ValueError("Numeric token too long")
    if not INT_TOKEN.fullmatch(source):
        raise ValueError("Invalid integer token")
    digits = source.lstrip("-")
    if len(digits) > MAX_INT_DIGITS:
        raise ValueError("Too many integer digits")
    return int(source)


def checked_decimal_token(source: str) -> Decimal:
    if len(source) > MAX_NUM_TOKEN_CHARS:
        raise ValueError("Numeric token too long")
    suffix = EXP_SUFFIX.search(source)
    if suffix:
        exp_digits = suffix.group(2)
        # Bound exponent before converting to integer.
        if len(exp_digits) > 2:
            raise ValueError("Exponent outside policy")
        exponent = int(exp_digits)
        if suffix.group(1) == "-":
            exponent = -exponent
        if abs(exponent) > MAX_EXPONENT_ABS:
            raise ValueError("Exponent outside policy")
    # json parser already verified lexical JSON number before this hook.
    return Decimal(source)


def reject_non_json_constant(source: str):
    raise ValueError("Non-standard numeric constant: rejected")


def strict_json_loads(raw_text: str):
    if not isinstance(raw_text, str):
        raise TypeError("JSON text must be a string")
    if len(raw_text.encode("utf-8")) > 8192:
        raise ValueError("JSON body too large")
    return json.loads(
        raw_text,
        parse_int=checked_integer_token,
        parse_float=checked_decimal_token,
        parse_constant=reject_non_json_constant,
    )
~~~

This function is an **illustrative parser configuration**, not a complete API limit set: body byte caps, nesting depth, object member counts, array counts, concurrent requests, and business ranges are still needed at ingress/schema. When reading raw HTTP bytes, bound **raw bytes before UTF-8 decoding** to avoid wasting memory decoding oversized bodies.

### Hook behavior

- `parse_int` receives tokens formatted as JSON integers.
- `parse_float` receives tokens containing a fractional part or exponent.
- `parse_constant` is called for `NaN`, `Infinity`, and `-Infinity` in Python's JSON implementation; the callback rejects them.
- `Decimal(source)` preserves base-10 decimal values without silently rounding to float.

Recent Python versions include a default **digit limit on `int` string conversion**; never rely solely on that runtime limit. `MAX_INT_DIGITS` and body-size policies are testable, consistent application contracts.

### Preventing subsequent exponent abuse

Capping exponents at the parser does not automatically bound **all `Decimal` arithmetic**. If subsequent code runs `quantize`, `10 ** exponent`, or formats millions of digits, check **precision/scale, range, and operation budgets** first. A valid `Decimal` is not a license for unbounded computation.

## 22. Python: distinguishing bool from int and avoiding `float` for money

In Python, `bool` subclasses `int`:

~~~python
assert isinstance(True, int) is True
assert isinstance(True, bool) is True
~~~

Therefore:

~~~python
def parse_page_size(raw):
    # type(...) is int rejects True/False.
    if type(raw) is not int or not 1 <= raw <= 100:
        raise ValueError("page_size must be an integer from 1 to 100")
    return raw
~~~

If the contract genuinely permits `Decimal("20")` after using `parse_float=Decimal`, write explicit logic (e.g., checking for an integral decimal value) instead of silently calling `int(raw)` and truncating fractions. With `strict_json_loads` in Section 21, token `20.0` yields `Decimal` rather than `int`, so the function above intentionally **accepts only integer tokens** per Python representation.

### Decimal strings for amounts

~~~python
import re
from decimal import Decimal

AMOUNT_LITERAL = re.compile(
    r"(?:0|[1-9][0-9]{0,6})(?:\.[0-9]{1,2})?\Z"
)


def parse_amount(raw: str) -> Decimal:
    if not isinstance(raw, str) or len(raw) > 10:
        raise ValueError("Invalid amount type or size")
    if not AMOUNT_LITERAL.fullmatch(raw):
        raise ValueError("Invalid amount format")

    amount = Decimal(raw)
    if amount <= Decimal("0") or amount > Decimal("1000000.00"):
        raise ValueError("Amount outside approved range")
    return amount
~~~

`Decimal("0.1")` stores an exact decimal representation; `Decimal(0.1)` constructs a decimal from an **already imprecise binary float**, so monetary inputs should arrive as **strings** and initialize `Decimal` directly from validated strings. The example ceiling corresponds to 1,000,000 currency units and must be tuned to your business/currency.

## 23. Go: `encoding/json` with float64, int64, and `UseNumber`

In Go, unmarshaling JSON into `interface{}` / untyped maps without `UseNumber` turns JSON numeric values into `float64`. This introduces the same precision risk as JavaScript for large integers.

~~~go
package main

import (
    "encoding/json"
    "fmt"
)

func demonstrateNumber() error {
    var data map[string]any
    if err := json.Unmarshal(
        []byte(`{"id":9007199254740993}`),
        &data,
    ); err != nil {
        return err
    }

    value := data["id"]
    fmt.Printf("%T\n", value) // float64
    return nil
}
~~~

Conversely, when the schema specifies integer fields within `int64`, decode directly into a **typed struct** instead of an arbitrary map. When you need to preserve the raw numeric representation or parse big integers/decimals afterward, call `Decoder.UseNumber()` to obtain `json.Number`.

### A `UseNumber` example

~~~go
import (
    "encoding/json"
    "strings"
)

func parseUntypedWithoutFloatLoss() error {
    decoder := json.NewDecoder(strings.NewReader(
        `{"id":9007199254740993}`,
    ))
    decoder.UseNumber()

    var data map[string]any
    if err := decoder.Decode(&data); err != nil {
        return err
    }

    rawNumber := data["id"].(json.Number)
    _ = rawNumber.String() // "9007199254740993"
    // Next, parse per contract, e.g., big.Int and range check.
    return nil
}
~~~

`json.Number` preserves the **numeric token string from JSON** along this decode path; it does not mean the value has passed authorization, length limits, ranges, or precision checks. Never call `Float64()` if the goal is preserving large integer IDs accurately. For IDs in new APIs, **string types** are simpler and more interoperable.

## 24. Go: body-size limits, typed structs, and exact ranges

Example Go HTTP handler accepting only a JSON object with integer `pageSize`:

~~~go
package main

import (
    "bytes"
    "encoding/json"
    "errors"
    "io"
    "net/http"
)

type PageRequest struct {
    PageSize int64 `json:"pageSize"`
}

func decodePageRequest(r *http.Request) (PageRequest, error) {
    const maxBodyBytes = 8192
    var req PageRequest

    // Read max+1 bytes to detect oversized bodies.
    raw, err := io.ReadAll(
        io.LimitReader(r.Body, maxBodyBytes+1),
    )
    if err != nil {
        return req, err
    }
    if len(raw) > maxBodyBytes {
        return req, errors.New("request body too large")
    }

    decoder := json.NewDecoder(bytes.NewReader(raw))
    decoder.DisallowUnknownFields()
    if err := decoder.Decode(&req); err != nil {
        return req, err
    }
    // Reject a second JSON document or trailing tokens.
    var extra any
    if err := decoder.Decode(&extra); err != io.EOF {
        return req, errors.New("trailing JSON content")
    }

    if req.PageSize < 1 || req.PageSize > 100 {
        return req, errors.New("pageSize outside policy")
    }
    return req, nil
}
~~~

Typed field `int64` rejects many type mismatches and overflows during decoding. `DisallowUnknownFields` blocks fields outside the struct. **It does not block duplicate JSON object keys**: if the project must forbid duplicates to avoid cross-service parser inconsistency, add a duplicate-capable parser/token validation pass.

### Production improvements

- Verify `Content-Type` and authentication before business processing.
- Use `http.MaxBytesReader` at the HTTP layer to bound oversized streams early; handle errors properly.
- Pair rate/concurrency limits with body caps.
- Enforce explicit field presence: structs initialize missing ints to zero value `0`; here range 1–100 indirectly rejects missing fields, whereas fields allowing zero require pointers or custom presence validation.
- Do not just return HTTP status: ensure the DB query enforces the authorized `LIMIT`.

## 25. Java/Jackson: bounding numeric tokens before mapping

Java has several numeric types: `int`, `long`, `double`, `BigInteger`, and `BigDecimal`. These types **do not share the same range or precision**. A JSON parser maps numbers into different types depending on target DTO, configuration, and token format.

On Jackson versions supporting `StreamReadConstraints`, cap **numeric token length** right in the streaming parser:

~~~java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.DeserializationFeature;

public final class SafeJsonNumbers {
    private static final ObjectMapper MAPPER =
        new ObjectMapper(
            JsonFactory.builder()
                .streamReadConstraints(
                    StreamReadConstraints.builder()
                        .maxNumberLength(64)
                        .maxNestingDepth(32)
                        .build()
                )
                .build()
        );

    static {
        MAPPER.enable(
            DeserializationFeature.FAIL_ON_TRAILING_TOKENS
        );
    }

    public static int readPageSize(byte[] jsonBody)
            throws Exception {
        if (jsonBody == null || jsonBody.length > 8192) {
            throw new IllegalArgumentException("Body too large");
        }

        JsonNode root = MAPPER.readTree(jsonBody);
        if (root == null || !root.isObject() ||
                root.size() != 1) {
            throw new IllegalArgumentException("Invalid object");
        }

        JsonNode pageNode = root.get("pageSize");
        if (pageNode == null ||
                !pageNode.isIntegralNumber() ||
                !pageNode.canConvertToInt()) {
            throw new IllegalArgumentException(
                "Expected integral pageSize"
            );
        }

        int size = pageNode.intValue();
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException(
                "pageSize outside approved range"
            );
        }
        return size;
    }
}
~~~

**Scope of example:** these APIs exist in modern Jackson versions, though version defaults and coercion details change. Check the exact version installed in your project and test against the real parser. `readPageSize` illustrates an **integer token** for pagination; if an API must accept mathematical integers like `1.0`, design an explicit conversion/contract rather than assuming `intValue()` handles everything safely.

### Differences across limit layers

- `jsonBody.length` checks **body bytes** already loaded: HTTP ingress must still cap bytes before allocation.
- `maxNumberLength` is a **Jackson streaming parser** limit, not a business range.
- `isIntegralNumber()` rejects JSON nodes that are not Jackson integral number types.
- `canConvertToInt()` prevents integral nodes beyond `int` bounds.
- `1–100` is the final business rule.

Calling `get("pageSize").asInt()` should never be the sole numeric check: convenience methods may return defaults or perform coercion depending on the API, masking type mismatches.

## 26. Java BigDecimal: preserving precision while bounding scale and range

When a currency endpoint receives `amount` as a JSON string, you can use `BigDecimal` after validating **the full representation and length**.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;
import java.util.regex.Pattern;

public final class MoneyPolicy {
    private static final Pattern AMOUNT =
        Pattern.compile(
            "(?:0|[1-9][0-9]{0,6})(?:\\.[0-9]{1,2})?"
        );
    private static final BigDecimal MAX_AMOUNT =
        new BigDecimal("1000000.00");

    private MoneyPolicy() {}

    public static BigInteger toMinorUnits(String raw) {
        if (raw == null || raw.length() == 0 ||
                raw.length() > 10 ||
                !AMOUNT.matcher(raw).matches()) {
            throw new IllegalArgumentException(
                "Invalid decimal amount"
            );
        }

        BigDecimal value = new BigDecimal(raw);
        if (value.signum() <= 0 ||
                value.compareTo(MAX_AMOUNT) > 0) {
            throw new IllegalArgumentException(
                "Amount outside policy"
            );
        }

        return value.movePointRight(2).toBigIntegerExact();
    }
}
~~~

For instance, `"12.5"` becomes `1250` minor units, `"0.01"` becomes `1`. With `"1.234"`, the regex rejects it before `BigDecimal` because the contract permits at most two decimal places. No implicit rounding happens; when business logic **permits rounding**, specify exact rounding mode, scale, and timing.

Java `BigDecimal` does not mean arbitrary calculations are cheap. Bound digits, exponents (if scientific notation is allowed), ranges, and aggregation/serialization cost.

## 27. `1e400` is syntactically valid JSON, yet JSON interoperability has limits

The JSON specification allows numeric tokens with exponents. However, implementations are not required to accept or represent arbitrary magnitudes or precisions accurately, and interoperable usage typically assumes numbers close to binary64 limits.

When designing an API:

~~~text
JSON number token
 -> runtime parser
 -> representation (int/float/decimal/number token)
 -> schema / business operation
~~~

Decide explicitly:

- Is **scientific notation** allowed?
- What is the maximum exponent magnitude?
- Are **subnormal** or tiny numbers allowed?
- Is `-0` treated as 0 or rejected?
- If the parser yields `Infinity` or `0` from overflow/underflow, how does the app respond?
- Must the **original representation** be preserved or only the mathematical value?
- Is a fixed-scale decimal format required for money or taxes?

### Example of silent underflow data loss

~~~javascript
const nearZero = JSON.parse("1e-9999");
console.log(nearZero);            // 0 in ordinary binary64
console.log(nearZero > 0);        // false
~~~

If a field is a **non-zero interest rate**, underflowing to zero alters business behavior. Validate magnitude/representation per policy rather than silently accepting `0` as faithful.

## 28. Duplicate keys, parser mismatches, and numeric fields

A JSON object can repeat the same member name. Example:

~~~json
{
  "pageSize": 20,
  "pageSize": 1000000
}
~~~

In practice, many parsers accept such inputs and take the **last value**, whereas another parser or signature/validation layer may pick the **first value** or behave differently. Parser disagreement is particularly dangerous when:

- The gateway/WAF validates one representation.
- The backend parser receives another representation.
- A signature is computed on one canonicalized view while the service executes another.
- Authentication/authorization checks one copy of a field while a background job uses the other.

### Recommended policy

1. **Reject duplicate JSON object keys** at ingress if services could interpret them differently.
2. Convert to DTOs/typed objects only after this step.
3. Never treat "last wins" overwriting as valid resolution for ambiguous input.
4. Never build JSON via string concatenation (even for numbers).
5. When signing JSON, use a chosen canonicalization spec and vetted library rather than ad-hoc key sorting.

Forbidding duplicate keys is an **additional policy**, not automatically guaranteed by every parser. Verify your framework/version or deploy a strict parser mode.

## 29. Numeric values in SQL/NoSQL: validation does not replace parameterization

An API might write:

~~~javascript
// WRONG: raw JSON text concatenated into SQL source.
const sql = "SELECT * FROM reports LIMIT " + rawLimit;
~~~

If `rawLimit` is actually an unchecked string, data enters **SQL grammar**. If `rawLimit` was parsed into a safe integer 1–100 and formatted safely, syntax exposure drops sharply; even so, always use **bind parameters / query builders** wherever drivers support them.

~~~javascript
async function listVisibleReports(ctx, rawLimit) {
  const limit = requirePageSize(rawLimit);
  // PostgreSQL-style parameter binding.
  const result = await ctx.db.query(
    "SELECT id, title FROM reports " +
    "WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2",
    [ctx.auth.tenantId, limit]
  );
  return result.rows;
}
~~~

**Two independent policies:** parameterization protects SQL grammar; `1–100` mitigates resource abuse. Meanwhile, `tenant_id` must come from the authenticated principal to protect permissions, never trusting a client-sent raw tenant ID.

### NoSQL operators

GraphQL/REST JSON input `{"limit": {"$gt": 0}}` is an **object**, not a JSON number. Passing that field object straight into a NoSQL filter/operator can cause **NoSQL operator injection**. Strict numeric validators reject the object, and the service constructs query structures in code. Not all NoSQL clients/drivers share identical operator syntax; enforce defenses matching your actual API.

## 30. Numeric values passed to OS commands or config files

An admin API might launch a converter with `workerCount`:

~~~javascript
// WRONG: raw value concatenated into a command string.
exec("converter --threads " + rawWorkerCount + " input.bin");
~~~

Proper design:

~~~javascript
import { execFile } from "node:child_process";

function requireWorkerCount(raw) {
  if (typeof raw !== "number" ||
      !Number.isSafeInteger(raw) ||
      raw < 1 ||
      raw > 4) {
    throw new TypeError("Invalid worker count");
  }
  return raw;
}

function startAuthorizedConversion(rawWorkerCount, safeInputPath) {
  const count = requireWorkerCount(rawWorkerCount);
  // safeInputPath must come from server-owned storage after authorization.
  return execFile("/usr/local/bin/converter", [
    "--threads",
    String(count),
    "--input",
    safeInputPath
  ], {
    shell: false,
    timeout: 3000
  });
}
~~~

This illustrates **argument structuring**; the binary and flags are illustrative rather than verified for a specific tool/version. Enforce CLI grammar checks and OS process isolation separately. A valid integer must never let users choose arbitrary executables, output paths, or unlimited child processes.

## 31. Number limits and unit consistency

A field generically named `timeout` can imply multiple units:

~~~json
{
  "timeoutSeconds": 5,
  "retryDelayMilliseconds": 500
}
~~~

If the backend mistakes 500 milliseconds for 500 seconds, jobs stay locked far too long. If the database stores milliseconds in an `int32` while the frontend sends a huge value, casting can overflow or flip sign.

### Rules

1. Put **units in field names/schemas** (`timeoutMs`, `durationSeconds`, `amountMinor`).
2. Check type/range **before unit conversion**.
3. Perform arithmetic in a type with sufficient precision or checked arithmetic.
4. Check values **after conversion** stay inside the target range.
5. Never guess whether `1700000000000` is epoch milliseconds or seconds: the contract must specify it.
6. For timestamps, consider standardized ISO 8601 strings or time-unit integers within safe bounds.

### Type-boundary overflow example

A number valid in JSON and `long` may exceed `int32` bounds. If a downstream library takes `int`, reject or convert under explicit bounds rather than silently casting. Tests must cover **both ingress and execution**, not stop at the parser.

## 32. Resource budgets: per-field limits do not replace aggregate quotas

An endpoint permits `copies` 1–10, `itemsPerBatch` 1–100, and each job takes 5 seconds. A user can send many valid requests concurrently:

~~~text
10 copies/request
 × 100 items/request
 × N concurrent requests
 -> total work scales by N
~~~

Hence you need:

- **Per-field** limits (`copies`, `pageSize`, `threads`).
- **Per-request** limits (total elements, numeric tokens, body bytes).
- **Rate limits** per user/API key/tenant.
- **Concurrency limits** on DB jobs/workers.
- **Total work budgets** per tenant or job.
- CPU, RAM, output-byte, and time quotas.
- Race/counter-overflow protection when concurrent requests update quotas.

A small number is not safe if repeated millions of times. **Value limits** and **total-work limits** must be designed together.

## 33. Danger zones when numbers drive authorization or quotas

Cases that cause logic bugs even with zero injection characters:

| Case | Risk |
|---|---|
| Large ID rounded | Wrong record fetched/updated, audit mismatch |
| `quantity=-1` | Unintended subtraction or refund if +/- logic is flawed |
| `discountPercent=1000` | Over-policy discount, negative totals |
| `amount=0.0000001` rounded to 0 | Bypassing transaction/limit thresholds |
| `retryCount=2147483648` cast to int32 | Overflow/wrong branching |
| `timeout=1e400` | Infinity / abnormal deadlines |
| `pageSize=0` | May trigger unintended default fallback |
| `limit=null` coerced to 0 | Alters search predicate |
| `balance=-0` | Different division/serialization behavior |
| Huge `arraySize` | Memory exhaustion |

### Authorization defenses

`accountId`, `resourceId`, and `tenantId` should be **opaque identifiers** with format validation and **authorization**, never merely numbers inside a range. A validly numbered account ID belonging to another principal must still be rejected before acting.

Numbers governing quotas or rates must be **sourced/validated by authoritative services**, never trusting client-supplied unit prices or caps simply because they fall within `min/max`.

## 34. Keeping numeric contracts consistent across services and databases

A flow may traverse:

~~~text
Browser JavaScript
 -> REST/BFF Node.js
 -> queue JSON
 -> Python worker
 -> Java billing service
 -> SQL DECIMAL / BIGINT
 -> dashboard
~~~

If the API uses a JSON number for a 64-bit ID, a JavaScript hop may round it before reaching the worker. If money uses JSON numbers, one service rounds binary64, another uses Decimal, the DB stores DECIMAL with its own scale, and the UI displays fixed decimal strings. Data diverges even though **every service parsed JSON without error**.

### Recommended contract

| Data | JSON form | Rules |
|---|---|---|
| `pageSize` | Number | Integer, 1–100 |
| `quantity` | Number | Integer, 1–999 |
| `invoiceId` | String | Opaque ID, schema, authz |
| `amount` | String | Canonical decimal format + currency scale |
| `very large amountMinor` | String | Base-10 integer, bounded digits/range |
| `timeoutMs` | Number | Safe integer, 0–specified max |
| `percentage` | Number or decimal string | Explicit precision/rounding rules |
| `timestamp` | ISO string or bounded epoch | Clear timezone/units, no implicit casts |

For public APIs, document the **JSON type** of each field rather than writing only "64-bit integer" and emitting numeric literals that lose precision in JavaScript clients.

### Database types must align

- Use `DECIMAL(p, s)` or equivalent exact numeric types for money instead of binary floating point.
- If a DB column is signed `BIGINT`, check bounds in the API **before** binding rather than waiting for a DB overflow exception.
- If API numbers are smaller than the DB column supports, enforce **business** limits in the service rather than relying on DB column types as policy.
- When migrating data/serializers, test values past `2^53 - 1`, negative zero, decimal scale, and exponents.

## 35. JSON Schema and OpenAPI: documentation contracts must match runtime

An API spec may declare:

~~~yaml
pageSize:
  type: integer
  minimum: 1
  maximum: 100

invoiceId:
  type: string
  pattern: '^[A-Za-z0-9_-]{1,64}$'

amount:
  type: string
  description: 'Decimal amount with at most two fractional digits'
  pattern: '^(0|[1-9][0-9]{0,6})(\.[0-9]{1,2})?$'
~~~

This is a **schema excerpt**, not a full OpenAPI document. Code generators and validators differ on `format: int64`, decimal handling, `multipleOf`, and type coercion. If an OpenAPI generator emits a JavaScript `number` for a 64-bit ID, **a valid schema on paper will not stop precision loss** in the client.

### Compatibility design

1. Choose representations safe for the **weakest client** in the ecosystem (e.g., JS `Number`).
2. Specify when a field may accept **scientific notation**.
3. Define max integer digits, decimal scale, and canonical text form.
4. Test encoding/decoding across languages.
5. Never alter the numeric representation of an active API without migration/versioning.
6. For `amount`, document units/currency/rounding rules; service validation must match.

## 36. Do not fix precision with a standard `JSON.parse` reviver

In JavaScript:

~~~javascript
const value = JSON.parse(
  '{"invoiceId":9007199254740993}',
  (key, parsedValue) => parsedValue
);
~~~

A standard `reviver` callback receives **values already converted into `Number` by the parser**. Once precision is lost, checking `parsedValue` or converting to BigInt inside the callback cannot recover the original token. Some modern engines/versions add extended reviver context or raw-number facilities, yet you cannot **assume** every JS engine/framework supports them or every middleware preserves raw token sources.

Stable choice for interoperable APIs:

~~~json
{
  "invoiceId": "9007199254740993"
}
~~~

Alternatively, choose a **dedicated JSON parser** preserving raw numeric lexemes alongside byte/token limits, vetted across all participating clients and servers. Never replace `JSON.parse` with global regexes rewriting every number to a string, as that can corrupt string contents, escapes, or JSON structure.

## 37. Numeric parsing is a resource to manage on both input and output

Applications often guard inbound JSON while forgetting outbound:

~~~text
Incoming numeric token
 -> validate
 -> aggregate thousands of values
 -> huge result/Decimal/string formatting
 -> JSON serializer
 -> client parser
~~~

Items to budget:

- Input body bytes, numeric token length, array length.
- Big-integer arithmetic bit/digit length.
- Decimal precision, scale, exponent, operation counts.
- Record counts in aggregations and concurrency.
- Output numeric string length and response bytes.
- Target client parsing limits (especially JS).

An API should not generate hundred-megabyte decimal strings merely because the input was syntactically valid. If supporting scientific computation over genuinely large numbers, run it within **isolated quotas/processes** and return file/representation outputs per contract rather than pushing them into ordinary JSON responses.

## 38. Node.js unit tests: boundary, type, and safe integer

`requirePageSize`, `parseQuantity`, `parseWindow`, and `parseAmountToMinorUnits` were defined earlier; import them from your application module in real suites.

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("page size accepts only safe integers in range", () => {
  assert.equal(requirePageSize(1), 1);
  assert.equal(requirePageSize(100), 100);

  for (const bad of [
    0, -1, 101, 1.5, NaN, Infinity,
    -Infinity, Number.MAX_SAFE_INTEGER + 1,
    "20", true, null, [], {}
  ]) {
    assert.throws(() => requirePageSize(bad));
  }
});

test("a JSON integer beyond safe range is not an ID", () => {
  const parsed = JSON.parse('{"id":9007199254740993}');
  assert.equal(Number.isSafeInteger(parsed.id), false);

  const safeRepresentation =
    JSON.parse('{"id":"9007199254740993"}');
  assert.equal(safeRepresentation.id, "9007199254740993");
});

test("overflow to Infinity must not pass finite validation", () => {
  const value = JSON.parse("1e400");
  assert.equal(Number.isFinite(value), false);
  assert.throws(() => requirePageSize(value));
  assert.throws(() => requireFinitePercentage(value));
});

test("scientific notation may be erased by parsing", () => {
  assert.equal(JSON.parse("1e2"), 100);
  assert.equal(requirePageSize(JSON.parse("1e2")), 100);
  // Rejecting e/E notation requires checking raw numeric tokens or string schemas.
});

test("window offsets and limits are separately bounded", () => {
  assert.deepEqual(parseWindow(100, 50), {
    offset: 100,
    limit: 50
  });
  assert.throws(() => parseWindow(-1, 50));
  assert.throws(() => parseWindow(100, 101));
  assert.throws(() => parseWindow(10001, 1));
});

test("quantity is strictly typed", () => {
  assert.equal(parseQuantity(999), 999);
  for (const input of [0, -1, 1000, 1.5, "2", true]) {
    assert.throws(() => parseQuantity(input));
  }
});
~~~

These verify the **application-layer contract**. They do not measure raw token byte count before `JSON.parse` and do not prove DB queries apply `LIMIT` properly; those two layers require separate parser/integration tests.

## 39. Node.js unit tests: decimal format, scale, and BigInt

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("converts canonical decimal text to exact minor units", () => {
  assert.equal(parseAmountToMinorUnits("0.01"), 1n);
  assert.equal(parseAmountToMinorUnits("1"), 100n);
  assert.equal(parseAmountToMinorUnits("1.2"), 120n);
  assert.equal(parseAmountToMinorUnits("19.99"), 1999n);
  assert.equal(parseAmountToMinorUnits("1000000"), 100_000_000n);
});

test("rejects invalid decimal syntax", () => {
  for (const bad of [
    "", "01.20", "1.234", "1e3", "+12.00", "-0.00",
    " 1.50 ", "1,50", "Infinity", "NaN", ".5", "1.",
    "1000000.01", "10000000", "0", "0.00",
    1.5, 12, null, {}, []
  ]) {
    assert.throws(() => parseAmountToMinorUnits(bad));
  }
});

test("no binary float or BigInt JSON serialization surprises", () => {
  assert.equal(0.1 + 0.2 === 0.3, false);
  const minorUnits = parseAmountToMinorUnits("0.30");
  assert.equal(minorUnits, 30n);

  assert.throws(() => JSON.stringify({ minorUnits }), TypeError);
  assert.equal(
    JSON.stringify({ amountMinor: minorUnits.toString() }),
    '{"amountMinor":"30"}'
  );
});

test("total is bounded after multiplication", () => {
  assert.equal(
    calculateTotalMinorUnits(2, 100n),
    200n
  );
  assert.throws(
    () => calculateTotalMinorUnits(999, 1_000_000n),
    /exceeds/
  );
});
~~~

An out-of-bounds number may be rejected by **format** checks before reaching range checks; tests should not depend on throwing a specific exception subclass when the contract only requires rejection. For money, add multi-currency, rounding, and DB `DECIMAL` tests to prove end-to-end precision.

## 40. Python unit tests: parser token policy and Decimal

Assuming `strict_json_loads`, `parse_page_size`, and `parse_amount` are imported from Sections 21–22:

~~~python
import unittest
from decimal import Decimal


class JsonNumberPolicyTests(unittest.TestCase):
    def test_small_page_size(self):
        result = strict_json_loads('{"pageSize":20}')
        self.assertEqual(parse_page_size(result["pageSize"]), 20)

    def test_rejects_bool_as_integer(self):
        with self.assertRaises(ValueError):
            parse_page_size(True)

    def test_rejects_non_standard_constants(self):
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                with self.assertRaises(ValueError):
                    strict_json_loads('{"n":' + token + '}')

    def test_rejects_long_integer_token(self):
        with self.assertRaises(ValueError):
            strict_json_loads('{"n":' + "9" * 33 + '}')

    def test_rejects_huge_exponent(self):
        with self.assertRaises(ValueError):
            strict_json_loads('{"n":1e400}')

    def test_exact_decimal_from_json_float_token(self):
        parsed = strict_json_loads('{"n":0.1}')
        self.assertIsInstance(parsed["n"], Decimal)
        self.assertEqual(parsed["n"], Decimal("0.1"))

    def test_decimal_amount_string(self):
        self.assertEqual(parse_amount("19.99"), Decimal("19.99"))
        with self.assertRaises(ValueError):
            parse_amount("1.234")

    def test_invalid_json_number_grammar(self):
        for token in ("01", "+1", ".5", "1e", "1."):
            with self.subTest(token=token):
                with self.assertRaises(ValueError):
                    strict_json_loads('{"n":' + token + '}')


if __name__ == "__main__":
    unittest.main()
~~~

`strict_json_loads('{"n":0.1}')` verifies `parse_float=Decimal` rather than altering all JSON parsers globally. If the application uses a framework that parses request bodies automatically, wire these hooks into the **actual parser receiving HTTP data**, not solely a unit-tested helper.

## 41. Go tests: typed JSON numbers, overflow, and body limits

For `decodePageRequest` from Section 24, use `net/http/httptest` to verify real `encoding/json` behavior.

~~~go
package main

import (
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func decodeFixture(body string) (PageRequest, error) {
    req := httptest.NewRequest(
        http.MethodPost,
        "/api/reports/search",
        strings.NewReader(body),
    )
    return decodePageRequest(req)
}

func TestPageRequestBoundary(t *testing.T) {
    for _, raw := range []string{
        `{"pageSize":1}`,
        `{"pageSize":20}`,
        `{"pageSize":100}`,
    } {
        if _, err := decodeFixture(raw); err != nil {
            t.Fatalf("expected valid: %s; %v", raw, err)
        }
    }
}

func TestRejectWrongNumericValues(t *testing.T) {
    invalid := []string{
        `{"pageSize":0}`,
        `{"pageSize":-1}`,
        `{"pageSize":101}`,
        `{"pageSize":"20"}`,
        `{"pageSize":1.5}`,
        `{"pageSize":true}`,
        `{"pageSize":null}`,
        `{"pageSize":9223372036854775808}`,
        `{"pageSize":1e400}`,
        `{"pageSize":20,"unexpected":1}`,
        `{"pageSize":20} {"pageSize":20}`,
    }
    for _, raw := range invalid {
        if _, err := decodeFixture(raw); err == nil {
            t.Errorf("accepted invalid body: %s", raw)
        }
    }
}

func TestRejectTooLargeBody(t *testing.T) {
    large := `{"pageSize":20,"padding":"` +
        strings.Repeat("x", 9000) + `"}`
    if _, err := decodeFixture(large); err == nil {
        t.Fatal("accepted oversized body")
    }
}
~~~

Place these tests in the same package as `PageRequest` and `decodePageRequest`. They do not assume `encoding/json` blocks duplicate keys; if duplicate rejection is required, add dedicated parser-level enforcement and tests.

## 42. Java JUnit: Jackson stream constraints and BigDecimal

JUnit 5 example for `SafeJsonNumbers.readPageSize` and `MoneyPolicy.toMinorUnits`:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class NumericBoundaryTest {
    private byte[] json(String body) {
        return body.getBytes(StandardCharsets.UTF_8);
    }

    @Test
    void acceptsPageSizeBoundaries() throws Exception {
        assertEquals(
            1,
            SafeJsonNumbers.readPageSize(
                json("{\"pageSize\":1}")
            )
        );
        assertEquals(
            100,
            SafeJsonNumbers.readPageSize(
                json("{\"pageSize\":100}")
            )
        );
    }

    @Test
    void rejectsNumbersOutsidePolicy() {
        for (String raw : new String[] {
                "{\"pageSize\":0}",
                "{\"pageSize\":101}",
                "{\"pageSize\":1.5}",
                "{\"pageSize\":\"20\"}",
                "{\"pageSize\":999999999999999999999}"
        }) {
            assertThrows(
                Exception.class,
                () -> SafeJsonNumbers.readPageSize(json(raw))
            );
        }
    }

    @Test
    void rejectsExcessiveNumericToken() {
        String raw = "{\"pageSize\":" + "9".repeat(65) + "}";
        assertThrows(
            Exception.class,
            () -> SafeJsonNumbers.readPageSize(json(raw))
        );
    }

    @Test
    void exactMoneyMinorUnits() {
        assertEquals(
            new BigInteger("1250"),
            MoneyPolicy.toMinorUnits("12.50")
        );
        assertEquals(
            new BigInteger("100000000"),
            MoneyPolicy.toMinorUnits("1000000.00")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> MoneyPolicy.toMinorUnits("1000000.01")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> MoneyPolicy.toMinorUnits("12.345")
        );
    }
}
~~~

Test Jackson token lengths on an actual version supporting `StreamReadConstraints`. For fields using `BigDecimal`, also verify how serializers and DB drivers handle scale and precision rather than testing a helper alone.

## 43. Integration tests: rejecting before DB, workers, and side effects

An API `POST /api/reports/search` should be tested along the full pipeline:

~~~text
Raw HTTP/JSON request
 -> Body-size/JSON parsing
 -> Typed validation
 -> Authentication/tenant authorization
 -> DB query with LIMIT/tenant scope
 -> Bounded JSON response
~~~

Example with `supertest` and a simulated Express app verifying **whether the service was invoked**:

~~~javascript
import express from "express";
import request from "supertest";
import test from "node:test";
import assert from "node:assert/strict";

test("invalid numbers are rejected before DB query", async () => {
  const app = express();
  app.use(express.json({ limit: "8kb" }));

  const called = [];
  app.post("/api/reports/search", async (req, res) => {
    let pageSize;
    try {
      pageSize = requirePageSize(req.body?.pageSize);
    } catch {
      return res.status(400).json({ error: "INVALID_PAGE_SIZE" });
    }

    // Test service stub: returns empty data and records LIMIT.
    called.push(pageSize);
    return res.json({ reports: [] });
  });

  const bad = [
    '{"pageSize":0}',
    '{"pageSize":101}',
    '{"pageSize":1.5}',
    '{"pageSize":"20"}',
    '{"pageSize":1e400}',
    '{"pageSize":9007199254740993}'
  ];

  for (const json of bad) {
    const response = await request(app)
      .post("/api/reports/search")
      .set("Content-Type", "application/json")
      .send(json);

    assert.equal(response.status, 400);
  }
  assert.deepEqual(called, []);

  const ok = await request(app)
    .post("/api/reports/search")
    .send({ pageSize: 100 });

  assert.equal(ok.status, 200);
  assert.deepEqual(called, [100]);
});
~~~

`supertest` is an external test dependency, not a Node.js built-in. This test checks **input range and ensures the service stub is not invoked on invalid input**. Full integration tests must also cover authenticated users/tenants, actual DB query limits, oversized bodies, duplicate keys, token-length caps (where supported), worker quotas, and output serialization.

### Test "numeric precision is not lost before reaching the API"

An integration test should send the raw JSON token `9007199254740993` over HTTP and assert the contract **rejects it as a `Number`-typed ID**. If the API migrated IDs to strings, send `"9007199254740993"` and verify the DB lookup uses the exact string rather than deriving from `Number(rawId)`.

### Never run destructive load tests against production

When testing numeric token length, testing `max-1`, `max`, and `max+1` with small fixtures is sufficient. Never send millions of digits into production just to prove a parser needs token limits. Run load/timeout tests with bounded resources in authorized environments.

## 44. JSON number limits test matrix

Suppose an API has three fields: `pageSize` is a JSON integer number 1–100; `quantity` is a JSON integer number 1–999; `amount` is a positive decimal string up to 1,000,000 with at most two fractional digits. The parser has an 8 KiB body-size cap and numeric token length cap where supported. Thresholds are illustrative only.

| ID | Input/condition | Expected |
|---|---|---|
| JN-01 | `pageSize: 1` | Accept |
| JN-02 | `pageSize: 100` | Accept |
| JN-03 | `pageSize: 0` | Reject |
| JN-04 | `pageSize: -1` | Reject |
| JN-05 | `pageSize: 101` | Reject |
| JN-06 | `pageSize: 1.5` | Reject because not an integer |
| JN-07 | `pageSize: "20"` | Reject string type |
| JN-08 | `pageSize: true` | Reject boolean/coercion |
| JN-09 | `pageSize: null` | Reject if required |
| JN-10 | `pageSize: []` or `{}` | Reject type mismatch |
| JN-11 | Omitted `pageSize` | Reject or use **explicitly documented** default |
| JN-12 | `pageSize: 1e2` | May equal 100 post-parse; if exponents forbidden, enforce token policy |
| JN-13 | `pageSize: 100.0` | Per representation contract; avoid assuming parser keeps raw lexeme |
| JN-14 | `pageSize: -0` | Reject as below min |
| JN-15 | `pageSize: NaN` | Reject: not standard JSON syntax |
| JN-16 | `pageSize: Infinity` | Reject: not standard JSON syntax |
| JN-17 | `pageSize: 1e400` | Reject even though lexically valid JSON |
| JN-18 | `pageSize: 1e-9999` | Reject if underflowing to 0; explicit exponent contract needed |
| JN-19 | `pageSize: 9007199254740993` | Reject unsafe/out-of-range value |
| JN-20 | `invoiceId: 9007199254740993` | Never use as exact JS numeric ID |
| JN-21 | `invoiceId: "9007199254740993"` | Validate format and authz; never cast to Number |
| JN-22 | JSON numeric token longer than parser limit | Reject **before mapping** |
| JN-23 | Numeric token right at limit | Passes lexical guard, then schema/range |
| JN-24 | Request body larger than max bytes | Rejected at HTTP layer |
| JN-25 | Thousands of small numeric array items | Blocked by array/body/work budget |
| JN-26 | Duplicate key `pageSize` with two values | Reject under strict duplicate-key policy |
| JN-27 | `+1` | Invalid JSON syntax |
| JN-28 | `01` | Invalid JSON syntax |
| JN-29 | `1.` or `1e` | Invalid JSON syntax |
| JN-30 | `0x10` | Invalid JSON syntax |
| JN-31 | `amount: "0.01"` | 1 minor unit |
| JN-32 | `amount: "1.2"` | 120 minor units |
| JN-33 | `amount: "1000000.00"` | 100,000,000 minor units, exact max |
| JN-34 | `amount: "1000000.01"` | Reject as exceeding max |
| JN-35 | `amount: "01.20"` | Reject leading zero per contract |
| JN-36 | `amount: "1.234"` | Reject beyond scale 2 |
| JN-37 | `amount: "1e3"` | Reject scientific text per contract |
| JN-38 | `amount: "-0.00"` | Reject negative sign per contract |
| JN-39 | `amount: 1.23` (number) | Reject type, string required |
| JN-40 | `amount: "1,23"` | Reject locale formatting in API |
| JN-41 | `amount: " 1.23 "` | Reject whitespace unless normalization contracted |
| JN-42 | `amount: "Infinity"` | Reject per decimal grammar |
| JN-43 | BigInt directly in JS `JSON.stringify` | Throws TypeError; serialize per string contract |
| JN-44 | Python default `json.loads("NaN")` | Custom strict parser rejects |
| JN-45 | Python default `json.dumps(math.inf)` | `allow_nan=False` must reject non-standard |
| JN-46 | Go `map[string]any` without `UseNumber` | Risks float64 precision loss |
| JN-47 | Go typed `int64` overflow | Decoder/business schema rejects |
| JN-48 | Java Jackson numeric token > cap | Streaming constraint rejects |
| JN-49 | DB signed int32 column receives value fitting int64 but exceeding int32 | Reject before cast/DB write |
| JN-50 | `quantity=999` while inventory has 2 | Transaction/business logic rejects |
| JN-51 | `pageSize=100` yet backend scans every row | Integration test detects unforced limit |
| JN-52 | Valid-type worker count outside 1–4 | Reject before process creation |
| JN-53 | `retryDelayMs` interpreted as seconds | Unit tests and explicit conversions |
| JN-54 | User guesses valid numeric account ID of another tenant | Authorization rejects |
| JN-55 | N concurrent valid requests exceed quota | Per-tenant rate/concurrency budget caps |
| JN-56 | Service A rounds ID before sending to Service B | Cross-language compatibility test catches bug |
| JN-57 | JSON body with unexpected extra fields | Schema unknown-field policy |
| JN-58 | Internally produced `NaN` in `discountRate` | Reject before billing/serialization |
| JN-59 | Numeric `-0.0` from parser | Handled per explicit negative-zero contract |
| JN-60 | Job produces huge numeric output | Cap result representation and response bytes |

### Assertions you must not skip

1. **Zero DB/worker/process calls** when type, token, range, or authz fails.
2. Accepted numbers preserve **exact intended values across every service**, without pre-use rounding.
3. For decimal-string amounts, responses and DB preserve exact **minor units, scale, and currency**.
4. `LIMIT`, tenant scoping, and quotas are enforced **at the resource access layer**.
5. Malformed/non-standard JSON is rejected by the parser or strict policy, never auto-repaired.
6. Error responses never echo long raw inputs or secrets; logs stay bounded and structured.

## 45. Code review checklist for JSON number limits

1. Is the field a JSON `number` or a `string` holding a decimal? Is the contract explicit?
2. Are JSON lexical validity and runtime numeric representation distinguished?
3. Which clients/runtimes could lose precision on integers above `2^53-1`?
4. Are 64-bit/opaque IDs transmitted as strings when exactness is required?
5. Do monetary amounts/currencies use decimal strings/minor units instead of binary floats where precision matters?
6. Are raw HTTP body bytes capped **before JSON parsing**?
7. Does the parser provide a mechanism to bound **numeric token length**?
8. Should exponent magnitude, fractional digits, or significant digits be capped?
9. If the parser discards raw tokens, do any fields require forbidding exponent lexical syntax?
10. Do you avoid treating JSON Schema `minimum`/`maximum` as token-length guards?
11. Are integers checked via `Number.isSafeInteger` or proper typed integers?
12. Is `Number.isInteger` distinguished from safe integer checks?
13. Are `NaN` and `Infinity` rejected both in the parser and on internally computed values?
14. Is `-0`/negative zero handled per business semantics?
15. Is tiny-value underflow to zero accounted for?
16. Do you avoid using `parseInt`, `parseFloat`, or `Number` coercion as validation?
17. Are booleans, nulls, strings, arrays, and objects rejected when schemas expect numbers?
18. Are min/max and inclusive/exclusive bounds declared per field?
19. Are `pageSize`/offset/limit enforced directly inside DB queries?
20. Are huge array/buffer allocations driven by numeric fields prevented?
21. Are operand bounds checked **before** addition, multiplication, or unit conversion?
22. Is checked arithmetic/`BigInt`/`BigDecimal` used for critical or large calculations?
23. Are `BigInt`/`Decimal` operations and output digits bounded?
24. Are decimal strings fully validated before instantiating numeric libraries?
25. Do decimal format regexes reject exponents, leading zeros, and invalid scales per contract?
26. Are currency-specific scales, min/max, and rounding rules defined?
27. Are full totals computed server-side rather than trusting client totals?
28. Are inventory/balance checks properly placed inside transactions?
29. Are target DB type ranges (`int32`/`int64`/`decimal`) checked before casting/binding?
30. Are SQL bind parameters/query builders used alongside range validation?
31. Are NoSQL filters built from validated scalars rather than raw operator objects?
32. Are numeric CLI args built from bounded integers and `argv`, never shell strings?
33. Do timestamps and durations specify explicit units and timezones?
34. Are duplicate JSON keys handled consistently across gateway and backend?
35. Could `JSON.stringify`/serializers turn `Infinity` into `null` or emit non-standard tokens?
36. Are Go `UseNumber`/typed DTOs, Python `parse_float`/Decimal, and Java Jackson constraints tested in practice?
37. Have you confirmed libraries/frameworks do not **silently coerce types**?
38. Are cross-language round-trip tests in place for amounts, IDs, and extrema?
39. Is older data from DBs/queues/webhooks **revalidated at point of use**?
40. Are per-request, per-user, and per-tenant rate, work, and concurrency quotas enforced?
41. Do reports/workers enforce timeout, CPU, memory, and result-byte budgets?
42. Do unit tests cover `min-1`/`min`/`max`/`max+1`, fractionals, overflow, and exponents?
43. Do tests verify invalid values fail **before side effects**?
44. Do logs avoid raw huge numeric tokens, PII, and high-cardinality metric labels?
45. On validation failure, does the system fail closed rather than auto-truncating or clamping to proceed?

### Anti-patterns to spot quickly

| Anti-pattern | Why it is wrong | Better approach |
|---|---|---|
| `if (value)` to validate a number | 0 and NaN have special truthiness; no range check | Strict type + finite + range |
| `parseInt(raw, 10)` on a JSON field | Accepts prefixes and drops suffixes | Validate JSON number type or strict numeric string |
| `Number(raw)` before validation | Coerces bool/null/string to number | Reject type mismatches |
| `JSON.parse` then converting large numbers to BigInt | Precision may already be lost | String IDs / token-preserving parser |
| `Number.isInteger` for large IDs | Does not prove safe integer | `Number.isSafeInteger` or string ID |
| `amount = 0.1 + 0.2` for money | Inexact decimal precision | Decimal / minor units |
| `JSON.stringify({amount: Infinity})` | Can emit `null` | Finite-only check before serialization |
| `maxLength` only on the frontend | HTTP clients bypass it | Server parser/schema limits |
| Regex across raw JSON to block exponents | Can match inside strings or miss escapes | Parser token limits or decimal strings |
| Allowing any positive `pageSize` | DoS / full-table DB scan | Cap 1–100 + DB `LIMIT` |
| Checking `limit` without checking `offset` | DB scan still expensive | Window bounds / cursor budgets |
| SQL string concat `"LIMIT " + raw` | Mixes values with SQL grammar | Bind/ORM + range check |
| Silent `int64` to `int32` cast | Overflow / sign flip | Check target type range |
| `parse_float=float` for exact money | Binary float error | `Decimal` from valid strings |
| Default Python `json.loads` assumed strict | Permits non-standard NaN/Infinity | `parse_constant` rejection and strict serialization |
| Go untyped map for large IDs | `float64` precision loss | Typed string ID / `UseNumber` |
| Gateway takes first key, backend takes last | Parser disagreement | Strict duplicate-key policy |
| Valid number skips tenant authorization | Values do not confer permissions | Resource authz at data layer |

## 46. Case study: invoice export and billing in a multi-tenant SaaS

A SaaS platform supports multiple tenants. Users search invoices, generate reports, export files, and purchase extra export credits. The browser runs JavaScript; the BFF runs Node.js; workers run Python; the billing service runs Java; and the database uses `BIGINT` for IDs and `DECIMAL` for money.

### Legacy design

The API accepts:

~~~json
{
  "tenantId": "tenant-B",
  "invoiceId": 9007199254740993,
  "pageSize": 1000000,
  "copies": -1,
  "price": 0.1
}
~~~

The backend used to execute:

~~~javascript
// WRONG: illustrates multiple bugs together.
async function handleExport(body, db, worker) {
  const id = Number(body.invoiceId);
  const limit = parseInt(body.pageSize, 10);
  const total = body.price * body.copies;

  const records = await db.query(
    "SELECT * FROM invoices WHERE tenant_id = '" +
    body.tenantId + "' LIMIT " + limit
  );

  return worker.enqueue({
    invoiceId: id,
    copies: body.copies,
    total
  });
}
~~~

Multiple flaws occur here:

1. `invoiceId` can lose precision in JavaScript before querying.
2. `tenantId` from the request can select an unauthorized tenant.
3. Unbounded `pageSize` makes the DB scan or return massive row sets.
4. `copies=-1` corrupts quotas or refund math.
5. `price: 0.1` lacks decimal precision and is trusted directly from the client.
6. Raw SQL string concatenation turns client data into SQL grammar.
7. Workers can spawn excessive jobs or output beyond quotas.
8. If the Python worker receives a JSON number already rounded by Node, Python's arbitrary-precision `int` cannot recover the original ID.

### Redesigned API contract

Allowed request:

~~~json
{
  "invoiceId": "9007199254740993",
  "pageSize": 20,
  "copies": 2
}
~~~

**Do not** accept `tenantId` or `price` from the client for this operation. Principal/tenant come from authentication; unit prices and quotas come from the billing service and trusted configuration.

Contract definition:

| Field | JSON representation | Rules |
|---|---|---|
| `invoiceId` | String | 1–64 chars matching ID format, tenant-authorized |
| `pageSize` | Number | Safe integer 1–100 |
| `copies` | Number | Safe integer 1–4 |
| `tenantId` | Omitted from body | Derived from authenticated context |
| `unitPriceMinor` | Omitted from body | Server-side pricing, exact integer/decimal |
| `jobId` response | String | Server-generated, not a numeric count |

### Dedicated DTO validator

~~~javascript
const ALLOWED_EXPORT_KEYS = new Set([
  "invoiceId",
  "pageSize",
  "copies"
]);

function parseExportRequest(rawBody) {
  if (rawBody === null ||
      typeof rawBody !== "object" ||
      Array.isArray(rawBody)) {
    throw new TypeError("Expected JSON object");
  }

  const keys = Object.keys(rawBody);
  if (keys.length !== ALLOWED_EXPORT_KEYS.size ||
      keys.some((k) => !ALLOWED_EXPORT_KEYS.has(k))) {
    throw new TypeError("Invalid export request fields");
  }

  const invoiceId = rawBody.invoiceId;
  if (typeof invoiceId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(invoiceId)) {
    throw new TypeError("Invalid invoice ID");
  }

  const pageSize = requirePageSize(rawBody.pageSize);
  const copies = rawBody.copies;
  if (typeof copies !== "number" ||
      !Number.isSafeInteger(copies) ||
      copies < 1 || copies > 4) {
    throw new TypeError("Invalid copies");
  }

  return { invoiceId, pageSize, copies };
}
~~~

This checks exact object keys **after `JSON.parse`**. If raw JSON had duplicate keys, parsing may already have collapsed them; enforce **strict duplicate-key detection at the parser** when the contract requires protecting against duplicates.

### Service execution with authorization and quotas

~~~javascript
async function createExportJob(req, res, next) {
  let command;
  try {
    command = parseExportRequest(req.body);
  } catch {
    return res.status(400).json({
      error: "INVALID_EXPORT_REQUEST"
    });
  }

  const principal = req.auth;
  if (!principal) {
    return res.status(401).json({
      error: "UNAUTHENTICATED"
    });
  }

  try {
    // Services below are abstractions to implement in full.
    const invoice = await invoiceRepo.findVisible({
      principal,
      invoiceId: command.invoiceId
    });
    if (!invoice) {
      return res.status(404).json({ error: "NOT_FOUND" });
    }

    // Quota reservation must be atomic/concurrency-safe per tenant.
    const quotaReservation = await quota.reserve({
      tenantId: principal.tenantId,
      copies: command.copies,
      maxPages: command.pageSize
    });

    const job = await jobs.enqueue({
      principalId: principal.userId,
      tenantId: principal.tenantId,
      invoiceId: invoice.id,
      pageSize: command.pageSize,
      copies: command.copies,
      quotaReservationId: quotaReservation.id
    });

    return res.status(202).json({
      jobId: String(job.id),
      status: "queued"
    });
  } catch (error) {
    return next(error);
  }
}
~~~

This is an **illustrative architecture, not a complete endpoint**. Production systems need transactions/outbox/idempotency when quota reservation succeeds but enqueueing fails, releasing reservations on failure, and never using broad worker privileges to bypass runtime resource authorization. Billing amounts must be fetched and calculated by authorized services, never taken from a `price` field in the request.

### Python worker must revalidate

~~~text
Queue receives string jobId/invoiceId + bounded pageSize/copies
 -> verify job owner/tenant and quota status
 -> validate pageSize/copies against current policy
 -> fetch invoice scoped by tenant
 -> execute DB query with LIMIT + bounded output
 -> publish authorized outputFileId
~~~

Do not assume queue data is trusted merely because it came from the BFF. Jobs may linger, be retried, originate from older versions, or be replayed via other systems. **Keep IDs as strings** across Node.js, Python, and Java; never coerce them through `float`/binary64 at an intermediate hop.

### Exercise test scenarios

1. `invoiceId` is a large JSON number: reject type; never convert to Number.
2. `invoiceId` is a format-valid string belonging to another tenant: fail authorization.
3. `pageSize=1`, `100` valid; `0`, `101`, `1.5` invalid.
4. `pageSize=1e400` invalid; DB not called before rejection.
5. `copies=1`, `4` valid; `0`, `-1`, `5`, `"2"` invalid.
6. Body includes unexpected `tenantId` or `price`: reject under unknown-field policy.
7. Request contains duplicate `pageSize`: strict parser rejects before DTO validation.
8. Tenant has 3 copies of quota left, two concurrent requests each ask for 2 copies: at most one reservation succeeds.
9. Retried worker uses the exact string ID and tenant; cannot access Tenant B.
10. Billing service computes totals via decimal/minor units, never binary float or client totals.
11. DB query actually binds `LIMIT` and tenant scope rather than scanning all rows.
12. When quota reservation/enqueueing fails, cleanup/recovery prevents duplicate jobs.
13. Output PDF/CSV caps pages, bytes, execution time, and enforces authorization.
14. JavaScript client treats `jobId`/`invoiceId` as strings without rounding.
15. Metrics log `INVALID_EXPORT_REQUEST`/quota-denied by category without logging raw bodies or sensitive IDs.

### Evaluation criteria

A passing solution clearly separates **JSON number validity**, **representation precision**, **business min/max bounds**, and **resource authorization**. Fixing SQL parameterization alone or adding only `if (pageSize < 100)` is insufficient; exact IDs, copy/total-work quotas, and consistent cross-runtime contracts must all hold.

## 47. Self-check questions

1. Does JSON number syntax support a leading `+` sign?
2. Why is `01` invalid while `0` and `-0` can be valid?
3. How do `1`, `1.0`, and `1e0` differ before and after parsing?
4. Are `NaN` and `Infinity` part of standard JSON number grammar?
5. Why can `1e400` be syntactically valid JSON yet cause runtime failures?
6. In JS, what value does `JSON.parse("1e400")` typically produce?
7. Up to what limit does binary64 represent every consecutive integer accurately?
8. Why is `Number.isInteger` insufficient for large IDs?
9. Why can't a standard `JSON.parse` reviver recover an already rounded integer?
10. When should string IDs be chosen over JSON numbers?
11. Why can `0.1+0.2` differ from `0.3` in binary64?
12. Why does money usually require integer minor units or decimal strings?
13. Does `JSON.stringify` serialize `BigInt` automatically as a number?
14. What must be validated before calling `BigInt(raw)`?
15. How does `Decimal("0.1")` differ from `Decimal(0.1)` in Python?
16. How does `maxTokenLength` differ from `maximum` in a business schema?
17. Does a body-size limit replace a numeric token limit?
18. Why can huge numeric exponents lead to overflow or underflow?
19. If a parser turns `1e-9999` into `0`, what information is lost?
20. Is `-0` always equivalent to `0` across all business rules and runtimes?
21. Why can `pageSize: 100` still overload a database?
22. Why is `parseInt("20garbage")` a dangerous input check?
23. Why is `Number(true)` unsuitable for validating JSON numeric fields?
24. Does Python's `json.loads` accept `NaN`/`Infinity` by default?
25. Which stage do Python's `parse_int`, `parse_float`, and `parse_constant` inspect?
26. Is Python `bool` a subclass of `int`? What must validation watch out for?
27. What type does Go turn JSON numbers into when decoding into `map[string]any`?
28. What does Go's `UseNumber` solve, and what does it leave unsolved?
29. Which boundary does Java Jackson's `maxNumberLength` protect?
30. Does `BigDecimal` replace scale, range, and quota policies?
31. What precision concerns can JSON Schema `multipleOf` encounter?
32. Why is it dangerous when an API gateway and backend use different duplicate-key rules?
33. Which two independent problems do SQL parameterization and number range validation solve?
34. Why must valid numbers still undergo resource/tenant authorization?
35. Why do output paths or worker counts derived from JSON numbers need separate bounds?
36. What errors do explicit field names like `timeoutMs` and `timeoutSeconds` prevent?
37. How do you avoid overflow when narrowing from `long` to `int32`?
38. Which tests prove invalid numbers are blocked before DB/worker side effects?
39. Why do API bodies with many small values still need aggregate quotas and concurrency limits?
40. What cases must be tested before changing monetary or numeric ID formats across services?

## Conclusion

**JSON number limits** are not a single "greater than 0" check. A JSON number traverses multiple boundaries: **token grammar, parser/runtime representation, precision, business schema, authorization, and execution resources**. Values such as `9007199254740993`, `1e400`, `0.1`, and `-0` demonstrate how numbers can be **syntactically valid yet rounded, overflowed/underflowed, or semantically altered** by a runtime. Accordingly, bound **body bytes, numeric token length, exponents/digits, min/max values, total element counts, and aggregate workload**; enforce strict typing rather than coercing with `parseInt`/`Number`; and use **string IDs, decimal strings, or minor units** whenever precision must be preserved. A schema-compliant number **never replaces SQL/NoSQL parameterization, tenant authorization, or downstream quotas**. Testing from raw JSON across every service down to the DB/worker/output proves your system preserves **exact values, proper permissions, and bounded cost**, rather than merely confirming JSON parsed successfully.
