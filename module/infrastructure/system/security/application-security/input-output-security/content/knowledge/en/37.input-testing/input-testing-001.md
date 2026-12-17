# Testing allowlists and boundary values

Input validation is a critical control layer when data enters an application. A good validator must determine exactly which values are accepted, which values are rejected, and how to handle cases near limits. Two foundational techniques are allowlist testing and boundary value analysis: allowlisting checks the allowed set of values or structures; boundary testing focuses on points right at, just below, and just above the limits.

Testing should not only verify a few valid inputs and a few forbidden strings. Many security bugs appear in boundary-adjacent cases: numbers exceeding representation ranges, strings one byte longer than the limit, arrays with one extra element, timestamps shifted by timezone, Unicode with multiple representations, or data decoded at a downstream layer. A systematic test suite helps detect validation bugs, bypasses caused by inconsistent canonicalization, and discrepancies between processing layers.

This lesson falls within the scope of input testing in designing untrusted data controls. The focus is on building clear allowlists, partitioning equivalence classes, determining boundaries accurately according to the contract, testing both canonicalized data and post-parser data, and ensuring rejected input produces no side effects.

## Target outcomes

After this lesson, developers can:

- Design allowlists for types, formats, enums, and data structures.
- Distinguish allowlists from denylists and understand the limitations of each approach.
- Partition input domains into equivalence classes to select tests systematically.
- Apply boundary value analysis for min/max, length, count, and size.
- Verify byte length, Unicode code points, and grapheme clusters according to requirements.
- Test numeric overflow, precision, timestamps, and special values.
- Define a consistent order of decoding, canonicalization, and validation.
- Test nested objects, collections, file uploads, and URL/path inputs.
- Combine unit tests, integration tests, property-based tests, and fuzzing.
- Verify that invalid input is rejected safely without causing side effects or information leakage.

## 1. What is an allowlist?

An allowlist describes the set of values, structures, or behaviors that an application actively accepts. Everything outside the defined set is rejected or handled according to an explicit policy.

For example, an API receiving order status:

~~~ts
const allowedStatuses = new Set([
  "pending",
  "paid",
  "cancelled"
]);

function parseStatus(value: unknown): "pending" | "paid" | "cancelled" {
  if (
    typeof value !== "string" ||
    !allowedStatuses.has(value)
  ) {
    throw new ValidationError("Invalid status");
  }

  return value as "pending" | "paid" | "cancelled";
}
~~~

The validator accepts only the three published values. Any other string, different type, or mismatched case is rejected.

### 1.1 Allowlists by data type

Allowlists can be applied to:

- Enums and business states.
- Allowed field names in an API.
- Sort keys and filter operators.
- Supported MIME types.
- File extensions after verifying content.
- Allowed URL schemes and hosts.
- Path segments in a logical path.
- Accepted HTTP methods and headers.
- Characters or formats of an identifier.
- Nested object structures and element counts.

The allowlist must derive from the business contract and threat model. Do not choose the value set simply because a regex is easy to write.

### 1.2 Allowlisting does not mean accepting only ASCII

Some fields such as technical usernames, currency codes, or internal identifiers may use ASCII per contract. However, personal names, addresses, descriptions, and much international data require Unicode.

Do not apply a single generic ASCII regex to every field. Clearly determine which fields are machine identifiers and which are user text, then build an appropriate policy.

### 1.3 Structural allowlists are better than character filtering

For JSON objects, accept only defined keys and their corresponding data types. For example, a profile update API may allow `displayName` and `avatarId`, but must not allow clients to send `role`, `tenantId`, or `isAdmin`.

~~~ts
type ProfileUpdate = {
  displayName?: string;
  avatarId?: string | null;
};

function parseProfileUpdate(input: unknown): ProfileUpdate {
  if (
    input === null ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new ValidationError("Expected an object");
  }

  const record = input as Record<string, unknown>;
  const allowedKeys = new Set(["displayName", "avatarId"]);

  for (const key of Object.keys(record)) {
    if (!allowedKeys.has(key)) {
      throw new ValidationError("Unknown field");
    }
  }

  const result: ProfileUpdate = {};

  if ("displayName" in record) {
    if (typeof record.displayName !== "string") {
      throw new ValidationError("Invalid displayName");
    }
    result.displayName = record.displayName;
  }

  if ("avatarId" in record) {
    if (
      record.avatarId !== null &&
      typeof record.avatarId !== "string"
    ) {
      throw new ValidationError("Invalid avatarId");
    }
    result.avatarId = record.avatarId;
  }

  return result;
}
~~~

This example illustrates a strict allowlist for a DTO. In production, a maintained schema validation library can reduce manual code, but unknown fields, coercion, nullability, and nested validation must be configured explicitly.

## 2. Allowlists and denylists

A denylist defines values or patterns that are forbidden. For example, blocking certain characters, keywords, or extensions. Denylists are useful for supplementary rules, but they often struggle to cover all syntaxes and representations.

| Approach | Question | Strengths | Limitations |
|---|---|---|---|
| Allowlist | What is allowed? | Clear contract, easy to review | Requires fully defining valid use cases |
| Denylist | What is forbidden? | Can block known dangerous patterns | Easy to miss variants, encodings, or new syntax |
| Combined | Does the value match the contract and not violate supplementary policies? | Supports defense-in-depth controls | Must avoid conflicting rules |

Do not rely on a denylist as the sole control to prevent SQL injection, XSS, or path traversal. Use parameterized queries, context-aware output encoding, sanitizers, path containment, and the corresponding safe APIs.

### 2.1 Allowlist tests must test outside the set

For a three-value enum, do not test only the three valid values. Also check:

- Empty string.
- Strings with leading/trailing whitespace.
- Different letter casing.
- Similar but invalid values.
- Number, boolean, null, or array types.
- Object instead of string.
- Unusually long strings.
- Unicode lookalikes if the field allows only ASCII tokens.
- Unknown keys in objects.

Do not automatically trim or lowercase if the contract does not allow it. Normalization can turn two distinct values into the same token; this must be decided explicitly.

## 3. Equivalence partitioning

Equivalence partitioning divides the input domain into classes that the validator is expected to process in the same way. Instead of trying every value, pick one or more representatives from each class.

For example, a `quantity` field accepting an integer from 1 to 100:

| Class | Examples | Expected result |
|---|---:|---|
| Below min | 0, -1 | Reject |
| Valid | 1, 25, 100 | Accept |
| Above max | 101, 1000 | Reject |
| Wrong type | "10", 10.5, true | Reject if the contract requires a JSON integer |
| Special values | null, NaN, Infinity | Reject |
| Unusual representations | very large numbers, exponent | Per contract and parser limits |

If the API allows numeric strings and coercion, the wrong-type class must be redefined: `"10"` may be accepted after strict parsing, while `"10abc"`, empty strings, and ambiguous representations must be rejected.

### 3.1 Choosing representatives for each class

A good test case should represent a specific behavior. If the invalid class includes wrong type, wrong format, and out-of-range values, separate them because they may follow different code paths.

There is no need to test hundreds of random values before the classes are defined. Start from the contract, then supplement tests based on historical bugs and fuzzing.

### 3.2 Partitioning by context

The same string can be valid in one field but invalid in another.

- A slash is valid in a URL path but invalid in a single file name.
- Unicode is valid in `displayName` but invalid in an enum token.
- A percent sign is valid in text content but must be parsed properly in a URL.
- Quotes are valid in a JSON string but must not be concatenated directly into SQL.
- A syntactically valid HTTPS URL may still not belong to the host allowlist.

Therefore, tests must be tied to the actual schema and sink rather than using one generic validation function for every string.

## 4. Boundary value analysis

Boundary value analysis focuses on values at and around limits. Bugs often appear in `<` vs `<=` comparisons, unit mismatches, overflows, or string truncation.

For a closed domain from `min` to `max`, the basic values are:

- `min - 1`: just below the lower limit.
- `min`: exact lower limit.
- `min + 1`: just above the lower limit.
- A valid value in the middle.
- `max - 1`: just below the upper limit.
- `max`: exact upper limit.
- `max + 1`: just above the upper limit.

For example, `quantity` from 1 to 100:

| Value | Expected |
|---:|---|
| 0 | Reject |
| 1 | Accept |
| 2 | Accept |
| 50 | Accept |
| 99 | Accept |
| 100 | Accept |
| 101 | Reject |

This is the minimum test set for inclusive bounds. If `min`/`max` are exclusive, the result right at the boundary must change according to the contract.

### 4.1 Determining inclusive vs. exclusive

Do not infer from the names `min`/`max`. The contract must specify explicitly:

- `minLength = 1` means at least one unit.
- `maxLength = 80` usually includes 80.
- `greaterThan = 0` excludes 0.
- `greaterThanOrEqual = 0` includes 0.
- A time range may be `[start, end)` to avoid overlap between two intervals.
- A rate limit may allow exactly N requests in a window, rejecting request N+1.

Testing right at the boundary helps uncover discrepancies between the specification, code, and database constraints.

### 4.2 Testing both sides of each boundary

If the limit is 80 characters, test 79, 80, and 81. If the limit is 10 MB, test the exact allowed byte count and one byte more.

Do not test only `min-1` and `max+1`. Values right on the boundary are often where off-by-one errors surface.

## 5. Length: bytes, code points, and graphemes

The concept of "string length" is not unique. A runtime may count UTF-16 code units, Unicode code points, grapheme clusters, or encoded bytes.

For example, an emoji can consist of multiple code points; an accented character can be represented by one precomposed code point or a base character combined with a diacritic.

Before setting limits, specify the unit:

- UTF-8 bytes: usually suited for database, transport, or storage limits.
- Unicode code points: suited for limits on code point count.
- Grapheme clusters: close to the number of characters the user visually perceives.
- UTF-16 code units: the unit some APIs/runtimes use when computing length.

### 5.1 Testing the right unit

Suppose a database column has a 255-byte UTF-8 limit. A 255-character ASCII string occupies only 255 bytes, whereas 255 Vietnamese characters or emojis can exceed the byte limit.

Tests should include:

- 254, 255, and 256 ASCII bytes.
- Unicode strings with byte length close to the limit.
- Strings with combining marks.
- Non-BMP emojis.
- Mixed ASCII and Unicode strings.
- Post-normalization strings.
- Strings that exceed the limit before canonicalization but fit after canonicalization, if policy permits.

Do not check `String.length` and assume it equals byte length. Use the actual encoder, such as `Buffer.byteLength(value, "utf8")` in Node.js, if the contract specifies bytes.

### 5.2 Do not truncate strings mid-character

If an application must truncate, it must slice according to the appropriate unit and ensure the result remains valid. Arbitrary byte slicing can corrupt UTF-8. Slicing UTF-16 in the middle of a surrogate pair can produce an invalid string. For user-facing content, slicing by grapheme cluster can yield a better experience.

However, a security validator should usually reject data exceeding the limit rather than silently truncating it, unless the product contract explicitly specifies truncation.

## 6. Boundaries for numbers and data types

Numeric input has more boundaries than business min/max limits:

- Database integer ranges.
- Exact representation range of the runtime.
- Overflow during type conversion.
- Decimal scale and rounding.
- Negative signs and zero.
- Scientific notation.
- `NaN` and `Infinity`.
- Empty strings or whitespace.
- Locale-specific thousands separators.

Example of strict integer parsing:

~~~ts
function parsePageSize(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > 100
  ) {
    throw new ValidationError("Invalid page size");
  }

  return value;
}
~~~

If an API accepts numbers from a query string, parse the string per contract and verify the entire string was consumed. Do not use `parseInt("12abc")` and accept `12` when the contract requires a valid integer string.

### 6.1 Testing numeric boundaries

For `pageSize` from 1 to 100:

- -1, 0, 1, 2.
- 99, 100, 101.
- 1.5.
- Strings `"1"`, `"01"`, `"+1"`, `"1e2"` per policy.
- Empty strings, whitespace, locale separators.
- Very large integer values.
- `NaN`, `Infinity` when input may originate from internal code.
- Values exceeding `Number.MAX_SAFE_INTEGER` when using JavaScript `Number`.

### 6.2 Decimals and currency

For monetary amounts, test both range and scale:

- Negative numbers if disallowed.
- 0 and the smallest valid value.
- Maximum value.
- One smallest unit above max.
- Decimal digits matching exact scale.
- One more decimal digit than allowed scale.
- Rounding (half-up/half-even) per policy.
- Scientific notation if disallowed by the API.
- Currency codes outside the allowlist.

Do not use floating-point numbers to compare currency when decimal precision is required. Test the final representation sent to the database and events.

## 7. Boundaries for dates and times

Date/time validation must specify format, timezone, and business range.

Cases to test:

- Earliest and latest allowed dates.
- One day before/after the boundary.
- Months with 28, 29, 30, and 31 days.
- Leap days and leap years.
- Timestamps with UTC and non-UTC offsets.
- Timestamps without a timezone.
- DST transition instants if the system uses a DST-observing timezone.
- Timestamps with fractional seconds.
- Negative or overly large epochs.
- Equal or inverted `start`/`end` time ranges.

If the contract requires ISO 8601 with a timezone, reject strings missing a timezone rather than falling back to the server's default timezone. Do not let locale or machine configuration dictate how parsing behaves.

### 7.1 Half-open time ranges

Some systems use `[start, end)` intervals, inclusive of `start` and exclusive of `end`. This prevents consecutive intervals from overlapping.

For example:

~~~text
Interval A: [09:00, 10:00)
Interval B: [10:00, 11:00)
~~~

Tests must verify that 10:00 does not belong to interval A but belongs to interval B. Document this rule explicitly in the API contract.

## 8. Boundaries for arrays, objects, and pagination

Collection inputs need checks for item count, depth, and total size.

For an API allowing at most 100 items:

- Empty array if allowed.
- 1 item.
- 99 items.
- 100 items.
- 101 items.
- Null or wrongly typed elements.
- An element containing a deeply nested object.
- Duplicate IDs.
- Unknown keys in nested objects.
- Arrays with mixed types.
- Total payload exceeding the limit even when item count is within bounds.

Pagination must test min/max page size, negative page numbers, large offsets, malformed cursors, and expired cursors. Do not validate only query parameters; database queries must also enforce limits to prevent overly large offsets or result sets.

### 8.1 Duplicate keys and parser behavior

Different formats or parsers may handle duplicate object keys differently. If the gateway, validator, and application parser choose first vs. last values differently, a parser differential can occur.

For JSON input, consider rejecting duplicate keys if the stack supports it and fields affect permissions or sensitive business logic. Test the same payload through both the gateway and application parser to ensure consistent interpretation.

## 9. Canonicalization before validation

A single value can have multiple representations. URL percent-encoding, Unicode normalization, case folding, separator conversion, and whitespace trimming can alter meaning.

The pipeline should be defined clearly:

1. Receive bytes according to the protocol.
2. Decode exactly once at the designated boundary.
3. Reject malformed or ambiguous encodings.
4. Canonicalize according to the field's policy.
5. Validate the canonical form against the allowlist and boundaries.
6. Use that exact validated value.
7. Do not re-decode or re-normalize in downstream layers using different rules.

Do not validate one representation and then use a different representation.

### 9.1 Testing before and after canonicalization

For URLs or paths, test:

- Percent-encoded characters.
- Encoded separators.
- Double-encoded sequences.
- Dot segments.
- Unicode NFC/NFD.
- Case variations.
- Leading/trailing whitespace.
- Control characters.
- Invalid encodings.

The goal is for every layer to share the same interpretation. If the API contract requires rejecting encoded slashes, reject them at the appropriate boundary; do not let a reverse proxy decode them after the validator has run.

### 9.2 Do not over-normalize

Normalization can alter valid data or introduce collisions. For example, NFKC can transform compatibility characters into different forms. Do not apply a single normalization form globally across all fields.

- Technical identifiers: policy may require ASCII or NFC and case normalization.
- Display names: usually preserve Unicode per language policy.
- Passwords: do not auto-trim or normalize unless the authentication contract explicitly defines it.
- URLs/paths: parse and canonicalize according to the corresponding standard.
- Tokens: preserve exact representation; do not auto-lowercase or trim.

Tests must reflect the semantics of each field.

## 10. Boundaries for URLs, hostnames, and identifiers

A syntactically valid URL is not necessarily permitted. Allowlists must evaluate scheme, host, port, and sometimes path.

Test:

- Allowed and disallowed schemes.
- HTTP vs. HTTPS.
- Exact hosts, lookalike hosts, and spoofed suffixes.
- Default ports and non-default ports.
- Userinfo in URLs.
- Fragments/queries.
- IDN/punycode.
- Trailing dots in hostnames.
- IPv4/IPv6 literals if unsupported.
- Overly long URLs.
- Redirects to other origins.
- Encoded hosts or separators.

For identifiers, test min/max length, leading/trailing characters, case, Unicode, separators, and reserved words. Do not use loose regexes instead of a URL parser or hostname library.

## 11. Boundaries for file uploads

File uploads have multiple layers of limits:

- Request body size.
- File size.
- File count.
- File name.
- File name byte length.
- MIME type and extension.
- Magic bytes and format structure.
- Pixel count or image dimensions.
- Archive entry count and uncompressed size.
- Compression ratio.
- Archive or nested document depth.

For example, a 10 MiB file limit:

- 10 MiB - 1 byte.
- Exactly 10 MiB.
- 10 MiB + 1 byte.
- Requests whose multipart overhead exceeds the limit even with a small file.
- Multiple files whose combined size exceeds max.
- Files declaring a valid MIME type but containing different content.
- Empty files if disallowed.
- Long Unicode file names.
- Archives whose decompressed size exceeds the limit.

Enforce limits across the reverse proxy, web server, application, and storage. If each layer uses different units or thresholds, test to uncover discrepancies.

## 12. Boundaries for headers and message fields

Data can flow into HTTP headers, log fields, or message metadata. Check:

- CR/LF and control characters.
- Empty values.
- Maximum length.
- Repeated headers.
- Case-insensitive header names.
- Whitespace around values.
- Disallowed Unicode in the field.
- Duplicate message metadata keys.
- Separator and delimiter characters.
- Unsupported enum values.

Do not allow arbitrary input to become a header name or metadata key. Use a header/field name allowlist, value bounds, and standard builder APIs. Test both response headers and gateway request parsing.

## 13. Designing a test suite from the contract

A test suite should start with a specification table:

| Attribute | Example | Rule |
|---|---|---|
| Type | integer | No coercion from string |
| Range | 1 to 100 | Inclusive |
| Length | 1 to 80 | Unicode code points |
| Format | enum | One of fixed values |
| Nullability | optional, nullable | Missing differs from null |
| Canonicalization | NFC | Before allowlist check |
| Unknown fields | forbidden | Reject |
| Total size | max 8 KiB | UTF-8 bytes |

From this table, create:

- Positive tests: representatives of valid values.
- Negative tests: each invalid class.
- Boundary tests: `min-1`, `min`, `min+1`, `max-1`, `max`, `max+1`.
- Cross-field tests: two fields valid individually but invalid together.
- State tests: input valid in one state but invalid in another.
- Regression tests: fixed bugs do not reappear.

### 13.1 Cross-field validation

A payload may have individually valid fields yet be invalid as a whole:

- `startDate` after `endDate`.
- `currency` incompatible with the account.
- `quantity` times `unitPrice` exceeding limits.
- `country` not supporting the submitted postal code format.
- File extension mismatching the detected media type.
- Pagination cursor not matching the current filter.

Tests must cover cross-field and stateful rules, not just isolated per-field validation.

## 14. Automated boundary test example

Example validator limiting page size:

~~~ts
function validatePageSize(value: unknown): number {
  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 1 ||
    value > 100
  ) {
    throw new ValidationError("Invalid page size");
  }

  return value;
}

describe("validatePageSize", () => {
  test.each([1, 2, 50, 99, 100])(
    "accepts %s",
    (value) => {
      expect(validatePageSize(value)).toBe(value);
    }
  );

  test.each([0, -1, 101, 1.5, NaN, Infinity])(
    "rejects %s",
    (value) => {
      expect(() => validatePageSize(value)).toThrow();
    }
  );

  test.each(["10", "", null, true, {}, []])(
    "rejects wrong type %s",
    (value) => {
      expect(() => validatePageSize(value)).toThrow();
    }
  );
});
~~~

The suite separates valid, out-of-range, non-integer, and wrong-type groups. If the API accepts query strings, add tests for string parsing and ensure numeric prefixes are not accidentally accepted.

### 14.1 Tests should not only assert exceptions

In integration tests, verify:

- Correct HTTP status and error code.
- No sensitive data in the response.
- No database writes or message publishing.
- No files created or side effects triggered.
- No excessive CPU/memory consumption.
- Request ID can be correlated to internal logs.
- Logs do not contain raw secrets or control characters.

Failed validation must halt before side effects or roll back completely according to transaction design.

## 15. Property-based testing and fuzzing

Manual unit tests cover anticipated cases. Property-based testing generates many values via generators and checks invariants. Fuzzing explores unusual strings, structures, or byte sequences that test authors might overlook.

Useful invariants include:

- Accepted values always satisfy the schema.
- Rejected values produce no side effects.
- Repeated canonicalization does not change the result after the first pass if policy requires idempotence.
- Parser and validator do not interpret the same payload differently.
- Responses contain no fields outside the allowlist.
- Byte length does not exceed limits.
- Serializer output parses back under the same contract.

### 15.1 Generators need a strategy

Create generators for:

- Numbers near min/max and extremely large numbers.
- Unicode strings and control characters.
- Arrays sized near limits.
- Objects with unknown keys, and duplicate keys if the parser supports testing raw bytes.
- URLs with encoding and hostname variants.
- Path segments with separators and dot segments.
- Files whose headers/magic bytes mismatch their extension.
- Deeply nested JSON/XML structures.

Bound fuzz test runtime and input size. Retain seeds or reproducing inputs to turn findings into regression tests.

### 15.2 Fuzzing does not replace boundary tests

Fuzzing does not guarantee every boundary has been exercised. A random generator may never hit exact `maxLength` or `max+1`. Maintain a deterministic boundary test suite alongside fuzzing.

## 16. Testing across multiple layers

Validation can exist at the gateway, controller, service, database, and storage layers. Each layer serves a different purpose.

| Layer | What to verify |
|---|---|
| Reverse proxy/API gateway | Body size, header size, URL parsing, rate limit |
| Framework parser | JSON depth, duplicate keys, content type |
| DTO/schema validator | Types, field allowlist, ranges, nullability |
| Service/domain | Business rules, cross-field rules, authorization |
| Database | Constraints, precision, transactions |
| File/object storage | Size, key, media type, ownership |
| Message publisher | Event schema, payload size, allowed fields |

Do not rely solely on controller unit tests. Integration tests must pass through real parsers and drivers to uncover differences between layers.

### 16.1 Parser differentials

If the gateway, WAF, and application interpret input differently, attackers can exploit the discrepancy. For example, one layer decodes percent-encoding while another does not; one parser picks the first query key while another picks the last.

Test the same corpus across the entire chain and verify:

- Layers agree on path, query, and body structure.
- Duplicate keys are handled consistently.
- `Content-Type` and charset are not interpreted differently.
- Encoded characters do not turn into separators after validation.
- Error handling is consistent.

## 17. Common implementation mistakes

- **Testing only a single valid value:** misses boundaries and invalid classes.
- **Using only a denylist:** misses encoding variants or new syntax.
- **Not specifying inclusive/exclusive bounds:** causes off-by-one bugs.
- **Counting characters with `String.length`:** wrong when the contract limits bytes or graphemes.
- **Overly broad coercion:** empty strings, numeric prefixes, or unexpected types may be accepted.
- **Validating before canonicalization:** downstream layers alter the value and bypass checks.
- **Decoding multiple times:** creates separators or dot segments after validation.
- **Using one regex for every field:** breaks valid data and fails to reflect context.
- **Not testing unknown fields:** mass assignment can slip through.
- **Not testing nested arrays/objects:** deep or large payloads can exhaust resources.
- **Testing only at the unit level:** misses parser, proxy, and database behavior.
- **Replacing boundary tests with fuzzing:** generators may miss exact limit points.
- **Asserting only errors:** fails to catch side effects that occurred before validation.
- **Not keeping a regression corpus:** previously fixed bugs can return.

## 18. Pre-release checklist

- [ ] Every field has a contract for type, format, range, and nullability.
- [ ] Allowlists are used for enums, identifiers, and appropriate object keys.
- [ ] Unknown fields are rejected or handled per an explicit policy.
- [ ] Denylists are not relied upon as the sole control.
- [ ] Equivalence partitions exist for valid, invalid, and special values.
- [ ] Tests exist for `min-1`, `min`, `min+1`, `max-1`, `max`, `max+1`.
- [ ] Inclusive/exclusive boundaries are explicitly documented.
- [ ] Length limits specify bytes, code points, or graphemes.
- [ ] Unicode, normalization, and control characters are tested.
- [ ] Numeric overflow, precision, decimal scale, and special numbers are tested.
- [ ] Dates/times have clear format, timezone, and range rules.
- [ ] Arrays, object depth, collection counts, and total payloads have limits.
- [ ] URL/path/header/file inputs have context-specific policies.
- [ ] Decoding and canonicalization occur in the right order without unintended repetition.
- [ ] Gateway and application interpret input consistently.
- [ ] Cross-field and state-dependent validation tests exist.
- [ ] Invalid input creates no database writes, file writes, or message publishes.
- [ ] Unit and integration tests run through real parsers/drivers.
- [ ] Property-based/fuzz tests exist with resource bounds.
- [ ] Fixed bugs are saved as regression cases.
- [ ] Error responses and logs do not leak raw input or sensitive data.

## Conclusion

Allowlist and boundary value testing starts from a clear input contract: which fields are allowed, what types, what ranges, what length units, and where canonicalization occurs. Partition the domain into equivalence classes to select representative tests, then check `min-1`, `min`, `min+1`, `max-1`, `max`, and `max+1`. Add cases for Unicode, overflow, null, unknown fields, nested collections, URLs/paths, and parser differentials. Combine unit, integration, property-based testing, and fuzzing while verifying rejected input creates no side effects. A reliable validator must be tested on the exact representation and processing path used by the system.
