# Distinguishing string, number, boolean, date, and enum

## Objectives and Scope

Every input field requires a clear data type and value contract. If an application treats all data as strings, or performs implicit type coercion according to runtime defaults, values such as `"false"`, `"0"`, `"2026-02-31"`, or `"12abc"` can be interpreted differently from what the API intended. That discrepancy leads to business logic bugs, broken access control, inconsistent data, and sometimes security vulnerabilities.

This lesson belongs to the **Data Types and Constraints** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. The domain focuses on designing controls for untrusted data entering and leaving an application; distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. Identifying the right data type is the foundational layer for preventing injection, XSS, unsafe file handling, and data leakage through logs, APIs, or shells.

The focus of this lesson is distinguishing five common groups:

- **string**: text, identifiers, or character data governed by rules.
- **number**: integers or decimals with a defined value domain and precision.
- **boolean**: a logical value that is strictly `true` or `false`.
- **date/time**: a calendar date, an instant in time, or a duration; each has a distinct meaning and representation.
- **enum**: a value chosen from a defined set of codes.

A data type answers the question “what kind of value is this?”. A constraint answers “which values of that type are accepted?”. A `number` field still needs min/max bounds, precision, and units; a `string` field still needs length limits, Unicode rules, and a grammar; an `enum` still needs state and transition-permission checks. Validation must happen on the server before data is used in any business operation.

## 1. Data types are part of the API contract

Do not infer a data type from the field name alone. `accountNumber` may be a string because leading zeros must be preserved; `quantity` is usually an integer; `isEnabled` is a boolean; `birthDate` is a calendar date; `status` is an enum. Both the business meaning and the wire-format representation must be defined explicitly.

| Type | Example JSON representation | Meaning | Common constraints |
| --- | --- | --- | --- |
| string | `"00127"`, `"Lan Nguyễn"` | Text or character-formatted code. | Length, charset/Unicode, grammar, whitespace, pattern, and uniqueness. |
| number | `127`, `19.95` | Numeric quantity suitable for arithmetic. | Integer/decimal, min/max, precision, unit, safe range. |
| boolean | `true`, `false` | Two-state logical flag. | Accept exact booleans; rules for absent or null values. |
| date/time | `"2026-12-12"`, `"2026-12-12T09:30:00+07:00"` | Calendar date or instant according to the chosen standard. | Format, valid calendar date, offset/time zone, time range. |
| enum | `"pending"`, `"approved"` | Code belonging to a finite set of options. | Allowed code set, current state, permitted state transitions. |

JSON does not have native date or enum types. Dates and enums are typically transmitted as strings, yet the server must still parse and validate them according to their own semantics. Also remember that query parameters, path parameters, and HTTP headers are usually provided by frameworks as strings; you cannot assume they are already numbers or booleans just because parameter names suggest so.

For example, the following JSON contains different types:

```json
{
  "accountCode": "00127",
  "quantity": 3,
  "isActive": false,
  "startDate": "2026-12-12",
  "status": "pending"
}
```

`accountCode` is a string to preserve leading zeros; `quantity` is an integer number; `isActive` is a boolean; `startDate` is a string in JSON but must be parsed as a calendar date; `status` is a string in JSON but must match a server-defined enum.

### 1.1. No implicit coercion

Implicit coercion causes the same input to produce different results across languages, frameworks, or library versions. For example, in JavaScript:

```js
Boolean("false")  // true: non-empty strings are truthy
Number("12abc")   // NaN
Number("")        // 0
String(false)     // "false"
```

These conversions can be useful in internal computations, but they are not an input-parsing policy. In particular, never use `Boolean(value)` to read flags from a query string or form. Accept only the representations declared in the contract, convert explicitly, and reject ambiguous cases.

For example, the query `?enabled=false` is typically returned by frameworks as the string `"false"`. If the code uses `if (Boolean(query.enabled))`, the result becomes `true`. Compare strictly against `"true"` or `"false"`, or use a parser with an explicit schema.

### 1.2. Distinguishing absent fields, null, and default values

In JSON, the following three cases are not equivalent:

```json
{ }
{ "nickname": null }
{ "nickname": "" }
```

- **Absent**: the client did not send the field. For PATCH, this usually means leaving that field unchanged.
- **null**: the client explicitly sent a null value. The API must specify whether null means clear, leave blank, or is invalid.
- **Empty string**: the client sent a zero-length string; this may differ from null or absent.

Do not automatically replace every invalid or absent value with `false`, `0`, the current date, or a default status. Such fallbacks can alter business logic or introduce unintended authorization behavior. Define required, optional, nullable, and default semantics separately; defaults should be applied by the server according to the contract.

## 2. String: text and character codes

Strings fit free-form text, names, emails, character-based identifiers, slugs, and values where leading zeros or exact representation are part of the meaning. Do not convert an all-digit code into a number if arithmetic is not the purpose of the field.

### 2.1. Defining string constraints

For each string field, specify:

- Minimum and maximum length; clarify whether length is measured in bytes, code points, or grapheme clusters when it matters.
- Whether empty or whitespace-only strings are allowed.
- Whether leading/trailing whitespace is trimmed; if so, apply trimming consistently before checking and storing.
- Allowed character set or grammar; prefer Unicode for natural-language content and a narrow allowlist for technical codes.
- Unicode normalization form, such as NFC when equivalent representations must be compared.
- Whether control characters, newlines, or tabs are allowed; if not, reject them per policy.
- Whether uniqueness, case-insensitivity, or accent-insensitivity is required.

In JavaScript, `string.length` counts UTF-16 code units, not user-perceived characters. An emoji can occupy multiple code units; an accented character can be formed from a single code point or a sequence of combining code points. If a limit protects storage capacity, a UTF-8 byte limit may be appropriate; if a limit governs user experience, choose a code-point or grapheme-cluster measurement and state it clearly.

Do not apply a single ASCII allowlist to every string. Personal names and multilingual content require Unicode; slugs or transaction codes may allow only lowercase ASCII letters, digits, and specific separators. Rules must derive from the purpose of the field.

### 2.2. Strings remain untrusted data

A validated string can still contain quotes, angle brackets, or characters that carry special meaning in HTML, JavaScript, URLs, SQL, or shells. String validation does not replace output encoding and safe APIs:

- When rendering HTML, use auto-escaping templates or DOM APIs such as `textContent`; avoid passing strings into `innerHTML`.
- When building URLs, parse the URL and encode each path/query component; allowlist schemes and hosts when redirecting.
- When querying SQL, use prepared statements / parameterized queries.
- When running processes, avoid shells; use APIs that pass arguments separately.
- When logging, use a structured logger, escape control characters, and mask sensitive data.

Do not store an HTML-escaped string as if it were safe everywhere. The same data may be output to HTML, JSON, email, URLs, or logs; encoding must be chosen at the sink according to the target context.

## 3. Number: integers, decimals, and precision

Numbers are used for quantities with arithmetic meaning. Before choosing a type, define the unit, range, precision, and required operations. Not every string of digits is a number: account numbers, postal codes, phone numbers, and product codes usually belong in strings.

### 3.1. Integer and decimal

**Integers** fit counts, retry counts, or item quantities. Verify that the value is actually an integer and falls within the business domain. **Decimals** fit rates, weights, or monetary amounts requiring fractional digits; the number of decimal places and rounding rules must be specified.

JavaScript uses IEEE 754 double-precision `number`. Integers are represented exactly only within the safe range from `-(2^53 - 1)` to `2^53 - 1`. Larger values can be rounded during JSON parsing. For large numeric IDs or large counters, consider transmitting them as strings with an explicit grammar or using large-integer types in the application and database layers.

For money, avoid binary floating-point in accounting calculations. You can store the smallest currency unit as an integer (for example, cents) if currency rules fit, or use a fixed-precision decimal type. Currency and scale must be defined; `100` is incomplete without knowing whether it means 100 VND, 100 cents, or 100 units of another currency.

### 3.2. Strict number parsing and validation

Do not simply call `Number()` or `parseInt()` and trust the result. `parseInt("12abc", 10)` can return `12`, even though the full input is not a valid integer format. Validate in order:

1. Confirm the allowed wire format type: JSON number or numeric string matching the query/form grammar.
2. Parse the entire value using a strict parser; reject trailing characters, unsupported locale separators, and non-finite values.
3. Check integer/decimal constraints, min/max bounds, and precision.
4. Check business relationships, units, and authorization to use the value.

JavaScript example:

```ts
function requireSafeQuantity(value: unknown): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value)) {
    throw validationError("quantity_must_be_safe_integer");
  }
  if (value < 1 || value > 1000) {
    throw validationError("quantity_out_of_range");
  }
  return value;
}

function parseQueryInteger(raw: string): number {
  // Query contract: ASCII digits only, no sign, no whitespace.
  if (!/^[0-9]+$/.test(raw)) {
    throw validationError("invalid_integer_format");
  }
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value > 1000) {
    throw validationError("integer_out_of_range");
  }
  return value;
}
```

The query helper accepts only ASCII digits, parses into a number, and then checks safe integer status and bounds. Crucially, trailing characters or out-of-contract formats must never be accepted. For decimals, use an appropriate parser/decimal library instead of arbitrarily replacing commas with dots.

### 3.3. Numeric limits and preventing resource exhaustion

Numeric limits are not merely business rules. Excessively large page sizes, loop counts, recursion depths, or timeouts can exhaust CPU or memory. Multiplications, additions, or unit conversions can also overflow bounded numeric types.

Set min/max bounds for page numbers, element counts, timeouts, retry counts, and upload sizes; check for overflow before sensitive arithmetic. Never let negative values be cast to unsigned types or wrap modulo the type width in runtime/database conversions. Use database constraints to protect critical invariants when multiple write paths exist.

## 4. Boolean: strictly two logical values

Booleans represent a two-state decision. In JSON, a boolean must be the literal `true` or `false`, not the string `"true"` or the numbers `1` or `0`, unless a legacy protocol explicitly declares such conversion rules.

Query parameters and forms typically arrive as strings. If an endpoint accepts `?enabled=true`, parse strictly the declared representations—for example, only lowercase `true` and `false`. Reject `yes`, `1`, `on`, `TRUE`, or empty strings if the contract does not allow them. Do not invent a different rule on every endpoint.

Example:

```ts
function parseStrictBoolean(raw: unknown): boolean {
  if (raw === true || raw === false) return raw;
  if (raw === "true") return true;
  if (raw === "false") return false;
  throw validationError("invalid_boolean");
}
```

Here, strings are accepted only because this illustrative helper may serve both JSON and query parameters after separating sources. In a pure JSON API, require `typeof value === "boolean"`; in query parsing, accept a string and parse according to its own rule. Do not use a single loose conversion function for all sources.

Be especially careful with absent and null values. If `marketingOptIn` is omitted, the current preference may be preserved; if `false` is sent, that is a request to opt out; if `null` is sent, accept it only when the API defines a specific meaning. A mistyped boolean must never silently become `false`, especially for security flags, privacy flags, or activation states.

Booleans also do not replace authorization. A client-sent `isAdmin: true` field does not grant administrative privileges; permissions must be determined from the server-side principal and policy.

## 5. Date and time: distinguishing calendar dates, instants, and durations

Date/time values are frequently mishandled because they share string representations. First determine whether the application needs to store a **calendar date**, a **global instant**, a **local wall-clock time**, or a **duration**.

| Concept | Example | Meaning and representation |
| --- | --- | --- |
| Calendar date (date-only) | `2026-12-12` | A date on the calendar without time or time zone; suitable for birth dates or effective dates. |
| Instant | `2026-12-12T02:30:00Z` | A unique point on the timeline; requires an offset or `Z`, usually stored in UTC. |
| Local time with time zone | `2026-12-12 09:30`, `Asia/Ho_Chi_Minh` | Local calendar wall-clock time; requires date, time, and time zone to resolve an instant. |
| Duration | `PT90M` or `5400` seconds per contract | An elapsed span of time; neither a date nor an instant. |

### 5.1. Date-only is not a timestamp

A birth date `2000-05-10` is not midnight UTC. If converted into a timestamp and displayed in another time zone, the date can shift backward or forward by a day. Store a date-only type in the database if the DBMS supports it, or keep a canonical `YYYY-MM-DD` string validated by a calendar library.

A regex can check the `YYYY-MM-DD` shape, but it cannot verify that the date exists. `2026-02-31` matches the character pattern yet is invalid on the calendar. Use a strict parser and calendar checks covering leap years, days per month, and the supported year range.

### 5.2. Timestamps and offsets

For events such as payment time, login time, or record creation, an unambiguous instant is needed. Require ISO 8601/RFC 3339 with `Z` or an offset, such as `2026-12-12T09:30:00+07:00`. Parse into an instant and store using a UTC convention. Without an offset, a local time string is ambiguous; do not implicitly assign the server's local time zone.

Specify the required precision (seconds, milliseconds, microseconds), valid time range, and leap-second handling if relevant to the domain. Avoid comparing timestamps as strings unless format and offset are canonicalized; compare parsed instants.

### 5.3. Appointments and local time

An appointment at 09:00 in a city is local calendar wall-clock time. Store both the local date-time and the IANA time zone ID if you need to preserve the meaning “09:00 local time” when time zone rules change. Converting to an instant must handle nonexistent or ambiguous times during Daylight Saving Time (DST) transitions in regions with DST.

Do not use a fixed offset in place of a geographic time zone when future events must follow local time. An offset `+07:00` describes an offset at a specific moment; `Asia/Ho_Chi_Minh` describes the location's time zone rules.

### 5.4. Safe date/time parsing

- Accept a single explicit wire format; do not parse according to the user machine's locale.
- Use a date/time library that validates calendar dates and time zones; avoid relying on string forms that `Date.parse` may interpret inconsistently across environments.
- Reject nonexistent dates, invalid offsets, unknown time zones, and out-of-domain values.
- Define clear rules for past/future dates, cutoff times, deadlines, and negative intervals.
- When returning API responses, serialize in a consistent format; do not mix local time and UTC without making it explicit.

## 6. Enum: finite value sets and business states

An enum represents a choice from a system-defined set of codes, such as `pending`, `approved`, `rejected`. Enums are typically transmitted over JSON as strings, but they must be checked against the server-defined value set. Do not accept an arbitrary string merely because its type is string.

### 6.1. Exact enum validation

Define enums centrally in code or shared schemas. Compare strictly according to the published case-sensitivity rule. Never coerce `"Approved"`, `"approve"`, or `"approved-extra"` into an approximate match. If an API allows case-insensitive input, canonicalize explicitly before checking and apply the same rule across all services.

Example:

```ts
const orderStatuses = ["pending", "approved", "rejected"] as const;
type OrderStatus = (typeof orderStatuses)[number];

function parseOrderStatus(value: unknown): OrderStatus {
  if (typeof value !== "string") {
    throw validationError("status_must_be_string");
  }
  if (!(orderStatuses as readonly string[]).includes(value)) {
    throw validationError("unsupported_status");
  }
  return value as OrderStatus;
}
```

Do not use a client-supplied enum value to authorize an action. A user can submit `approved` even though it is in the enum; the server must still verify whether the actor is permitted to approve and whether the order's current state allows that transition.

### 6.2. Enums and state machines

An enum only describes the states that can exist. A state machine describes which transitions are valid. For instance, an order may have `pending`, `approved`, and `rejected`, yet transitioning from `rejected` back to `approved` is disallowed if business rules forbid it. The server must check all of the following:

1. The new value belongs to the current enum.
2. The resource's current state permits transitioning to the new value.
3. The authenticated actor has permission to perform that transition.
4. Related business preconditions are satisfied, such as payment or dual approval.

Do not let clients update the status field directly via mass assignment. Use dedicated business commands/endpoints such as `approveOrder` that enforce policy before writing the state.

### 6.3. API versioning and extensible enums

Enums can evolve as a product adds states. If the server begins returning a new value that older clients do not understand, clients may crash or misbehave. Contract design should specify:

- Which enums are closed sets where clients must reject unknown values.
- Which enums are extensible, requiring clients to have a safe fallback branch for unknown values.
- How new values are rolled out via API versioning or feature flags.
- Never reusing an old code for a new meaning, as logs, reports, and historical data would be misinterpreted.

For security decisions or workflows, unknown enum values usually must be rejected and logged; for extensible display fields, clients may render a generic label without taking action. Fallback behavior must come from the contract, not guesswork.

## 7. Combining types and constraints in a schema

Input schemas should declare types, required/optional status, nullability, min/max, length, pattern, enum, and cross-field constraints. Use a maintained schema-validation library so each endpoint does not invent its own parsing logic.

Example campaign creation contract:

```json
{
  "name": "Khuyến mãi cuối năm",
  "budgetMinor": 2500000,
  "enabled": true,
  "startDate": "2026-12-15",
  "status": "draft"
}
```

| Field | Business type | Illustrative rule |
| --- | --- | --- |
| `name` | string | Unicode, 1–120 characters after trimming; reject control characters. |
| `budgetMinor` | integer | Specified smallest currency unit; safe integer, non-negative, within cap. |
| `enabled` | boolean | Real JSON boolean; do not accept `"true"` or `1`. |
| `startDate` | date-only | Calendar-valid `YYYY-MM-DD` within the allowed window. |
| `status` | enum | Only accepts `draft`; published state is controlled by server workflow. |

The schema is the structural and value-level check layer. After schema validation, the server must still check cross-field rules: whether the start date fits the campaign window, whether the budget is within the tenant quota, and whether the actor is authorized to create campaigns. A schema-valid request does not by itself prove the request is business-valid.

### 7.1. Explicit parsing example

The TypeScript snippet below illustrates keeping type, range, and enum checks separate. `parseDateOnly` represents an adapter to a date-only library that performs calendar validation; do not replace it with a bare regex.

```ts
type CampaignStatus = "draft" | "scheduled";

function parseCampaign(input: unknown) {
  if (input === null || typeof input !== "object" || Array.isArray(input)) {
    throw validationError("body_must_be_object");
  }

  const value = input as Record<string, unknown>;
  const allowed = new Set(["name", "budgetMinor", "enabled", "startDate", "status"]);
  for (const key of Object.keys(value)) {
    if (!allowed.has(key)) throw validationError("unknown_field");
  }

  if (typeof value.name !== "string") throw validationError("name_must_be_string");
  const name = value.name.trim();
  if (name.length < 1 || name.length > 120) throw validationError("invalid_name_length");

  if (typeof value.budgetMinor !== "number" || !Number.isSafeInteger(value.budgetMinor)) {
    throw validationError("budget_must_be_safe_integer");
  }
  if (value.budgetMinor < 0 || value.budgetMinor > 500000000) {
    throw validationError("budget_out_of_range");
  }

  if (typeof value.enabled !== "boolean") throw validationError("enabled_must_be_boolean");

  if (typeof value.startDate !== "string") throw validationError("start_date_must_be_string");
  const startDate = parseDateOnly(value.startDate); // Library verifying an actual calendar date.

  const statuses = ["draft", "scheduled"] as const;
  if (typeof value.status !== "string" || !(statuses as readonly string[]).includes(value.status)) {
    throw validationError("unsupported_status");
  }
  const status = value.status as CampaignStatus;

  return { name, budgetMinor: value.budgetMinor, enabled: value.enabled, startDate, status };
}
```

The example omits some details such as nested schemas, grapheme-based length, and control-character checks in order to focus on types. Production code must enforce HTTP body size limits before JSON parsing, use a unified validator, and verify authorization and cross-field rules before persisting data.

## 8. Storing consistent data types in the database

Types across the API, application language, and database must be compatible. Choose storage types based on semantics rather than only on wire representation:

| Data | Typically suitable storage type | Notes |
| --- | --- | --- |
| Text | `VARCHAR`, `TEXT`, or equivalent Unicode type | Choose explicit collation, length, and comparison policy. |
| Quantity | Integer with appropriate range | Add `CHECK` for min/max if it is an invariant. |
| Money / rate | `DECIMAL/NUMERIC` or minor-unit integer | Define currency, scale, and rounding rules. |
| Boolean | Database boolean type | Do not store `"true"`/`"false"` strings when a native boolean type exists. |
| Calendar date | `DATE` | Do not implicitly convert into a UTC timestamp. |
| Instant | Timestamp type with clear time zone semantics | Standardize on UTC or database semantics; preserve offset/time zone when business rules require it. |
| Enum | Database enum or constrained string/code | Consider lifecycle changes, legacy data, and extensibility. |

Add database constraints for critical invariants such as `quantity > 0`, unique keys, or referential integrity. Application validation improves error messages and user experience; database constraints protect data when multiple services, batch jobs, or write paths coexist. Never use constraints as a substitute for authorization.

Do not store everything as text and rely on application conventions to interpret it. If the database stores `"false"` in a text column, a comparison query may behave differently from a boolean query. If a calendar date is stored in a timestamp, time zones can shift the date when read elsewhere.

## 9. Common mistakes and security impact

| Mistake | Impact | Appropriate control |
| --- | --- | --- |
| Using `Boolean("false")` | False flag is treated as true, potentially enabling features or bypassing checks. | Parse booleans explicitly per source and contract. |
| Using `parseInt("12abc")` | Accepts a partially invalid string. | Parse the entire string; validate type and range. |
| Using floating point for money | Rounding errors affect balances or limits. | Decimal or minor-unit integer; specify scale/currency. |
| Using number for codes with leading zeros | Loss of identifier information, causing collisions. | Store codes as strings and validate grammar. |
| Parsing dates using server locale or time zone | Same payload yields different dates/times across environments. | Fixed wire format, strict date/time parser, explicit time zone. |
| Regex-only date validation | Nonexistent dates can still slip through. | Strict calendar parser and semantic checks. |
| Trusting client-sent enum | Client can set privileged states directly. | Enum allowlist, state machine, and server-side authorization. |
| Coercing null or absent to default | Can accidentally flip flags or overwrite data. | Define required, optional, nullable, and default explicitly. |
| Directly serializing entities | Can expose internal fields or allow mass assignment. | DTO/schema allowlist and explicit field mapping. |
| Assuming correctly typed data is safe to output | Strings or enums can still cause XSS/injection at sinks. | Context-aware output encoding, parameterized SQL, and safe process APIs. |

## 10. Testing data types and constraints

Testing must cover valid data, invalid data, boundary values, and how parsers react to ambiguous inputs. A test suite for each field should consider:

- **String**: empty, whitespace-only, length bounds, Unicode NFC/NFD, emoji, control characters, newlines, quotes, and multilingual text.
- **Number**: min/max, out-of-bounds, negative numbers, decimals where integer is required, `NaN`/Infinity in code layers, integers beyond safe range, exponent notation, and strings with trailing characters.
- **Boolean**: literals true/false, strings `"true"`/`"false"`, `1`, `0`, `yes`, empty string, null, and absent field.
- **Date/time**: leap dates, nonexistent dates, swapped month/day, timestamps missing offset, invalid offsets, unknown time zones, nonexistent/ambiguous DST hours, and out-of-range instants.
- **Enum**: all permitted values, near-matches, case mismatches, deprecated legacy values, and new values unknown to older clients.
- **Schema**: missing required fields, extra fields, nested type mismatches, null, oversized arrays, deeply nested objects, and oversized payloads.
- **Business logic and authorization**: valid numbers exceeding quotas, valid dates outside allowed windows, valid enums when the actor lacks transition permission.

Test the same contract across different sources: JSON body, query, form, headers, and message queues. The same logical value may have different wire representations; parsers must be explicit at each boundary and must never inadvertently reuse unsuitable type coercion.

## 11. Review checklist

- [ ] Every field has a clear business type; identifiers are not confused with numeric quantities.
- [ ] The wire-format contract explicitly specifies JSON types, string formats, units, and charsets.
- [ ] The server parses strictly without relying on implicit coercion or partial-string parsers.
- [ ] Strings have appropriate length limits, Unicode/whitespace policies, and control-character rules.
- [ ] Numbers have bounds, precision, units, and overflow/safe-integer checks.
- [ ] Booleans accept only published representations; truthiness is never used for parsing.
- [ ] Date-only, instant, local date-time, and duration are distinguished; time zones and offsets are handled explicitly.
- [ ] Enums are checked against a server-defined value set; state transitions and permissions are verified separately.
- [ ] Absent, null, empty string, and default meanings are defined.
- [ ] Schemas prevent mass assignment; DTOs contain only fields the client is allowed to send.
- [ ] The database uses appropriate types and constraints to protect critical invariants.
- [ ] Validated data is still context-encoded or passed to safe APIs at sinks.
- [ ] Tests cover boundary values, mistyped inputs, Unicode, time zones, unknown enums, authorization, and resource limits.

## Conclusion

Strings, numbers, booleans, dates, and enums carry distinct semantics, even when several of them are represented as strings in JSON or HTTP. Define the business type first, publish the wire format and constraints, parse explicitly on the server, and then validate value ranges, business rules, and access control. Distinguishing calendar dates from instants, integers from decimals, booleans from truthy strings, and enums from permitted state transitions prevents misinterpretation bugs. Even properly typed data still requires protection at the point of use through output encoding or safe APIs.
