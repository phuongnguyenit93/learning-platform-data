# Checking Length, Type, Range, and Precision

## Objectives

Input validation is the step that confirms received data matches the contract accepted by the application. In controlling untrusted data, that contract must clearly specify length, data type, value range, and numeric precision. If these limits are vague or enforced only in the UI, malformed, oversized, or unrepresentable data can propagate deep into the system, causing processing failures, business logic errors, excessive resource consumption, or corrupted stored data.

After this lesson, you will be able to:

- Set length limits suited to the unit of measurement, format, and storage capacity.
- Validate data types via strict parsing, avoiding loose coercion or partial-string acceptance.
- Define and enforce lower bounds, upper bounds, and related business conditions.
- Distinguish precision and scale, handling decimal numbers without binary floating-point inaccuracies.
- Design tests for boundary values, Unicode data, numeric overflow, and invalid inputs.

## 1. Why all four properties must be checked

A value can have the right type yet be too long, have the right length yet fall outside the allowed value range, or lie within the range yet carry more decimal digits than the system supports. Each property protects a different boundary.

| Property | Contract to define | Failures if omitted |
| --- | --- | --- |
| Length | Maximum bytes, characters, elements, or nesting depth | Storage rejection, silent truncation, excessive memory or CPU usage |
| Type | String, integer, decimal, boolean, date-time, array, or object | Wrong coercion, ambiguous data, parser errors, or logic bugs |
| Range | Lower bound, upper bound, and relational conditions | Unexpected negative numbers, exceeded limits, invalid dates, or incorrect privilege grants |
| Precision | Supported significant digits and fractional decimal places | Silent rounding, precision loss, monetary discrepancies, or database write failures |

Perform validation on the server at the data-ingestion boundary. Browser-side checks help users catch mistakes early but can be bypassed or modified. APIs, background jobs, file imports, and integrated systems must all enforce the same contract. The database should have matching column types, limits, and constraints as an additional defensive layer.

Validation answers the question "is the value valid for the business?" It does not replace parameterized queries, output encoding, access control, or format-specific sanitization. A string of valid length can still contain dangerous content if subsequently passed unsafely into HTML, SQL, or a shell.

## 2. Length checks

### 2.1. Choose the right unit of measurement

"Length" can mean several things. Before setting `minLength` or `maxLength`, define what the contract is measuring:

- **Bytes:** byte count after encoding, typically needed for request limits, protocols, buffers, or byte-sized storage columns.
- **Unicode code points:** number of code points in a Unicode string. This is often a reasonable measure for text limits at the application layer.
- **Grapheme clusters:** number of user-perceived characters. A visible character can consist of multiple code points, such as a base letter with combining diacritics.
- **Elements:** number of items in an array, list, or dataset.
- **Structural depth and size:** number of nesting levels, property count, or total nodes in JSON/XML.

Programming languages may count strings by bytes, UTF-16 code units, or code points. Therefore, do not assume a `.length` property in every language counts user-visible characters. For instance, an emoji can occupy multiple UTF-8 bytes and multiple UTF-16 code units while appearing as a single symbol to the user.

Check multiple limits if the system requires them. A name field may be capped at 80 grapheme clusters for UI layout while simultaneously capped by UTF-8 bytes to fit a database column. A request needs a total byte limit before parsing to avoid allocating memory for oversized payloads.

### 2.2. Specify whitespace and Unicode handling

Do not automatically trim whitespace or normalize text unless the business contract defines it. For identifier fields, trimming leading/trailing whitespace or normalizing Unicode before validation may make sense, provided the same rule is applied during comparison and storage. For article bodies or passwords, unintended trimming or normalization can alter what the user entered.

If the system uses Unicode normalization, choose an appropriate form—usually NFC for text requiring consistent comparison. After normalization, re-check length because the number of code points or bytes may change. Do not rely on normalization as a standalone security measure.

### 2.3. Enforce limits before resource-intensive processing

Set request size limits at the gateway or web server and re-check them in the application. For structured data, limit element counts, nesting depth, property name length, and total decompressed size if applicable. A JSON payload that is small in bytes can still create a deeply nested structure that causes parsers or recursive logic to consume excessive resources.

Do not wait until database insertion to discover that a field is too long. Some database engines or configurations may reject, warn, or silently truncate data; that behavior must not serve as application validation. Return a clear error instead of silently truncating strings, because truncation can make two distinct identifiers collide or corrupt legal/business content.

Example contract for a `displayName` field:

```text
displayName:
  required: true
  type: string
  trim: according to product policy
  normalization: NFC
  minGraphemes: 1
  maxGraphemes: 80
  maxUtf8Bytes: 240
```

These numbers are examples only. Actual limits must reflect product requirements, display constraints, database limits, and downstream consumers.

## 3. Type checks

### 3.1. Distinguish JSON types from form string types

JSON has string, number, boolean, null, array, and object types. An API may require `quantity` to be a JSON integer, whereas HTML forms typically submit field values as strings. Define the type clearly for each protocol and convert only according to published rules.

For example, if an API requires an integer, the following values should not be treated as arbitrarily equivalent:

```json
[
  { "quantity": 12 },
  { "quantity": "12" },
  { "quantity": 12.5 },
  { "quantity": true },
  { "quantity": null }
]
```

The first case is a JSON integer. The second is a string. The third is a non-integer number. Booleans and `null` are also distinct types. If an API intends to accept numeric strings from forms, define an explicit parsing step and validate the entire string.

### 3.2. Parse strictly, without ambiguous coercion

Avoid parsing functions that accept partial input or implicitly convert out-of-contract values. For example, a function like `parseInt("12abc")` in some environments returns `12`, allowing malformed data through. Likewise, do not treat an empty string, `false`, `null`, and a missing field as the same default value if the business distinguishes them.

A safe parsing flow:

1. Check that the field is present and has the exact protocol-required type.
2. If the input is a numeric string, verify the entire string matches the accepted format, including negative signs, decimal separators, and separator rules.
3. Convert using a parser that checks errors and representation bounds.
4. Validate range after conversion.
5. Use only the validated value in business logic.

Do not implicitly accept thousand separators, locale-specific decimal separators, or scientific notation unless the API specifies them. For example, `1,25`, `1.25`, `1 000`, and `1e3` can be interpreted differently across locales and libraries. APIs should use a clearly documented, locale-invariant format.

### 3.3. Validate structural types and required fields

For objects, validate the schema, the type of each property, required fields, and the policy for unknown fields. For arrays, validate element types and counts. Do not assume that because data parsed as JSON, its inner contents are valid.

For example, an order creation endpoint might require `items` to be an array of 1 to 50 elements, where each element has a properly formatted `productId` identifier and a positive integer `quantity`. Validate every element and the authorization to purchase each corresponding product. Checking only that the top-level value is an array will fail to catch malformed elements.

For enums or statuses, use a defined value allowlist. Never turn an arbitrary string into a class name, method name, column name, or dynamic processing mode.

## 4. Range checks

### 4.1. Explicitly define lower and upper bounds

For every numeric, date-time, or size field, document whether lower and upper bounds are inclusive or exclusive. `minimum` and `maximum` typically represent inclusive bounds; if business logic requires a value strictly greater than 0 and never 0, use a strict greater-than condition.

| Field | Example rule | Notes |
| --- | --- | --- |
| `quantity` | Integer from 1 to 100 | Reject 0, negative numbers, and fractions |
| `discountPercent` | From 0 to 50 | Specify clearly whether exact 0 and 50 are allowed |
| `pageSize` | From 1 to 100 | Enforce server-side default and maximum cap |
| `startDate` | Not after `endDate` | Check relationship between the two fields |
| `fileSize` | Within upload limit | Measure actual bytes, not client-declared value |

Check ranges after parsing and normalization. Do not compare numbers as strings: lexicographical order of `"100"` and `"20"` differs from numerical order. Do not convert with a potentially overflowing operation before comparing, as an overflowed value can turn into a small or negative number.

### 4.2. Avoid numeric overflow and lossy conversions

Parsers must detect values exceeding the representable range of the target type. For example, an integer larger than a 32-bit bound must not silently wrap or be coerced into another value. If data requires a larger range, choose an appropriate numeric type and verify limits across every layer: application, ORM, database, JSON serializer, and integrated systems.

For arithmetic on already-validated values, also consider overflow risk in intermediate results. Two inputs within range do not guarantee their sum or product remains within range. Check bounds prior to arithmetic, use wider numeric types, or use overflow-checked arithmetic operations.

### 4.3. Check dates, times, and business relationships

Dates and times must be parsed according to the published format and an explicit time zone. Do not merely check that a string matches `YYYY-MM-DD`; verify the calendar date exists. For instants, clarify whether the API accepts UTC, an offset, or local time, and convert to a canonical form before comparison.

Some rules cannot be checked on individual fields in isolation. For instance, end date must not precede start date; order quantity must not exceed current inventory; refund amount must not exceed paid amount. Check cross-field conditions on the server, inside an appropriate transaction if underlying data can change concurrently.

## 5. Precision and scale of decimal numbers

### 5.1. Understand both concepts accurately

For decimal types with precision and scale:

- **Precision (p):** total number of digits represented.
- **Scale (s):** number of digits to the right of the decimal point.

For example, `DECIMAL(7,2)` has at most 7 digits in total, of which 2 are fractional digits. Thus the integer part has at most 5 digits; the largest positive value is `99999.99` and the smallest negative value is `-99999.99`.

| Value | Required precision | Scale | Valid for `DECIMAL(7,2)`? |
| --- | ---: | ---: | --- |
| `12.34` | 4 | 2 | Yes |
| `99999.99` | 7 | 2 | Yes |
| `100000.00` | 8 | 2 | No, exceeds precision |
| `12.345` | 5 | 3 | No, exceeds scale unless rounding is allowed |
| `0.01` | 2 | 2 | Yes |

Reconcile the API contract with database column types. If the API allows more digits than the column, data may be rejected or rounded at the storage layer. If the API restricts precision below business needs, users may be unable to enter valid values.

### 5.2. Do not use binary floating-point numbers for exact decimal calculations

`float` and `double` types typically store numbers in binary floating-point representation. Many decimal fractions, such as `0.1`, have no exact finite binary representation. As a result, addition, multiplication, or comparison can introduce tiny errors that affect boundary conditions, currency, or reconciliation.

For money and quantities requiring exact decimals, prefer fixed-point/decimal types or store integers in the smallest defined unit, such as cents. When using minor-unit integers, check for overflow and define conversion/display rules. Never convert through `float` at intermediate steps.

### 5.3. Specify clearly how decimal places are accepted

Decide whether the API accepts fractional digits exceeding the defined scale. Two common policies exist:

- **Reject:** if a field permits only two decimal places, an input of `12.345` is rejected. This policy fits cases where the submitter must explicitly confirm precision.
- **Round per published rules:** the system rounds using a deterministic method such as half-up or half-even. The rule must be clearly documented and applied consistently across layers.

Do not let the database or a library round by default unintentionally. Also decide whether `1.2300` is rejected because it has four digits after the decimal point or accepted because its numeric value equals `1.23`. This is an input contract decision: if scale is checked on written notation, preserve original representation metadata; if scale is a property of the value, use a decimal parser and corresponding comparison rules.

For APIs requiring exact monetary amounts, decimals can be transmitted as strings in an invariant format and then parsed with a decimal library. This prevents precision loss when clients or runtimes handle JSON numbers as floating-point values. API documentation must clearly state format, decimal separator, precision, scale, and rounding policy.

### 5.4. Example of validating a monetary amount

Suppose a system receives `amount` as a decimal string, allowing values from `0.01` to `100000.00` with at most two decimal places. The flow can be described as follows:

```text
if amount is missing or amount is not a string:
    reject("amount must be a decimal string")

if amount does not match the documented decimal format:
    reject("invalid decimal format")

value = parseExactDecimal(amount)
if parsing failed:
    reject("invalid amount")

if value.scale > 2:
    reject("amount supports at most 2 decimal places")

if value < 0.01 or value > 100000.00:
    reject("amount is outside the allowed range")

store value using a fixed-precision decimal column and a parameterized query
```

This is pseudocode; `parseExactDecimal` must be an error-checking decimal parser, not a conversion to `float`/`double`. If the business chooses rounding instead of rejection, replace the scale check step with the published rounding rule and re-validate the range after rounding.

## 6. Combining steps into a validation contract

A practical processing order may look like:

1. **Transport-layer limits:** bound request size, element count, and nesting depth before processing large structures.
2. **Syntactic parsing:** confirm JSON/form or input format conforms to protocol syntax.
3. **Intentional normalization:** apply Unicode normalization, trimming, or formatting rules if required by the contract; do not decode repeatedly.
4. **Type and structure checks:** verify fields, types, enums, required fields, and element types.
5. **Length checks:** measure in the correct unit and enforce limits after relevant normalization steps.
6. **Range and precision checks:** parse accurately, detect overflow, and verify bounds and scale.
7. **Business rules and authorization:** verify cross-field relationships, resource state, and caller permissions.
8. **Safe persistence:** use query parameters, appropriate column types, and database constraints.

Not every field needs every step. The contract should explicitly document which steps apply to each field so endpoints and background jobs do not diverge in implementation.

Short example contract for an order creation API:

| Field | Type | Limits | Additional rules |
| --- | --- | --- | --- |
| `customerNote` | String | Max 500 code points and 1500 UTF-8 bytes | Newlines allowed per policy; encode on display |
| `items` | Array | 1 to 50 elements | Each element must match a valid schema |
| `items[].quantity` | Integer | 1 to 100 | Reject numeric strings or decimals |
| `shippingMethod` | Enum | One of defined codes | Verify method is currently available |
| `declaredValue` | Decimal | `DECIMAL(9,2)`, within business range | Parse exactly; no silent rounding |

The limits in this table are illustrative examples. Real systems must align them across UI, API, database, and integrations.

## 7. Validation error responses

Returning errors should help clients fix data without revealing internal details. Return stable error codes, field names, and brief reasons such as `length_exceeded`, `invalid_type`, `out_of_range`, or `precision_exceeded`. Never return stack traces, query strings, database structures, or sensitive data in messages.

Distinguish missing fields, `null` fields, and empty fields when the contract assigns them different meanings. Do not silently replace invalid values with `0`, empty strings, or defaults that can alter business decisions. When defaults exist, explicitly define when they apply and document that behavior.

Failed validation must halt processing before writing data or performing state-changing actions. For requests with multiple errors, you can return a list of field-level errors, but cap the error count and response size to prevent error reporting from becoming a resource-exhaustion vector.

## 8. Boundary value testing

Do not test only a single typical valid value. For every limit, test values immediately below, equal to, and immediately above the boundary. Add test cases for type mismatches, invalid formats, numeric overflow, and Unicode data.

| Test category | Cases to test | Expected result |
| --- | --- | --- |
| Length | Empty, exact min, exact max, one unit above max | Accept at exact boundaries; reject outside boundaries |
| Unicode | Multi-byte characters, combining marks, emojis, post-NFC strings | Counted in the exact published unit |
| Size | Oversized request, too many array elements, deeply nested JSON | Rejected early via resource limits |
| Type | Number for string, string for number, boolean, `null`, missing field | Handled per schema; no out-of-contract coercion |
| Number parsing | `12abc`, empty string, wrong decimal separator, unsupported scientific notation | Entire malformed value rejected |
| Range | Below min, equal to min, equal to max, above max | Inclusive/exclusive bounds enforced accurately |
| Overflow | Numbers larger than application or database type bounds | Rejected without wrapping or truncation |
| Precision | Exact scale, exceeding scale, exceeding total precision, near-boundary values | Handled per published rejection/rounding policy |
| Relationships | End date before start date, quantity exceeding inventory | Rejected per cross-field rules |

Test both the write path and the read-back path from the database. Confirm that stored values remain intact per the contract and are not silently truncated or rounded by the database, ORM, or serializer. Test APIs, background jobs, and file import flows that write the same data types to prevent any ingestion path from bypassing validation.

## 9. Implementation review checklist

- Does the contract state exact length measurement units and request limits?
- Are checks executed on the server and limits enforced before resource-intensive operations?
- Do parsers verify the entire input and detect overflow?
- Are JSON types, `null`, missing fields, and empty strings properly distinguished?
- Are lower bounds, upper bounds, and cross-field conditions explicitly defined?
- Are precision, scale, numeric formats, and rounding rules aligned with the database?
- Are `float`/`double` avoided for values requiring decimal precision?
- Is invalid data explicitly rejected rather than coerced, truncated, or replaced with defaults?
- Does the test suite cover boundary values, Unicode, overflow, legacy data, and all input paths?

Good validation starts from a concrete data contract. When length, type, range, and precision are consistently defined and enforced on the server, the application can reject unsuitable data before it affects business logic, system resources, or stored records.
