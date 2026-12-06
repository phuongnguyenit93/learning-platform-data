# Representing Large Integers and Precision Limits Across Platforms

## 1. Why Are Large Integers an API Contract Issue?

When designing an integration API, we often mark a field as **integer** and assume every system will receive the same number. However, JSON, programming languages, parsing libraries, databases, and SDK generators can use **different numeric models**. An integer value that is completely valid in the sending system may be rounded, overflow its range, or change format in the receiving system.

Consider two transaction IDs that differ by only one unit:

~~~json
{
  "transactionId": 9007199254740993,
  "sequence": 9007199254740992
}
~~~

A backend using 64-bit integers or arbitrary-precision integers can distinguish these two values accurately. Yet a standard JavaScript client parsing both JSON numbers into the **Number** type may obtain the **same value `9007199254740992`**. When used as lookup keys, record links, authorization checks, or update targets, this bug can cause identifier collisions or reference the wrong transaction.

This is not merely a display issue. **An API is a communication contract between systems**, so the contract must specify:

- Does the field represent an **identifier**, **quantity**, **count**, **version**, **money**, or **timestamp**?
- What are the minimum and maximum value bounds?
- Is the wire representation a **JSON number** or a **JSON string**?
- Which types must each client/server use to parse, store, compare, and serialize **without losing precision**?
- When expanding numeric range or changing a field's type, will older client versions remain compatible?

**Lesson goal:** understand the exact safety thresholds of platforms, choose appropriate data representations for shared APIs, implement lossless conversions, and build a test suite for boundary numbers.

## 2. At Least Three Distinct Layers of Representation

We must distinguish **JSON text on the wire**, **parsed values in the application**, and **storage data types**.

~~~text
Service A                       JSON/HTTP                          Service B
+----------------+           +------------------+             +------------------+
| int64/BigInteger| --serialize--> | 9007199254740993 | --parse--> | Number / int64 / |
| in memory       |           | or "900..."      |             | BigInt / string  |
+----------------+           +------------------+             +------------------+
       |                                                               |
       v                                                               v
  DB BIGINT/NUMERIC                                            DB, cache, logs,
                                                               SDK, system C...
~~~

**Layer 1 — JSON.** JSON has a single **number** value kind and does not distinguish **int32**, **int64**, **uint64**, or **float64**. JSON syntax permits integers longer than 16 digits, but does not require every processor to preserve every digit of that number. A number enclosed in quotes is a **string**, a different JSON type.

**Layer 2 — Runtime and parser.** JavaScript **Number** typically uses IEEE 754 binary64 representation; Java has **int**, **long**, **BigInteger**; Python has arbitrary-precision **int**; Go has **int64**, **uint64**, **math/big.Int** and some JSON parsing paths that default to **float64**. The same JSON text can produce different internal values.

**Layer 3 — Storage and downstream integrations.** An SQL **BIGINT** column is typically a signed 64-bit integer; **NUMERIC/DECIMAL** can represent a larger range depending on configuration. Caches, logging tools, analytics systems, browsers, and SDK libraries may convert types differently again. Being correct in the first backend **is not enough** to guarantee correctness at the end of the chain.

Therefore, every type conversion is a point to verify: **serialize → parse → validate → transform → persist → read → serialize**.

## 3. The Most Critical Threshold: JavaScript Number and 2^53 − 1

### 3.1. “Safe” Differs from “Representable”

JavaScript **Number** is a 64-bit binary floating-point format (*binary64*). This type has 53 bits of significand precision. It can accurately represent every integer in the range:

**−(2^53 − 1) to +(2^53 − 1)**

Specifically:

~~~text
Number.MIN_SAFE_INTEGER = -9007199254740991
Number.MAX_SAFE_INTEGER =  9007199254740991
~~~

This is the **safe integer range**: every integer within it can be represented exactly and distinguished from adjacent integers. Do not misunderstand this to mean every integer outside the range is unrepresentable: for instance, **2^53 = 9007199254740992** is still represented exactly. The issue is that **the very next number, `9007199254740993`, can no longer be distinguished** using regular `Number`.

~~~javascript
console.log(Number.MAX_SAFE_INTEGER);
// 9007199254740991

console.log(9007199254740992 === 9007199254740993);
// true: the second literal is rounded when creating the Number

const fromJson = JSON.parse('{"id":9007199254740993}');
console.log(fromJson.id);
// 9007199254740992

console.log(Number.isSafeInteger(fromJson.id));
// false
~~~

Remember: **Number.isSafeInteger** only detects that a value lies outside the safe range. It **does not recover the original number** after parsing has rounded it.

To represent that number accurately, JavaScript can use **BigInt**:

~~~javascript
const exact = 9007199254740993n;
console.log(exact.toString());    // "9007199254740993"
console.log(exact + 1n);          // 9007199254740994n
~~~

However, **BigInt does not automatically serialize with JSON.stringify** without a conversion policy:

~~~javascript
JSON.stringify({ id: 9007199254740993n });
// TypeError: Do not know how to serialize a BigInt
~~~

If the contract specifies IDs as decimal strings, convert **BigInt to string before building JSON**, and parse back from string.

### 3.2. Comparison of Common Numeric Ranges

| Type / Limit | Relevant Value Range | Integration Characteristics |
| --- | --- | --- |
| Signed 32-bit integer | −2,147,483,648 to 2,147,483,647 | Common in SDKs and legacy systems; prone to overflow with large IDs |
| JavaScript Number (safe integer) | −9,007,199,254,740,991 to +9,007,199,254,740,991 | Safe for all integers inside range; outside range requires careful representation |
| Signed 64-bit integer (*int64*) | −9,223,372,036,854,775,808 to +9,223,372,036,854,775,807 | Holds many IDs, counters, and integers larger than the safe Number threshold |
| Unsigned 64-bit integer (*uint64*) | 0 to 18,446,744,073,709,551,615 | Exceeds even the positive range of `int64` |
| BigInt / BigInteger | Arbitrary precision, bounded by resources and application policy | Preserves very large integers; requires clear conventions when exchanging JSON |
| SQL DECIMAL/NUMERIC | Depends on DBMS and declared precision/scale | Suitable when exact decimals or integers exceeding `BIGINT` are needed |

A valid **int64** can far exceed the **safe Number** range. Even if server source code, API schemas, and databases all state **int64**, that **does not automatically guarantee** a browser client will receive the exact integer.

### 3.3. “Integer” Is Not Synonymous with “Exact Real Number”

These are two related but distinct problems:

- **Large integers:** the issue lies in exact-digit limits or range of the representation type, e.g., ID **9007199254740993**.
- **Decimal numbers:** most decimal fractions like **0.1** have no finite representation in binary64; arithmetic can exhibit errors even for very small numbers.

~~~javascript
console.log(0.1 + 0.2 === 0.3);
// false
~~~

For money, exchange rates, and quantities requiring exact arithmetic, choose a preserved integer **minor unit** or an **exact decimal type**. Converting every number to `BigInt` does not solve arithmetic with fractional parts; `BigInt` **does not represent fractions**.

## 4. Integration Example: Identifiers, Money, Counters, and Time

Suppose payment system A emits events to an API gateway, web app, reconciliation service B, and data warehouse.

~~~json
{
  "eventId": "9007199254740993",
  "accountId": "18446744073709551615",
  "amountMinorUnits": "12500000000000001",
  "currency": "VND",
  "revision": "9223372036854775807",
  "occurredAt": "2026-11-27T09:30:00Z"
}
~~~

In this example contract, large integer fields are encoded as **decimal strings** for safe transmission even through JavaScript clients.

| Field | Meaning | Recommended Handling |
| --- | --- | --- |
| **eventId** | Event identifier, potentially very long | Treat as an opaque string/ID; do not perform addition or subtraction |
| **accountId** | Account code in the `uint64` range | Transmit intact as a string; validate against published range |
| **amountMinorUnits** | Count of smallest currency units | Parse with `BigInt`/`BigInteger` or an appropriate `Decimal`; define unit per currency |
| **revision** | Monotonically increasing version counter | Parse as exact integer for comparison/concurrency checks |
| **occurredAt** | Timestamp when the event occurred | Use a timezone-explicit RFC 3339/ISO 8601 string instead of an unsafe nanosecond number |

**Note:** this is an **example contract**, not a universal rule for all APIs. A service whose clients all support exact `int64` might choose JSON number. However, a shared contract for web, backend, and multiple languages should be designed around **platforms at risk of data loss**.

One should also not assume every identifier is an integer. IDs may have prefixes, leading zeros, hyphens, or format changes later. If arithmetic is not needed, **string is a more natural and durable representation for IDs**.

## 5. Decision: JSON Number or Decimal String?

### 5.1. When Is JSON Number Appropriate?

Example:

~~~json
{
  "pageSize": 50,
  "retryCount": 3,
  "activeItemCount": 1200
}
~~~

These values have small ranges, explicit bounds, and can be processed accurately on common platforms. JSON number is simple and convenient for validation and direct arithmetic.

**Choose JSON number for large integers only when** you have verified that every party in the integration chain—including parsers, SDKs, middleware, databases, and operational tools—preserves the entire value range accurately. Do not infer this solely from a **format: int64** label in documentation.

### 5.2. Decimal Strings for Large Integers

Example:

~~~json
{
  "orderId": "9007199254740993",
  "version": "9223372036854775807"
}
~~~

When using decimal strings with consistent rules, clients receive every character intact and can choose an exact integer type if calculation is needed. In return, **syntax and range validation** are required, and numeric ordering must not be done via plain string comparison.

**Recommended convention for signed decimal integer strings:**

- Use only ASCII digits **0–9** and an optional leading **-** sign.
- Allow **"0"** but disallow **"-0"**, **"+0"**, **"00"**, **"01"**, or **"-01"** in canonical form.
- Do not use thousands separators, whitespace, decimal points, or scientific exponent notation.
- Explicitly define min/max values and maximum digit count.
- Parse with an exact integer type; format output back into canonical form.
- For opaque IDs, apply separate ID conventions: **"00123"** may be a valid ID distinct from **"123"**, so do not normalize unless required by the contract.

Illustration table:

| Value on the Wire | If Field Is a Canonical Integer String | If Field Is an Opaque ID |
| --- | --- | --- |
| **"0"** | Valid if domain permits 0 | Valid if ID rules permit |
| **"-12"** | Valid if domain includes negative numbers | Depends on ID convention |
| **"00012"** | Invalid due to leading zeros | May be valid and must be preserved intact |
| **"1e6"** | Invalid under this decimal string convention | May be a normal character code |
| **"9223372036854775808"** | Invalid if field is bounded to signed `int64` | May be valid if ID domain permits |

### 5.3. Quick Selection Table

| Need | Typically Suitable Wire Representation | Additional Definitions Required |
| --- | --- | --- |
| Small counts, guaranteed within safe range | JSON number | `min`/`max`, integer, business limits |
| Cross-platform large integers | Decimal JSON string | Signed/unsigned, range, canonical syntax |
| Distributed IDs, order codes, identifier tokens | JSON string | Length, allowed characters, opacity, case sensitivity |
| Money in smallest currency unit | Decimal JSON string if safe range may be exceeded | Currency, unit, sign meaning, rounding rules on conversion |
| Money/measurements with exact decimal places | Decimal JSON string with scale rules or amount/scale structure | Precision, scale, rounding, limits |
| Timestamps requiring timezone and high precision | RFC 3339 string with agreed precision | UTC/offset, fractional second digits, timezone, normalization rules |
| Version for optimistic locking | Opaque ETag or exact integer string | Comparison method, monotonicity, update conflicts |

Wire representation decisions belong in the **API contract**, not just in backend type annotations.

## 6. Example of Precision Loss Across a Single JSON Round-Trip

### 6.1. The Bug Starts Before Business Validation

~~~javascript
const source = '{"id":9007199254740993}';
const parsed = JSON.parse(source);

console.log(parsed.id);
// 9007199254740992

console.log(JSON.stringify(parsed));
// {"id":9007199254740992}
~~~

Even if the producer wrote the exact number, a single parse into **Number** followed by serialization alters the value. If a forwarding service receives JSON and re-emits JSON, this corruption can occur without any arithmetic in business logic.

Calling **BigInt(parsed.id)** afterward cannot fix it: the value was already rounded in **parsed.id**. At that point `BigInt` merely converts the **wrong value** to a higher-precision type.

~~~javascript
const damaged = JSON.parse('{"id":9007199254740993}').id;
console.log(BigInt(damaged).toString());
// "9007199254740992" — original data cannot be recovered
~~~

### 6.2. Correct: Receive String, Validate, Parse with BigInt

~~~json
{
  "id": "9007199254740993"
}
~~~

~~~javascript
const payload = JSON.parse('{"id":"9007199254740993"}');
const id = BigInt(payload.id);

console.log(id === 9007199254740993n);
// true

const wire = JSON.stringify({ id: id.toString() });
console.log(wire);
// {"id":"9007199254740993"}
~~~

This flow preserves digits. However, **BigInt(...)** accepts some string forms outside the contract convention (such as leading whitespace or `"0x..."`). Therefore, real APIs should **validate syntax against published rules before parsing**, then **validate the value range**.

### 6.3. Pitfall When Comparing Numeric Strings

~~~javascript
console.log("20" > "100");
// true: lexicographical comparison, not numeric value

console.log(BigInt("20") > BigInt("100"));
// false
~~~

If numbers must be **sorted by value**, compare using exact integers on the backend or client. If used purely as **IDs**, do not infer ordering or continuity from the digits inside the ID.

## 7. Syntax and Range Validation in JavaScript/TypeScript

The example below accepts a **canonical signed integer string** within the **int64** range. The output is a **BigInt**, preserving the number independently of `Number`'s safe range.

~~~typescript
const MIN_INT64 = -(1n << 63n);
const MAX_INT64 = (1n << 63n) - 1n;

// "0" or non-zero integer, optional minus sign.
// Rejects -0, +1, 01, -01, exponents, whitespace...
const CANONICAL_INTEGER = /^(0|-?[1-9][0-9]*)$/;

function parseInt64String(input: unknown): bigint {
  if (typeof input !== "string") {
    throw new Error("expected_decimal_string");
  }

  // Signed int64 is at most 20 characters long, including the minus sign.
  if (input.length === 0 || input.length > 20 ||
      !CANONICAL_INTEGER.test(input)) {
    throw new Error("invalid_integer_syntax");
  }

  const value = BigInt(input);
  if (value < MIN_INT64 || value > MAX_INT64) {
    throw new Error("integer_out_of_range");
  }

  return value;
}

const largest = parseInt64String("9223372036854775807");
console.log(largest.toString());
// "9223372036854775807"

// Invalid cases:
// parseInt64String("9223372036854775808");  // exceeds max int64
// parseInt64String("-9223372036854775809"); // below min int64
// parseInt64String("0005");                 // non-canonical
// parseInt64String(9223372036854775807);    // not a string
~~~

Note: this function is for **one specific field type**. Do not apply the same rule to opaque IDs if the ID allows leading zeros or non-digit characters.

If the contract is **uint64**, the range to check is:

~~~text
MIN_UINT64 = 0
MAX_UINT64 = 18446744073709551615
~~~

When converting **BigInt → Number**, do so only after verifying **the value lies within the safe integer range**; otherwise keep `BigInt` or string:

~~~javascript
function toSafeNumber(value) {
  if (value < BigInt(Number.MIN_SAFE_INTEGER) ||
      value > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("unsafe_number_conversion");
  }
  return Number(value);
}
~~~

**Do not use** **parseInt(...)** or **Number(...)** to convert a large integer string to `Number` before checking, because information may already be lost in the initial conversion step.

## 8. Differences Across Languages and Libraries

| Platform | Common Types / Parse Paths | Primary Risk | Handling |
| --- | --- | --- | --- |
| JavaScript/TypeScript | JSON number → **Number** | Precision loss outside safe integer range | Transmit string and use **BigInt**/exact integer library |
| Java | **int**, **long**, **BigInteger** | `int`/`long` overflow, overly narrow DTO choice | Choose **BigInteger** if exceeding `long`; validate range before casting |
| Python | Arbitrary **int** when JSON parser reads integer token | Python itself reads accurately, yet may emit unsafe JSON numbers for clients | Distinguish JSON wire from Python type; emit string if contract requires |
| Go | **int64**, **uint64**, **math/big.Int** | Decoding JSON into **map[string]any** turns numbers into `float64` | Use structs with exact types, **json.Number/UseNumber**, or string per contract |
| C#/.NET | **int**, **long**, **BigInteger**, **decimal** | Type limits and JavaScript/DTO interop | Declare exact types, check ranges, configure compatible serialization |
| SQL | **INTEGER**, **BIGINT**, **DECIMAL/NUMERIC** | Column limits, insert errors, implicit casting | Match database schema to API domain and test boundary values |

### 8.1. A Backend with Large Types Can Still Emit Unsafe Data

A Java API with a **long transactionId** field can serialize to:

~~~json
{
  "transactionId": 9223372036854775807
}
~~~

This is valid JSON. Java can hold the exact value, but a JavaScript client using standard **JSON.parse** may round it. The **long** annotation in Java code does not protect other clients. If the shared contract chose string, the response should be:

~~~json
{
  "transactionId": "9223372036854775807"
}
~~~

### 8.2. Python Does Not Guarantee Safety for JavaScript Clients

Python normally reads JSON integer tokens into exact **int**:

~~~python
import json

data = json.loads('{"id":9007199254740993}')
assert data["id"] == 9007199254740993

# Still emits JSON number without a separate wire rule:
print(json.dumps(data))
# {"id": 9007199254740993}

# Under string contract:
data["id"] = str(data["id"])
print(json.dumps(data))
# {"id": "9007199254740993"}
~~~

In-memory accuracy in Python is necessary but **not sufficient** for end-to-end compatibility.

### 8.3. Go and Dynamic Data Maps

In Go, decoding a JSON number into **interface{} / any** by default via **encoding/json** turns the number into **float64**. This is a significant risk if a proxy or service processes JSON through dynamic maps. Use **Decoder.UseNumber** to preserve digits as **json.Number** and then parse with validation using **strconv** or **math/big**; or use DTOs with explicit string/`int64` fields per contract.

Regardless of language, avoid intermediate types with lower precision than the data's value domain.

## 9. Describing Contracts in OpenAPI and JSON Schema

### 9.1. JSON Number with Published Safe Bounds

If a count field always stays within the safe range, it can be declared as an integer with bounds:

~~~yaml
type: integer
minimum: 0
maximum: 9007199254740991
description: Non-negative count within the JavaScript Number safe range.
example: 1000
~~~

Schema validators still need to run on untransformed values. If the data flow can round values **before validation**, min/max checks alone cannot recover the original number.

### 9.2. Large Integer Strings in OpenAPI 3.1

Example response/event contract allowing string IDs, `int64` versions, and large currency minor units. The contract below uses **string** on the wire, not **type: integer**, for these fields:

~~~yaml
openapi: 3.1.0
info:
  title: Integration Ledger API
  version: 1.0.0
components:
  schemas:
    LedgerEvent:
      type: object
      additionalProperties: false
      required:
        - eventId
        - revision
        - amountMinorUnits
        - currency
      properties:
        eventId:
          type: string
          minLength: 1
          maxLength: 64
          description: Opaque ID; do not parse as number.
          examples:
            - "9007199254740993"
        revision:
          type: string
          pattern: '^(0|[1-9][0-9]*)$'
          maxLength: 19
          description: Non-negative integer string, bounded within signed int64.
          examples:
            - "9223372036854775807"
        amountMinorUnits:
          type: string
          pattern: '^(0|-?[1-9][0-9]*)$'
          maxLength: 40
          description: Number of smallest currency units; range defined by business rules.
          examples:
            - "12500000000000001"
        currency:
          type: string
          pattern: '^[A-Z]{3}$'
          examples:
            - VND
~~~

**Limitations of the schema above:** `pattern` and **maxLength** only restrict syntax/length; they **do not prove** a numeric string lies within `int64`. The string **"9999999999999999999"** has 19 digits and matches the pattern, yet exceeds **9223372036854775807**. The service must parse accurately and check **min/max** at the business layer or use an appropriate custom validator. Likewise, a three-letter **currency** does not guarantee a valid currency code; validate against supported currency catalogs.

**format: int64** paired with **type: integer** in OpenAPI is formatting guidance for client generators. It **does not change** the JSON number type into a string and **does not force** every client to use `BigInt`. For large integer strings, declare **type: string** with explicit constraints, and verify that generated SDKs preserve the string type.

### 9.3. The Contract Must Specify Values, Not Just Types

A good description for a large-value field should state:

- Wire type: JSON string, base 10, no scientific notation or separators.
- Signed/unsigned, exact boundaries, whether `0` and negative numbers are allowed.
- Business unit, such as **minor units**, item count, or nanoseconds.
- Whether it is an **opaque ID**; if so, clients must not infer numeric ordering.
- Which error code is returned for invalid representations, and whether the response includes stable paths/error codes.
- Versioning and backward-compatibility policies for older clients.

Do not vaguely write “64-bit ID” in documentation and expect each team to pick compatible types independently.

## 10. Money, Time, IDs, and Version Numbers: Four Different Problems

### 10.1. Money and Smallest Units

When representing money via **amountMinorUnits**, define the smallest unit per **currency** and payment system rules. For example, under a contract where 1 unit equals 1 VND, the value **"125000"** means **125,000 VND**. Other currencies may have different decimal places and minor units. Do not assume a single multiplier across all currencies.

Example:

~~~json
{
  "currency": "VND",
  "amountMinorUnits": "125000"
}
~~~

If monetary totals can exceed the safe `Number` range, parse **amountMinorUnits** with `BigInt` or an exact decimal type. When money calculations involve division, taxes, or FX rates, specify **precision/scale and rounding**, rather than merely converting integers to `BigInt`. Monetary results cannot be rounded arbitrarily by individual services.

### 10.2. Time: Milliseconds May Be Safe, Nanoseconds May Not

Unix timestamps in **milliseconds** in the current era are on the order of **10^12**, still below **2^53 − 1**. However, timestamps in **nanoseconds** are on the order of **10^18**, exceeding the safe `Number` range.

~~~json
{
  "occurredAt": "2026-11-27T09:30:00.123456789Z"
}
~~~

An RFC 3339 string clearly conveys the instant and transmitted precision. However, **many time libraries retain only milliseconds or microseconds by default**; parsing a string with nine fractional second digits does not imply the backend preserves all nine digits by default. The contract must define acceptable resolution and verify that libraries actually preserve it.

If an API uses **epochNanoseconds** as an integer, transmit it as a decimal string and specify epoch rules, timezone, range, and parse type.

### 10.3. IDs: Usually Not Numbers for Arithmetic

Consider two identifiers:

~~~json
{
  "customerId": "000123",
  "relatedCustomerId": "123"
}
~~~

If IDs are opaque, these can be **two distinct values**. Converting both to the number `123` loses information and can corrupt entity mapping. Nor should IDs be used to compute distances, predict the next ID, or sort business order unless explicitly stated by the contract.

Large IDs also directly impact **access security**: rounding an ID before checking permissions or constructing resource paths can lead to querying the wrong object. Keep strings intact across all authorization layers, cache keys, and data access calls.

### 10.4. Versions, Sequences, and Optimistic Concurrency

Monotonically increasing version fields such as **revision** carry ordering semantics. If rounded, two different versions can appear identical, causing concurrent modification checks to fail.

In HTTP, **ETag** can be used as an opaque value sent conditionally via **If-Match**:

~~~http
GET /v1/accounts/acc_42 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "rev-9223372036854775807"
Content-Type: application/json

{
  "accountId": "acc_42",
  "revision": "9223372036854775807"
}
~~~

~~~http
PATCH /v1/accounts/acc_42 HTTP/1.1
If-Match: "rev-9223372036854775807"
Content-Type: application/json

{
  "displayName": "Customer An"
}
~~~

The ETag example above is illustrative. An **ETag is not required to contain a version**, and clients should treat it as an opaque token rather than parsing or incrementing it. When a precondition fails, the server may return **412 Precondition Failed** per HTTP semantics.

## 11. Silent Conversion Paths That Corrupt Data

### 11.1. Passing Through Gateways, SDKs, or Logging Systems

A gateway might read a body into a dynamic map, inject a field, and re-serialize it. If the first step uses binary64, large numbers are already altered. Likewise, spreadsheets, analytics systems, message consumers, or ETL tools may auto-infer numeric types and drop digits.

Test **round-trips through intermediate components**, not just direct server calls.

### 11.2. Narrow Casting and Overflow

A value within `uint64` that exceeds `int64`, such as **18446744073709551615**, cannot be represented by **signed int64**. Depending on language or framework, casting may error, overflow, or yield unexpected results.

Cast only after validating the range. Do not truncate digits, round, or apply modulo to “fit” a range if the contract defines no such handling.

### 11.3. Non-Canonical Integer Strings

Decide explicitly whether the following values are accepted:

~~~json
{
  "a": "+12",
  "b": "0012",
  "c": "12.0",
  "d": "1.2e1",
  "e": " 12 ",
  "f": "-0"
}
~~~

Under the **canonical integer string convention** in Section 5, all of these are **rejected**. This eliminates multiple equivalent spellings for the same value, helping signature verification, normalized string comparisons, and consistent logging.

If using **JSON number** directly, JSON syntax allows exponent forms like **1e3**, whereas **"1e3"** is still just a string and is not automatically allowed in a canonical decimal string field.

### 11.4. Comparison Order and Pagination

Sorting numeric strings alphabetically produces different results from numeric sorting. If pagination keys carry numeric ordering semantics, compare using exact integers or use keys with a pre-designed ordering scheme.

In paginated APIs, do not substitute string ID comparison for numeric comparison merely because IDs consist solely of digits. For opaque IDs, use server-generated cursors and explicitly define pagination order.

### 11.5. Overly Long or Extreme Payloads

Using strings does not mean permitting arbitrary lengths. A request containing millions of digits can consume excessive CPU/memory when parsed into `BigInt`. You should:

- Limit string length **before parsing**.
- Limit range to the business type, such as signed `int64` or `uint64`.
- Limit overall request size, message size, and processing rate per system policy.
- Return clear errors when syntax is invalid or range is exceeded.

This is both data validation and a **reliability and performance** decision for integration APIs.

## 12. Migrating from Legacy Numeric Fields to Strings Compatibly

Suppose v1 of an API returns:

~~~json
{
  "orderId": 12345
}
~~~

Older apps expect **orderId** as a JSON number. When moving to large 64-bit IDs, silently changing it to **"orderId": "9007199254740993"** within the same contract can break old clients because the **JSON type changed**. Conversely, keeping `number` while expanding the range can cause JavaScript clients to **keep running with corrupted data**. Both are compatibility-impacting changes.

A possible migration path:

1. **Inventory clients and data flows:** identify whether SDKs, gateways, web apps, ETL, storage, and parsers support `int64`/`BigInt`.
2. **Define the new contract:** publish **orderId** as a decimal string, along with its range and ID conventions, in a new API version or a clearly named new field.
3. **Support a transition period if needed:** for example, add a string **orderIdText** field in the old response so clients can migrate gradually, while never emitting precision-lost values into the old numeric field. Clearly define which field is canonical and the range-limit policy for the legacy field.
4. **Migrate clients:** update DTOs, ID comparisons, cache keys, URLs, logs, schemas, and tests. Changing a single JSON field without updating downstream data paths may leave bugs unresolved.
5. **Monitor and retire legacy paths per versioning policy:** measure legacy usage, announce transition deadlines, and deprecate only according to compatibility commitments.

If existing data has already been rounded, **converting the type to string does not automatically restore the original ID**. Reconcile against an authoritative, accurate data source to detect and repair errors.

### 12.1. Numbers in Paths and Query Parameters

Values in URLs are inherently **textual**, for example:

~~~http
GET /v1/transactions/9007199254740993 HTTP/1.1
~~~

The server should validate the path ID as a string against identifier rules. Clients **do not need to and should not** convert path IDs to `Number` before constructing the URL. Similarly, query parameters use text representation and must be parsed per contract rather than relying on default framework type inference.

## 13. Error Responses and Precision Controls

When a client sends an invalid representation or out-of-range value, the API should return machine-readable error codes. For example, an endpoint requiring **revision** as an integer string in `int64` range receives:

~~~json
{
  "revision": "9223372036854775808"
}
~~~

Sample response:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-integer",
  "title": "Invalid integer value",
  "status": 422,
  "errors": [
    {
      "path": "/revision",
      "code": "integer_out_of_range",
      "message": "revision must be in range 0..9223372036854775807."
    }
  ]
}
~~~

The **errors** field is an extension of the example API, not a required field of Problem Details. HTTP **400** or **422** is a choice depending on the service's error convention; what matters is being **consistent and documented**.

Clearly separate error codes:

- **expected_decimal_string:** JSON number passed instead of string.
- **invalid_integer_syntax:** contains plus sign, leading zeros, whitespace, exponent, or disallowed characters.
- **integer_out_of_range:** syntactically valid string exceeding published range.
- **unsafe_number_conversion:** an internal component attempted to convert an out-of-safe-range number to `Number`.
- **unsupported_currency_or_unit:** valid integer missing or violating business unit rules.

In logs and telemetry, if values must be logged for tracing, **keep them in exact string form**; avoid letting log pipelines coerce them into floats. For sensitive identifiers or financial data, apply appropriate logging limits/redaction and access controls.

## 14. Cross-Platform Test Matrix

An API accepting a non-negative **revision** string up to **signed int64** should include at least the following cases. For each case, inspect the **raw JSON body**, parsed object, stored data, and JSON returned after a write/read round-trip.

| # | Input for **revision** | Expectation |
| --- | --- | --- |
| 1 | **"0"** | Valid, value 0 |
| 2 | **"1"** | Valid |
| 3 | **"2147483647"** | Valid; max `int32` boundary |
| 4 | **"2147483648"** | Valid; larger than `int32` yet within `int64` |
| 5 | **"9007199254740991"** | Valid; exact safe `Number` threshold |
| 6 | **"9007199254740992"** | Valid as string; outside safe `Number` range |
| 7 | **"9007199254740993"** | Valid as string; must remain distinct from row 6 |
| 8 | **"9223372036854775807"** | Valid; max `int64` |
| 9 | **"9223372036854775808"** | Reject: exceeds max `int64` |
| 10 | **"-1"** | Reject: `revision` only permits non-negative values |
| 11 | **"01"** | Reject: non-canonical due to leading zero |
| 12 | **"-0"** | Reject: non-canonical |
| 13 | **"1e3"** | Reject: exponent string |
| 14 | **"1.0"** | Reject: contains decimal point |
| 15 | **" 12 "** | Reject: contains whitespace |
| 16 | **""** or **null** | Reject: empty / wrong type |
| 17 | JSON number **9007199254740993** | Reject: wrong wire type before reaching `Number` |
| 18 | JSON Boolean **true** | Reject: wrong type |
| 19 | **"9999999999999999999999999999"** | Reject: exceeds range or length |
| 20 | Two passes through gateway with **"9007199254740993"** | Must preserve exact string after parse/serialize, not turn into **"9007199254740992"** |

Add similar test suites for **uint64**, signed monetary amounts, opaque IDs, and nanosecond-precision timestamps. Do not use JavaScript `Number` itself to construct **expected values** for large-integer tests, because the test oracle could also be rounded. Use **string literals** or `BigInt`.

### 14.1. Three Reference Integration Tests

**A. ID collision:** create two objects with IDs **"9007199254740992"** and **"9007199254740993"**. After passing through the API and cache, they must remain **two distinct keys**.

**B. Version ordering:** verify that **"100"** is greater than **"20"** using exact integer comparison, not lexicographical string comparison.

**C. Forwarding across SDK and gateway:** pass **"9223372036854775807"** through JS SDK → HTTP gateway → Java/Go service → message queue → Python consumer → API response. At every hop, the string and numeric meaning must remain intact. If any hop converts it into a JSON number, verify safe range or treat it as a contract violation.

## 15. Design Questions for API Authors

Before publishing a numeric-looking field, the integration team should answer:

1. **Is this value used for arithmetic or only identification?** If it is an ID, prefer an opaque string.
2. **What are the current and largest future value ranges?** Consider 32-bit, 53-bit safe, signed/unsigned 64-bit, and future growth.
3. **Are there JavaScript clients or intermediate layers using `Number`?** If yes, large integers should use strings on the wire.
4. **Does the data have fractional parts or monetary/time units?** Define scale, precision, rounding, and timezone.
5. **Does the schema describe the exact JSON wire type?** Distinguish **type: integer** from **type: string**; do not rely solely on **format: int64**.
6. **Are syntax, range, and length validated before parsing?** Prevent type overflow or unbounded resource consumption.
7. **Are there any conversions through `Number`/`float64` or implicit casts?** Inspect gateways, logs, ETL, SDKs, and databases.
8. **If changing wire types or expanding ranges, how will old clients handle it?** Plan versioning and migration.
9. **Are there boundary and round-trip tests?** Specifically test adjacent numbers around **2^53** and both ends of **int64/uint64**.

## 16. Takeaways

- JSON **number** does not guarantee every runtime will preserve 64-bit integers; each runtime and parser has its own supported range.
- JavaScript **Number.MAX_SAFE_INTEGER = 9007199254740991**. The number **9007199254740993** may be read as **9007199254740992**, and data lost during parsing cannot be recovered by casting to `BigInt`.
- **BigInt/BigInteger** supports large integers in memory, yet the JSON contract must still choose a wire representation. Using **decimal strings** is a common, explicit, and controllable approach for cross-platform integration.
- **IDs, money, versions, and timestamps** have different semantics. Do not reuse a single type choice merely because they all contain digits.
- **OpenAPI, validation, SDKs, and databases** must all adhere to the contract regarding wire type, range, and unit. For large integers, test the full end-to-end path across platforms to ensure no digits are lost.

A good API contract does not stop at the word **integer**: it defines **how an integer value is represented, validated, transmitted, and interpreted so that every party receives the exact same value**.
