# Numbers, Dates and Times, Identifiers, and Pattern-Based Strings

When translating business requirements into test cases, testers need to determine which data values are accepted, what syntax represents them, and how the system must respond when data is invalid. A value may look valid yet violate the business domain; conversely, semantically valid data may be rejected due to incorrect formatting or normalization. Without separating these layers, tests easily miss defects at boundaries, type conversions, time zones, identifiers, or Unicode strings.

This lesson focuses on four common data groups: **numbers**, **dates and times**, **identifiers**, and **pattern-based strings**. For each group, it is necessary to understand the value domain, representation syntax, normalization rules, limits, boundary values, and invalid cases. The goal is to build test cases with concrete inputs, unambiguous expected results, and traceability back to source requirements or rules.

## 1. Distinguishing Data Domain, Syntax, and Business Semantics

Three concepts must be evaluated separately:

- **Data domain:** The set of values a field or attribute can take under the contract, e.g., integers from 1 to 99.
- **Syntax:** How a value is represented and passed into the system, e.g., dates in `YYYY-MM-DD` format or an 8-character alphanumeric code.
- **Business semantics:** Conditions under which a value is meaningful and allowed in a specific situation, e.g., the delivery date must be a business day and the customer code must belong to the logged-in organization.

A value must pass the appropriate validation layers before being accepted.

| Input | Syntax / Type | Domain | Business Semantics |
|---|---|---|---|
| 5 | Integer | From 1 to 10 | Can be ordered if stock has at least 5 |
| 5.5 | Decimal | Not in integer domain | Reject if quantity only accepts integers |
| 15 | Integer | Outside domain 1–10 | Reject for exceeding limit |
| 5 | Valid integer | Within domain | Still rejected if stock only has 3 |
| "năm" | String | Wrong input type | Reject per data contract |

Type and domain validation do not replace business rule validation. A quantity of 5 may be valid in type and domain yet invalid against current inventory.

### Identifying the Validation Layer

When designing tests, specify which layer's behavior is under test:

1. Parsing or decoding the input data.
2. Validating type, format, and value domain.
3. Normalizing or converting representations.
4. Checking business rules and relationships with other data.
5. Storing, querying, and returning results.

For example, a malformed date string may be rejected during parsing. A properly formatted date in the past may be rejected at the business layer. A valid date outside the facility's operating calendar may be rejected by calendar rules. Test cases should pinpoint the expected reason.

## 2. Designing Tests for Numeric Data

Numeric data appears in quantities, prices, rates, scores, dimensions, durations, limits, and measurements. Not all numeric fields should be treated as the same kind of data. Specify the numeric type, precision, unit, sign, value domain, and rounding rules.

### 2.1. Distinguishing Integers, Decimals, and Monetary Amounts

| Kind | Characteristics | Usage Examples |
|---|---|---|
| Integer | No fractional part | Quantity, retry count, headcount |
| Decimal | Has fractional part and defined precision | Rate, weight, temperature |
| Monetary amount | Financial quantity with currency unit and rounding rules | Price, tax, discount, balance |
| Measurement | Has physical or duration unit | Capacity, distance, seconds |

A quantity field should not accept 2.5 if business rules require an integer. A weight field may need to accept 2.5 kg. Monetary fields must specify decimal places by currency and accounting rules.

### 2.2. Testing Domain and Boundary Values

Suppose quantity is allowed from 1 to 99, inclusive:

| Value | Classification | Expected Result |
|---:|---|---|
| -1 | Below domain | Reject |
| 0 | Just below lower boundary | Reject |
| 1 | At lower boundary | Accept if other conditions are valid |
| 2 | Just above lower boundary | Accept |
| 50 | Inside domain | Accept |
| 98 | Just below upper boundary | Accept |
| 99 | At upper boundary | Accept |
| 100 | Just above upper boundary | Reject |

For integers, the adjacent step is typically 1. For decimals, use the resolution supported by the contract. If a percentage rate is accepted to 0.01%, values adjacent to the threshold must step by 0.01 percentage points, not default to 1.

### 2.3. Testing Precision and Rounding Rules

The specification must clarify:

- Number of decimal places accepted.
- Whether excess digits are rounded or rejected.
- Whether rounding occurs per line item or only after summing.
- Which rounding method is used.
- Smallest unit of the result.

For example, if unit price is stored to two decimal places, an input of 12.345 may be rejected or rounded to 12.35 depending on the contract. Do not pick one behavior arbitrarily and use it as the expected result.

For monetary amounts, test cases that can cause cumulative discrepancies:

| Case | Objective |
|---|---|
| Single line with fractional part | Verify rounding of unit price or line amount |
| Multiple lines with fractional parts | Verify per-line rounding vs. post-sum rounding |
| Percentage discount | Verify calculation base and precision |
| Taxes and fees | Verify order of application |
| Partial refund | Verify currency unit and refund cap |

Binary floating-point types should not be used for monetary calculations where unwanted precision errors can occur. Tests must reflect the system's actual data type and arithmetic rules, and compare according to the specified currency unit.

### 2.4. Testing Sign and Special Values

Depending on the field, consider:

- Positive numbers, negative numbers, and zero.
- Numbers with a leading plus sign.
- Numbers with leading zeros.
- Very large or very small numbers.
- Values exceeding data type range.
- Empty strings, whitespace, or non-numeric characters.
- Non-finite values such as NaN or Infinity if the data type and protocol can represent them.

Not every field should accept all representations. For instance, an account balance cannot be negative, whereas a balance adjustment field may allow negative numbers. The rule depends on business meaning.

### 2.5. Testing Locale-Specific Number Formatting

Some systems accept numbers from a UI or import file using locale formatting. Periods and commas may be used differently as decimal or thousands separators.

| String | Possible Interpretation |
|---|---|
| 1,234.56 | One thousand two hundred thirty-four point five six under en-US conventions |
| 1.234,56 | One thousand two hundred thirty-four point five six under conventions common in several European locales |
| 1 234,56 | Written with space thousands separator and comma decimal separator |

Tests must specify the applied locale, the API format, and behavior when receiving an incompatible string. If an API accepts JSON numbers, do not assume UI input formatting rules also apply to the API payload.

### 2.6. Testing Overflow and Storage Limits

A value may be valid under business rules yet exceed the limits of a data type or storage column. Identify technical limits across ingestion, calculation, transmission, and persistence layers.

Cases to consider:

- Maximum supported value.
- Minimum supported value.
- Values just above and just below the limit.
- Additions or multiplications whose result exceeds range even when individual inputs are valid.
- Conversions between numeric types of different widths.

For example, two integers may each lie within the input domain, yet their sum exceeds the storage type's limit. Tests must verify that the system rejects safely or handles according to the contract; values must not wrap around to negative numbers or store wrong results.

## 3. Designing Tests for Dates and Times

Dates and times are often confused because both are represented as strings yet carry different meanings. Before writing tests, determine whether the data is a calendar date, a local date-time, or an absolute instant.

### 3.1. Distinguishing Date, Local DateTime, and Instant

| Conceptual Type | Meaning | Example |
|---|---|---|
| Date | A calendar date, without time or time zone | Birth date, holiday |
| Local DateTime | Date and time on a local clock, insufficient to determine an absolute instant | 09:00 on 12/02 |
| Instant / Timestamp with offset | A specific point on the timeline | 2027-02-12T02:00:00Z |
| Time of day | Time within a day, usually unattached to a specific date | 09:30 |
| Duration | An elapsed span of time | 90 minutes |

If a requirement says "payment due at 17:00", clarify the time zone and date. If it says "birth date", do not convert that date into a UTC timestamp, as doing so can shift the date when displayed in another time zone.

### 3.2. Testing Date Syntax

A date format may be YYYY-MM-DD. Tests must distinguish a syntactically valid string from a date that actually exists.

| Input | Syntax | Calendar Value | Expected Result |
|---|---|---|---|
| 2027-02-12 | Valid | Real date | Accept if business rules are met |
| 2027-02-30 | Well-formed | Does not exist | Reject |
| 2027-13-01 | Well-formed | Invalid month | Reject |
| 12-02-2027 | Differs from required format | Interpretable | Reject or convert only if contract permits |
| 2027/02/12 | Different separator | Interpretable | Per format contract |
| 20270212 | Compact form | Interpretable | Accept only if this format is supported |
| 2027-2-12 | Missing zero-padding | Interpretable | Per published syntax rules |

A permissive parser may accept many formats, but that does not mean the product is allowed to do so. Verify against the exact input contract, especially when multiple systems exchange data.

### 3.3. Testing Leap Days and Month-End Dates

Calendars have special cases:

- February 29 exists only in leap years.
- Months have 28, 29, 30, or 31 days.
- Transitions from month-end to the start of the next month.
- Transitions from year-end to the start of the new year.

| Date | Expectation |
|---|---|
| 2024-02-29 | Valid date in a leap year |
| 2025-02-29 | Invalid date |
| 2027-04-30 | Valid date |
| 2027-04-31 | Invalid |
| 2027-12-31 | Valid date at year-end |
| 2028-01-01 | Valid date at the start of a new year |

If the system calculates due dates, recurring dates, or delivery dates, test how adding a month to a month-end date is handled. For example, adding one month to the 31st may land on the last day of the next month or raise an error, depending on the rule.

### 3.4. Testing Time Zones and Offsets

A timestamp can represent the same instant with different offsets. For example:

~~~text
2027-02-12T09:00:00+07:00
2027-02-12T02:00:00Z
~~~

These two values represent the same instant. If the system compares instants, results must be consistent after conversion. If the system stores local time for an appointment, the business time zone must be preserved for display and scheduling calculations.

Tests should verify:

- Is an offset or time zone required?
- Which time zone is assumed for timestamps without an offset?
- Does the system store UTC or local time with a zone?
- When returning data, is the offset preserved or converted per contract?
- Do two timestamps representing the same instant compare as equal?

Do not assume every timestamp without an offset is UTC. This behavior must be explicitly defined.

### 3.5. Daylight Saving Time and Non-Existent or Ambiguous Times

Some time zones observe Daylight Saving Time (DST). When local clocks spring forward, a time gap does not exist. When clocks fall back, an hour occurs twice.

For appointments in local time, clarify how the system behaves when:

- A user selects a non-existent time on a transition day.
- A user selects an ambiguous time that occurs twice.
- Data provides an explicit offset that mismatches the stored zone.

The behavior may be to reject, require choosing an offset, or automatically select one occurrence per policy. Tests must use a time zone with DST rules and concrete dates rather than merely checking a time string.

### 3.6. Testing Time Boundaries

For a validity window from time A to B, confirm whether endpoints are inclusive. For example, a rule active only while `now` is less than the expiration instant:

~~~text
now < expires_at
~~~

If resolution is milliseconds, test:

| Position | Value |
|---|---|
| Just before | `expires_at` minus 1 ms |
| Exact boundary | `expires_at` |
| Just after | `expires_at` plus 1 ms |

The outcome at the exact instant depends on whether `<` or `<=` was approved. Do not use arbitrary `sleep` calls to test time; fix the clock or pass a reference instant if the architecture permits.

### 3.7. Testing Durations and Date Intervals

For a rule such as "book at least 2 hours and at most 30 days in advance", clarify:

- Is it measured in elapsed absolute hours or local clock hours?
- Are exactly 2 hours and exactly 30 days inclusive?
- Is duration measured from request submission time or system receipt time?
- Is there rounding to minutes or days?
- Do holidays and closing hours affect the rule?

Select values just below, at, and just above each threshold. For business-calendar rules, include weekends, public holidays, and time zones.

## 4. Designing Tests for Identifiers

An *identifier* distinguishes a person, account, order, transaction, product, or resource. An identifier may consist of digits without being a numeric quantity.

For example, customer code `001245` is an identifier string. It must not be converted into the number `1245` if leading zeros carry meaning under the contract.

### 4.1. Distinguishing Identifiers from Numeric Quantities

| Value | Nature | Should Arithmetic Operations Be Performed? |
|---|---|---|
| Quantity 12 | Numeric quantity | Yes, per quantity rules |
| Customer code 001245 | Identifier | No |
| Phone number 0901234567 | Contact/identifier string | No |
| Postal code 700000 | Geographic formatted string | No |
| Line sequence number 12 | Ordinal number | Ordering may be compared; not necessarily a quantity |

If an identifier is stored as a numeric type, leading zeros may be lost and formatting may change. Tests must verify that the value is preserved across input, storage, querying, export, and integration.

### 4.2. Testing Identifier Syntax

An identifier may have rules for:

- Minimum and maximum length.
- Allowed character set.
- Prefix or suffix.
- Separators.
- Uppercase/lowercase sensitivity.
- Check digit or checksum.
- Uniqueness within a scope.

For example, a customer code consisting of the letter `C` followed by 8 digits:

~~~text
C[0-9]{8}
~~~

Test cases:

| Input | Reason | Result |
|---|---|---|
| C00124567 | Matches pattern and length | Accept syntax |
| C1234567 | Missing one digit | Reject |
| c00124567 | Wrong case if pattern is case-sensitive | Per contract |
| C0012A567 | Letter in digit-only position | Reject |
| X00124567 | Wrong prefix | Reject |
| C001245670 | Longer than pattern | Reject |
| C 00124567 | Contains space | Per normalization policy or reject |

A syntactically valid value does not guarantee existence or ownership by the current actor. Separate checks for syntax, existence, uniqueness, and access rights.

### 4.3. Testing Identifier Uniqueness Within Scope

Uniqueness may apply system-wide or within a narrower scope:

- Order code unique across the entire system.
- Product code unique within a supplier.
- Username unique within an organization.
- Document number unique per fiscal year.

Tests must create duplicate records inside the same scope and outside the scope to verify the constraint properly.

| Scope | Data | Expected Result |
|---|---|---|
| Same organization | Username already exists | Reject if required unique per organization |
| Different organization | Same username | Accept if uniqueness is scoped per organization |
| Same system | Transaction ID already exists | Reject or handle idempotently per contract |

If two requests create the same identifier concurrently, sequential tests may miss a race condition. Run dedicated concurrency tests and verify that only one operation succeeds if uniqueness is required.

### 4.4. Testing Identifiers with Checksums

Some identifiers include a check digit to catch typing or transmission errors. Tests should include:

- Valid code with a correct checksum.
- Code with one altered digit causing a checksum mismatch.
- Code with an invalid length.
- Code containing disallowed characters.
- Code with a valid checksum that does not exist in the system.

A valid checksum only verifies algorithmic consistency of the code; it does not prove the code was legitimately issued or belongs to the current user. Do not confuse checksum validation with identity verification.

### 4.5. Case Sensitivity and Identifier Normalization

The contract must define whether identifiers are case-sensitive. For example, code `ABC123` may be treated as equivalent to `abc123` if normalized to uppercase; in another system, they may be two distinct codes.

Check:

- Uppercase and lowercase letters.
- Leading/trailing whitespace.
- Whether separators may be omitted.
- Whether Unicode is normalized.
- Whether storage and retrieval representations are consistent.
- Whether search uses the same comparison rules as creation.

If normalization is applied, clarify whether it occurs before or after uniqueness checks. Two identifiers with different surface forms that become identical after normalization can cause collisions.

## 5. Designing Tests for Pattern-Based Strings

A *pattern-based string* is text data that must follow a defined structure, such as an email address, phone number, postal code, SKU, transaction code, or username.

A syntax pattern often uses a *regular expression*, but a regex only checks the structural portion it was designed for. It does not prove the data is real, active, or owned by the user.

### 5.1. Defining Allowed Character Sets

The specification must clarify:

- Are only Latin letters accepted, or is Unicode supported?
- Are both uppercase and lowercase allowed?
- Are digits allowed?
- Are spaces, hyphens, periods, or underscores allowed?
- Are combining characters or emojis allowed?
- Is leading/trailing whitespace automatically trimmed?

For example, a username allowing only ASCII letters, digits, and underscores, 4 to 20 characters long:

~~~text
^[A-Za-z0-9_]{4,20}$
~~~

Tests must verify both length and characters:

| Input | Characteristic | Result |
|---|---|---|
| minh_01 | 7 allowed characters | Accept |
| abc | Shorter than 4 | Reject |
| account_name_123456 | Longer than 20 if counted per pattern | Reject |
| user-name | Contains disallowed hyphen | Reject |
| tênuser | Contains non-ASCII character | Reject under this pattern |
| user 01 | Contains space | Reject |

If the product aims to support Vietnamese or Unicode names, update the requirements and pattern. Do not use an ASCII-only regex and treat it as a universal rule for all usernames.

### 5.2. String Length and Character Counting

"Maximum 40 characters" can be interpreted in multiple ways:

- Number of bytes in the encoding.
- Number of Unicode code points.
- Number of UTF-16 code units.
- Number of grapheme clusters perceived by a user as single characters.

These counting methods can produce different results. One visible character may consist of multiple code points, such as a base letter plus combining diacritics. An emoji may consist of multiple code points.

Tests must specify the counting unit in the contract and build boundary inputs in that exact unit. Check input, storage, and display to detect truncation or length discrepancies.

### 5.3. Unicode Normalization

A character can be represented as a single precomposed code point or a base letter plus combining marks. Two strings may look identical yet have different bytes.

If the product normalizes Unicode, identify the normalization form used (such as NFC or NFKC) and when normalization occurs. Tests should cover:

- Strings already in normalized form.
- Equivalent strings with different code points.
- Two strings becoming identical after normalization.
- Identifiers potentially colliding after normalization.
- Strings containing visually similar characters from different scripts when spoofing risk is relevant.

Not every string should be normalized automatically. For passwords, signatures, binary codes, or data where exact code points matter, normalization can alter the value. The rule must follow the field's contract.

### 5.4. Whitespace and Control Characters

Whitespace can appear at the start, end, or middle of a string. Some systems trim before saving; some preserve as-is; some reject.

Cases to consider:

- Empty string.
- Whitespace-only string.
- Leading or trailing spaces.
- Multiple consecutive spaces.
- Tabs or line breaks.
- Control characters or invisible characters.
- Non-breaking spaces.

If the system trims automatically, verify both the normalized stored value and the response returned to the user. If trimming makes two different identifiers identical, test uniqueness after normalization.

### 5.5. Distinguishing Empty String, Null, and Missing Property

These three cases are not synonymous:

| Input Form | Common Meaning |
|---|---|
| Missing property | The sender did not provide the field |
| Null value | The field is present with no value |
| Empty string | A text value of length 0 is provided |
| Whitespace-only string | Has characters but may contain no meaningful content |

An API may apply different rules to each case. For a required field, all three may be rejected yet return different error codes or messages. For an optional field, omitting the property may be valid while an empty string is invalid.

Do not replace all these cases with a single "blank value" test if the contract distinguishes them.

## 6. Examples for Common Business Strings

### 6.1. Email

Email validation usually requires more than a regex check. It can be separated into:

1. Basic structure according to the set of formats supported by the product.
2. Length of each part and the full address.
3. Case sensitivity and normalization rules.
4. Domain checks or domain policies, if applicable.
5. Ownership verification via confirmation email if business rules require it.

Test examples:

| Input | Objective |
|---|---|
| user@example.com | Valid basic format |
| user.example.com | Missing required `@` separator |
| user@ | Missing domain part |
| @example.com | Missing local part |
| user name@example.com | Space disallowed by policy |
| string exceeding limit | Verify length limit |

A simple regex cannot cover every standards-compliant email address. Define the exact set of addresses the product commits to support rather than claiming a short expression is a complete validator.

### 6.2. Phone Numbers

Phone numbers should be validated according to supported countries or numbering plans. A digit-only string may have the wrong length or fall outside valid number ranges.

Cases:

- With and without country code.
- With a leading plus sign.
- With spaces or separators.
- With leading zero per national rules.
- Too short or too long.
- Containing letters or disallowed characters.
- Structurally valid number that is unassigned or unverifiable.

Do not convert phone numbers to numeric types because leading zeros and formatting can be lost. If the system normalizes to E.164 format, verify both accepted inputs and stored normalized values.

### 6.3. Postal Codes

Postal codes vary in format by country and may contain letters, digits, spaces, or separators. Do not use one shared pattern for all countries.

Tests must specify the applicable country or region, length, character set, spaces, and normalization. A pattern-valid code is not necessarily an active code or valid for a specific address.

### 6.4. SKUs and Product Codes

An SKU code may contain a supplier prefix, product group, and sequence number. Tests must distinguish:

- Pattern-valid yet non-existent.
- Existing yet discontinued.
- Existing and sellable.
- Wrong prefix or checksum.
- Duplicate within the same supplier.
- Same string with different casing if policy is case-sensitive.

Do not use a regex test to conclude a product can be ordered. Syntax, existence, commercial status, and inventory are separate rules.

## 7. Handling Normalization and Post-Conversion Verification

Some inputs are normalized prior to storage or processing. Normalization may include:

- Stripping leading/trailing whitespace.
- Converting to uppercase or lowercase.
- Unicode normalization.
- Number or date format normalization.
- Converting timestamps to UTC.
- Converting phone numbers to a canonical format.
- Normalizing identifier separators or prefixes.

Tests must identify three values:

1. The value submitted by the user.
2. The normalized value after system processing.
3. The stored or returned value specified by the contract.

Example customer code input with whitespace:

~~~text
"  C00124567  "
~~~

If the contract requires trimming, the stored value may be `C00124567`. If the contract requires rejecting whitespace, the outcome must be a validation error. Tests must verify both returned values and persisted data, not just UI notifications.

### Testing Consistency via Round-Trip

A round-trip is the process of submitting, saving, reading back, and comparing data under published conversion rules.

For example:

1. Submit an identifier with leading zeros.
2. Save the record.
3. Read it back via API.
4. Export data if export is in scope.
5. Verify the identifier was not converted to a number or truncated.

For time values, round-trip comparisons must check the same instant after offset conversion. For money, compare by the defined unit and precision. The returned string does not have to match the input character-for-character if the contract allows normalization; what matters is that semantics are preserved.

## 8. Designing Valid and Invalid Partitions for Each Domain

For each field, build well-founded partitions. A useful template:

| Field | Partition | Characteristics | Representative Value | Expected |
|---|---|---|---|---|
| Quantity | Valid | Integer within limits | 5 | Accept if inventory suffices |
| Quantity | Out of domain | Negative or above max | 0 or 101 | Reject |
| Date | Valid format | Real calendar date | 2027-02-12 | Accept syntax |
| Date | Non-existent date | Invalid day/month for calendar | 2027-02-30 | Reject |
| Identifier | Valid pattern | Valid prefix and length | C00124567 | Pass syntax check |
| Identifier | Invalid pattern | Wrong prefix or length | X00124567 | Reject |
| String | Valid pattern | Allowed characters and length | minh_01 | Accept syntax |
| String | Invalid pattern | Forbidden character | user-name | Reject |

Do not lump all failures into one partition if outcomes must be distinguished. For example, null, wrong type, and invalid format may return different error codes and require separate tests.

### Combining with Boundary Value Analysis

After partitioning, pick values just below, right at, and just above each boundary:

- Quantity from 1 to 99: 0, 1, 2 and 98, 99, 100.
- String from 4 to 20 characters: lengths 3, 4, 5 and 19, 20, 21.
- File up to 10 MiB: 10 MiB minus 1 byte, exact 10 MiB, and plus 1 byte.
- Expiration instant: just before, right at, and just after expiration at the supported precision.

Partitioning identifies groups; BVA tests transition points. The two techniques should be used together when boundary risk is significant.

## 9. Testing Multi-Field Relationships

A value may have the right type and pass its individual domain check yet still be invalid in combination with another field.

For example:

- End date must be after start date.
- Number of children cannot exceed total guests.
- Discount cannot exceed merchandise value if policy forbids it.
- Order quantity cannot exceed sellable inventory.
- Delivery date must be after order date and within operating schedules.
- Identifier must belong to the organization or account performing the action.

Separate single-field domain tests from cross-field relationship tests:

| Test | Field A | Field B | Objective |
|---|---|---|---|
| D-01 | start = 10:00 | end = 11:00 | Valid relationship |
| D-02 | start = 10:00 | end = 10:00 | Test equality boundary |
| D-03 | start = 11:00 | end = 10:00 | Test invalid ordering |

To keep conclusions clear, keep other conditions valid. If both date format and time ordering are invalid simultaneously, the system may return the first error and the test will fail to verify the relationship rule.

## 10. Testing Syntax Across Multiple Entry Channels

A system may receive the same kind of data through multiple channels:

- UI forms.
- Public APIs.
- CSV or Excel import files.
- Queue messages.
- External service callbacks.
- Sync data from another system.

Different channels may use different parsers and validation rules. Identify each channel's contract and test risky entry paths.

For example, the UI trims whitespace automatically while the API does not. If the same field is saved across both channels, data can become inconsistent. Tests should compare:

| Channel | Input | Expected Behavior |
|---|---|---|
| UI | String with leading/trailing spaces | Per published UI rules |
| API | Same string | Per API contract |
| Import | Same string in a cell | Per import rules |

All channels do not necessarily have to behave identically if contracts differ. However, differences must be intentional, documented, and never corrupt data or bypass security checks.

## 11. Avoiding False Assumptions When Using Regex and Parsers

Regexes and parsers are useful tools, yet they can create a false impression that a field is fully validated.

Common mistakes:

- Using a naive email regex and assuming all standards-compliant addresses are supported.
- Validating phone numbers solely by digit count without considering country rules.
- Validating dates by string shape without checking calendar existence.
- Checking code pattern without checking existence, status, or authorization.
- Using unanchored regexes, allowing strings with extra characters to partially match.
- Forgetting Unicode, whitespace, or control characters.
- Using parsers that auto-guess locale and accept unsupported formats.
- Normalizing before validation in ways that lose data or cause identifier collisions.

A full-pattern regex typically requires start and end anchors if the entire string must match. For example:

~~~text
^[A-Z]{2}[0-9]{6}$
~~~

Omitting the end anchor can allow a string with trailing characters to match under some regex usages. Verify how the library is invoked and which flags are used, not just the expression itself.

For complex patterns, consider execution time and the risk of catastrophic regex backtracking on long or crafted inputs. Bounding input length and using patterns with appropriate complexity is part of quality verification.

## 12. Comprehensive Example: Creating a Customer Profile

Assume the confirmed requirements are:

- System-issued customer ID with prefix `C` and 8 digits.
- Display name from 2 to 40 characters measured in code points after NFC normalization.
- Date of birth is a valid calendar date in `YYYY-MM-DD` format.
- Loyalty points is an integer from 0 to 100,000.
- Email belongs to the product's supported format set and must be verified before use for notifications.

### Domain and Syntax Analysis

| Field | Syntax / Type | Domain or Rule | Additional Checks |
|---|---|---|---|
| Customer ID | `C` followed by 8 digits | Unique, system-issued | Do not allow client-supplied ID if contract forbids |
| Display name | Unicode string | 2–40 code points after NFC | Allowed characters, whitespace |
| Date of birth | `YYYY-MM-DD` | Existing calendar date | Minimum age if required by business rules |
| Loyalty points | Integer | 0–100,000 | Updated per point-accrual rules |
| Email | String matching supported format set | Valid length and structure | Verify ownership if required |

### Representative Test Cases

| Test ID | Input | Objective | Expected |
|---|---|---|---|
| TC-CUST-001 | Name 10 code points, valid date, 0 points | Valid in-domain values | Create profile |
| TC-CUST-002 | Name 1 code point | String lower boundary | Reject length |
| TC-CUST-003 | Name 40 code points | At upper boundary | Accept if characters are valid |
| TC-CUST-004 | Name 41 code points | Exceeds upper boundary | Reject |
| TC-CUST-005 | Date 2025-02-29 | Non-existent date | Reject date |
| TC-CUST-006 | Date 2024-02-29 | Valid leap day | Accept syntax |
| TC-CUST-007 | Points -1 | Below domain | Reject |
| TC-CUST-008 | Points 100,001 | Above domain | Reject |
| TC-CUST-009 | Malformed email | Invalid syntax | Reject |
| TC-CUST-010 | Two Unicode names equivalent after NFC | Verify normalization and uniqueness if applicable | Outcome per duplicate-name policy |

### Detailed Test Case Example for Leap Day

| Attribute | Value |
|---|---|
| Test case ID | TC-CUST-006 |
| Objective | Verify the system accepts February 29 of a leap year |
| Requirement | REQ-CUST-DOB-01 |
| Input | Date of birth 2024-02-29 |
| Preconditions | Profile creation API ready; other required fields valid |
| Step 1 | Send request to create profile with date of birth 2024-02-29 |
| Step 1 result | Parser accepts date in YYYY-MM-DD format |
| Final result | Date of birth is stored as exact calendar date 2024-02-29 and read back without shifting due to time zone |
| Evidence | Request/response, Customer ID, and read-back date value |

This test verifies only calendar date validity. If the product also enforces minimum age or past-date restrictions, test those conditions separately to avoid mixing multiple objectives.

## 13. Test Design Template for Data Domains and Syntax

Use the following table to plan tests for each field:

| Field | Type / Syntax | Valid Domain | Invalid Partitions | Boundaries to Test | Normalization | Expected / Oracle |
|---|---|---|---|---|---|---|
| Field name | Data type | Allowed value set | Wrong type, wrong pattern, missing | Min/max or threshold | Trim, case, Unicode | Accept/reject and stored value |

For each test case, document:

- Requirement ID or rule ID.
- Field and domain under test.
- Raw test data.
- Relevant locale, time zone, encoding, or unit.
- Preconditions and data state.
- Input or transmission action.
- Validation result.
- Post-normalization value if applicable.
- Stored and read-back result if in scope.
- Evidence and error codes.

### Example Template for a Numeric Test

~~~text
Test ID: TC-QTY-BOUNDARY-001
Requirement: REQ-ORDER-QTY-01
Field: quantity
Domain: integer 1..99 inclusive
Position: exactly lower boundary
Input: 1
Preconditions: product active; stock >= 1
Action: submit order line
Expected: request accepted; quantity stored as 1
Evidence: request, response, order line record
~~~

This template clarifies that the test checks the boundary of the quantity field. Inventory is set high enough not to interfere with the objective.

## 14. Traceability from Requirements to Data Partitions and Test Cases

Traceability reveals which tests cover each data rule and which tests require updates when requirements change.

A traceability chain can look like:

~~~text
Requirement
   -> Data field / domain
      -> Syntax and normalization rule
         -> Equivalence class / boundary
            -> Test case
               -> Test run / evidence / defect
~~~

Example:

| Requirement | Field / Rule | Partition or Boundary | Test Case |
|---|---|---|---|
| REQ-BOOK-01 | `guest_count` is integer 1–8 | Below, at, and above lower boundary | TC-GUEST-001, 002, 003 |
| REQ-CUST-02 | Date of birth is a valid calendar date | Leap day and non-existent date | TC-DATE-004, 005 |
| REQ-ID-01 | Customer ID matches `C` + 8 digits | Valid and invalid pattern | TC-ID-006, 007 |
| REQ-USER-03 | Username 4–20 chars matching pattern | Length and character set | TC-STR-008, 009, 010 |

When a rule changes—for example, max name length increases from 40 to 60 code points—update the partitions, boundaries, expected results, and linked test cases. Do not simply edit one number while leaving stale tests around old and new boundaries.

## 15. Common Mistakes

- **Confusing identifiers with numbers:** Losing leading zeros or altering representation.
- **Testing syntax only:** Skipping existence, uniqueness, status, and authorization checks.
- **Omitting units:** Misinterpreting amounts, weights, or durations.
- **Ignoring precision:** Expected results mismatching rounding rules.
- **Confusing Date with Instant:** Calendar dates shifting due to time zone conversion.
- **Leaving offset unspecified:** Same time string interpreted differently across environments.
- **Checking date format only:** Accepting non-existent calendar dates.
- **Using overly naive regexes:** Rejecting valid data or accepting strings with extra suffixes.
- **Ignoring Unicode:** Wrong length and uniqueness results after normalization.
- **Merging null, missing, and empty string:** Missing distinctions in the API contract.
- **Skipping round-trip checks:** Data altered after persistence or export.
- **Not testing across multiple input channels:** UI, API, and imports producing inconsistent data.
- **Ignoring overflow or size limits:** Individually valid values producing results beyond storage capacity.

## 16. Review Checklist

| Group | Questions |
|---|---|
| Data type | Is the field an integer, decimal, money, date, timestamp, identifier, or string? |
| Domain | Are min/max, enum set, and endpoint inclusivity clear? |
| Syntax | Are format, separators, encoding, and locale specified? |
| Units | Are currency, length, duration, and resolution clearly stated? |
| Numbers | Are sign, leading zeros, precision, rounding, and overflow tested? |
| Dates and times | Are calendar date, local date-time, and instant distinguished? |
| Time zones | Are offset, zone, and ambiguous time handling clear? |
| Identifiers | Are representation preservation, pattern, uniqueness, and scope checked? |
| Strings | Are character set, length unit, Unicode, whitespace, and normalization clear? |
| Missing data | Are null, missing property, empty string, and whitespace distinguished? |
| Relationships | Are multi-field constraints tested? |
| Input channels | Do UI, API, imports, and external services share a contract or have intentional differences? |
| Round-trip | Are values preserved across save, read, and export? |
| Traceability | Are partitions and boundaries linked to requirements and test cases? |

## 17. Practical Workflow

When designing tests for a data field, follow this sequence:

1. Identify business meaning and distinguish data types from identifiers.
2. Document valid domain, type, syntax, unit, and precision.
3. Identify null, missing, empty, wrong-type, and unsupported representations.
4. Partition into valid and invalid equivalence classes.
5. Select values just below, right at, and just above critical boundaries.
6. Specify normalization rules, locale, time zone, encoding, and storage behavior.
7. Test relationships with other fields and business states.
8. Identify behavior across every relevant input channel.
9. Write test cases with concrete inputs, expected results, and evidence.
10. Test round-trip, uniqueness, and consistency where applicable.
11. Link tests to requirements and update when domains or syntax change.

Good data testing does not stop at confirming a string matches a pattern or a number falls in a range. It must verify the right semantics, representation, limits, and post-conversion behavior. By clearly separating data domains, syntax, and business rules, teams can design more accurate tests for numbers, dates and times, identifiers, and pattern-based strings while producing clear evidence for traceability and defect investigation.
