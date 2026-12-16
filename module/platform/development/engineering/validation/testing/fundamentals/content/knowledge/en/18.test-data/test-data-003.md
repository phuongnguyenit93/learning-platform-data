# Empty, Null, Extreme Values, and Data Type Boundaries

## Learning Objectives

Test data is not merely a set of valid values to fill into a form. Many defects arise when data has no value, holds an empty value, sits at a data type limit, or is converted between components. An empty string may differ from an omitted field; `null` may mean deleting data; zero may be a valid value; `false` may be an intentional choice. If a team lumps these cases together under a single concept of "no data," testing will miss critical processing branches.

After this lesson, learners can:

- Distinguish missing fields, `null`, empty strings, whitespace-only strings, zero, and `false`.
- Determine the meaning of each value based on the API contract, business rules, and data model.
- Design test data for numeric, string, date/time, array, and nested-structure boundaries.
- Detect defects in type coercion, overflow, precision loss, normalization, and data serialization.
- Inspect discrepancies among input data, persisted data, and returned data.
- Prepare safe, reproducible, and isolated fixtures across test cases.
- Evaluate data coverage by risk instead of merely counting how many values were tried.

## 1. Why Do "Nothing" Values Matter?

Suppose a customer profile has a secondary phone number field. A user might:

- Omit this field when updating the profile.
- Send the field with value `null`.
- Send an empty string.
- Send a string containing only spaces.
- Send the number 0 as a number or as the string `"0"`.

These cases do not necessarily share the same meaning. In an update API, an omitted field may mean "keep the current number," `null` may mean "delete the secondary number," while an empty string might be rejected or normalized to `null`. If the system treats them all identically, it may accidentally delete data or retain data the user intended to clear.

A similar issue arises with quantities. The value 0 can mean an empty cart, zero quantity, or zero remaining uses. Yet if code checks truthiness instead of checking presence, 0 may be mistaken for missing data. The value `false` can also be a valid choice, such as a user explicitly turning off notifications.

Therefore, test data design must be grounded in what data means in the contract and business domain. There is no universal rule that `null`, empty, 0, and `false` are interchangeable.

## 2. Distinguishing Commonly Confused Values

| Case | Common Meaning | Example |
| --- | --- | --- |
| Missing / absent field | Key or property is not present in sent payload | JSON does not contain the `phone` field |
| `null` | Field is present, with value explicitly declared as no value | `phone: null` |
| Empty string | String exists with length 0 | `name: ""` |
| Whitespace-only string | Contains characters, but no visible content | `name: "   "` |
| Number 0 | Numeric value equal to zero | `quantity: 0` |
| Boolean `false` | Logical false value sent explicitly | `enabled: false` |
| Empty array | List exists with zero elements | `items: []` |
| Empty object | Structure exists with zero properties | `preferences: {}` |
| `undefined` | Language-specific value indicating unassigned or non-existent | Unassigned JavaScript property |

These meanings represent conceptual distinctions. Actual behavior must follow the product's contract. For example, one API might specify that an empty string is accepted to clear a note, while another requires omitting the field or sending `null`.

### 2.1. Missing Fields vs. Null

A missing field means the information does not appear in the message. `null` is an explicitly transmitted value signifying no value. In JSON, these are two different structures:

~~~json
{}
~~~

~~~json
{"middleName": null}
~~~

A contract may:

- Require the field to appear and reject `null`.
- Allow omitting the field while forbidding `null`.
- Allow both omitting the field and sending `null` with distinct meanings.
- Allow `null` to delete data or signify an unspecified state.

For partial-update APIs, a missing field commonly means leave the attribute unchanged, whereas `null` may mean clear the attribute. That is only a common convention and must be confirmed against the specific contract.

### 2.2. Null vs. Empty String

`null` is not a string. An empty string is still a string-typed value with length 0. Some systems persist the two values differently; some databases or application layers may normalize them according to internal policy.

For a notes field:

- `null` may mean the note is unset.
- An empty string may mean the user intentionally cleared the content.
- An omitted field in an update request may mean preserve the existing note.

If the product does not distinguish these states, document the normalization rule explicitly rather than letting each layer decide on its own.

### 2.3. Whitespace Strings

A string containing only spaces, tabs, or newlines is not identical to an empty string at the data level. An application might trim before validating, or retain it as-is if whitespace is significant.

Cases to consider:

- A single regular space.
- Multiple consecutive spaces.
- Tabs.
- Newlines.
- Unicode whitespace.
- Leading or trailing whitespace.
- A string with content surrounded by whitespace.

Expected results must state clearly whether the system rejects, trims, normalizes, or stores it verbatim.

### 2.4. Zero and False

Zero can be valid data: zero balance, zero remaining uses, zero discount, or zero-based page index. `false` can also be a valid value: a user disabling notifications or declining an option.

Avoid checking "has value" via truthiness checks in programming languages. Such conditions can mistake `0`, `false`, or `""` for a missing field. Check attribute presence separately from its value.

## 3. Determining the Data Contract Before Creating Test Data

Before picking values, know what types the system expects, what domains are accepted, and how special values are interpreted.

### 3.1. Questions for Every Field

1. Is the field required?
2. Is `null` permitted?
3. Is an empty string accepted?
4. Are whitespace-only strings trimmed or rejected?
5. Must the data type be number, string, boolean, array, or object?
6. Is type coercion from string to number or number to string accepted?
7. What are the minimum and maximum values? Are endpoints inclusive?
8. What is the precision or unit?
9. Are there normalization rules before validation?
10. When data is invalid, what error does the system return and does it preserve prior state?

### 3.2. Sources of Truth

The data contract may be described in:

- Requirement specifications and business rules.
- Request/response schemas or JSON Schema.
- API definitions and integration documentation.
- Source code data types and domain models.
- Database constraints.
- Import/export specifications or file format documentation.
- Validation policies and error-message standards.

If sources conflict, ask the owner for clarification. Never treat the accidental behavior of a current build as the official contract.

### 3.3. Building a Field Data Matrix

For each field, build a matrix:

| Data Group | Example Value | Objective |
| --- | --- | --- |
| Missing field | Key omitted | Check requiredness and defaults |
| Null | Send `null` | Check nullability and delete/unset meaning |
| Empty | `""` or `[]` | Check empty structures |
| Whitespace | `"   "` | Check trimming and normalization |
| Falsy/default-like values | `0` or `false` | Check it is not confused with missing |
| Wrong type | `"12"` instead of number `12` | Check strict typing or coercion |
| Lower boundary | `min - delta`, `min` | Check lower domain |
| Upper boundary | `max`, `max + delta` | Check upper limit |
| Extreme values | Very large/small values within type domain | Check overflow, precision, and resource limits |

Not every field needs every group. Choose groups suited to the data type and risk.

## 4. Empty Strings, Whitespace, and String Limits

### 4.1. Minimum and Maximum Length

Suppose a display name must be 2 to 30 characters. A dataset might include:

| Data | Length per Defined Rule | Expectation |
| --- | ---: | --- |
| Empty string | 0 | Reject |
| One character | 1 | Reject |
| Two characters | 2 | Accept |
| Three characters | 3 | Accept |
| 29 characters | 29 | Accept |
| 30 characters | 30 | Accept |
| 31 characters | 31 | Reject |

This is boundary value testing applied to strings. However, you must know whether the system counts bytes, Unicode code points, or grapheme clusters. Those three counting methods can yield different results.

### 4.2. Empty Strings and Whitespace-Only Strings

For a required name field, test:

- Omitting the field.
- Sending `null`.
- Sending an empty string.
- Sending a single space.
- Sending multiple spaces.
- Sending tabs or newlines.
- Sending a valid name with leading/trailing whitespace.

If the policy trims, verify the normalized value is stored accurately. If the system rejects, verify no record is created or partially updated.

### 4.3. Unicode and Normalization

Visually identical strings can be represented by different code point sequences. For instance, an accented character can be a precomposed character or a base letter plus a combining mark. For comparison, searching, or length counting, the system needs explicit normalization rules.

Consider:

- Vietnamese accented characters.
- Combining characters.
- Emojis and composite emoji sequences.
- Latin and non-Latin alphabets if supported.
- Control characters or non-printable characters.
- Strings containing Unicode spaces.

Do not assume one visible character always equals one byte or one code point.

### 4.4. Storage Limits Differ from Business Limits

A field might have a business limit of 30 characters while the database column limits by byte count. A Unicode string can exceed the byte limit even when visible characters are 30 or fewer. Testing must check both the business contract and storage limits, ensuring errors are returned gracefully.

## 5. Null, Missing Values, and Partial Updates

Create, full-update, and partial-update operations may have different rules.

### 5.1. Profile Update Example

Suppose an existing profile has secondary phone `0900000000`. The update API receives an object:

| Payload | Possible Meaning | Expected State to Confirm |
| --- | --- | --- |
| Key `secondaryPhone` omitted | No change requested for field | Keep existing number |
| `secondaryPhone = null` | Request to delete secondary phone | Store `null` or remove association |
| `secondaryPhone = ""` | Empty string value | Reject or normalize per contract |
| `secondaryPhone = "   "` | Whitespace only | Trim, reject, or handle per contract |
| `secondaryPhone = "0911111111"` | Valid new number | Update to new number |

This is an example of a PATCH-style update; real APIs may specify differently. What matters is clearly distinguishing "unchanged," "delete," and "set to empty."

### 5.2. Avoiding Unintended Data Loss

When updating one field, verify unrelated fields remain intact. A common bug is a data-mapping layer turning omitted fields into `null` and overwriting the whole record. Test cases should inspect both target fields and neighboring fields.

### 5.3. Null in Queries and Databases

In SQL, `null` represents an unknown or absent value; standard comparisons with `null` do not work like comparisons with a concrete value. Conditions require proper null checks, and logical expressions can evaluate to `UNKNOWN`.

For example, conditions like `phone != null` and `phone = null` are not SQL equivalents to string comparisons. Use `IS NULL` or `IS NOT NULL`. Query and reporting tests should include `null` data to catch faulty filtering or counting.

Note also: `COUNT(column)` typically ignores `null` values, whereas `COUNT(*)` counts rows. If a report needs to count all profiles, choosing the wrong expression can undercount results.

## 6. Numeric Types and Representation Boundaries

A value may be valid in business terms yet unrepresentable in the data type or storage layer. Conversely, a value may fit within the data type range yet exceed business limits.

### 6.1. Signed and Unsigned Integers

Some common integer types have ranges:

| Example Type | Minimum Value | Maximum Value |
| --- | ---: | ---: |
| signed 8-bit | -128 | 127 |
| unsigned 8-bit | 0 | 255 |
| signed 16-bit | -32,768 | 32,767 |
| signed 32-bit | -2,147,483,648 | 2,147,483,647 |
| signed 64-bit | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

Exact ranges depend on type and platform. For each type, test:

- Minimum valid value.
- Maximum valid value.
- One below min.
- One above max.
- Negative values if unsigned or business-disallowed.
- Values beyond the type's range.

Do not assume the system automatically rejects overflow. Some languages or operations wrap around, throw exceptions, lose precision, or promote to wider types. Behavior must be tested at the proper processing layer.

### 6.2. Integers and Floating-Point Numbers

Numeric values received by an API may arrive as strings, integers, or floating-point numbers. For example, `"12"`, `12`, and `12.0` may be accepted or rejected differently depending on schema.

Cases to consider:

- Properly typed integer.
- Float when only integer is accepted.
- String containing digits.
- String with thousands or decimal separators.
- Negative values.
- Very large or very small numbers.
- `NaN` and `Infinity` if the platform can produce them.
- Non-finite values sent over protocols that do not support them.

Standard JSON has no `NaN` or `Infinity` literals. If internal code uses numeric types capable of holding these values, verify converters and serializers do not generate invalid payloads.

### 6.3. Safe Numbers and Precision

Some environments use binary floating-point numbers to represent numbers. With JavaScript `Number`, integers are represented accurately only between `-(2^53 - 1)` and `2^53 - 1`. Larger integers can lose precision.

If an API accepts large IDs, large monetary sums, or high counters, do not assume every layer preserves the exact numeric value. Passing them as strings per contract or using an appropriate big-integer type may be necessary.

Test:

- Values near the safe limit.
- Values equal to the limit.
- Values beyond the limit.
- Round-tripping across JSON, client, server, and database.
- Comparisons, sorting, and arithmetic after conversion.

### 6.4. Decimals and Currency

Binary floating-point numbers cannot represent every decimal fraction exactly. Thus, adding or multiplying money can introduce tiny inaccuracies. Financial systems typically require decimal types or integers in minor currency units, alongside defined rounding rules.

For example, if values are stored to two decimal places, test:

- `0.00`.
- `0.01`.
- `0.02`.
- Midpoint values between rounding steps.
- Maximum allowed value.
- Just above the maximum allowed value.
- Negative values if disallowed by business rules.

Specify whether rounding applies per line item or after summing, and which rounding mode applies. Do not infer the rule from a single build's observed output.

## 7. Boolean Types and Type Coercion

Booleans have only two logical values, `true` and `false`, yet input data may include representations such as `"true"`, `"false"`, `"0"`, `"1"`, `0`, `1`, or `""`.

The contract must state whether these representations are accepted. Do not let clients send inconsistent types and rely on implicit server coercion.

Example field `receiveNotifications`:

| Input | Question to Verify |
| --- | --- |
| `true` | Enables notifications |
| `false` | Disables notifications |
| Field omitted | Keep default or keep existing state? |
| `null` | Unset, clear selection, or reject? |
| `"false"` | Is string rejected or coerced to boolean `false`? |
| `0` | Is it accepted as `false`? |
| `""` | Is it rejected? |

A frequent defect is truthiness checking: `false` is treated as if the field were omitted, making it impossible to disable the option. Check field presence separately from its logical value.

## 8. Dates, Times, and Extreme Temporal Values

Dates and times involve many data formats and rules:

- Calendar dates without time.
- Instants with timezone or offset.
- Timestamps in seconds or milliseconds.
- Time intervals or durations.
- Non-existent calendar dates.
- Values outside library or database limits.

### 8.1. Valid and Invalid Dates

Test:

- End-of-month days: 28, 29, 30, or 31 depending on month.
- Feb 29 in leap years and non-leap years.
- Day 31 in a 30-day month.
- Month 0 or 13.
- Day 0.
- Years at system-supported boundaries.

Do not check only string format. A string formatted as `YYYY-MM-DD` can still represent a non-existent date.

### 8.2. Timezones and Timestamps

Time values require clear units and timezone rules. Timestamps in seconds vs. milliseconds differ by a factor of 1,000; passing the wrong unit can shift displayed dates drastically.

Test:

- Moments before, at, and after expiration boundaries.
- Different timezone offsets representing the same instant.
- Moments near midnight.
- Month transitions, year transitions, and leap years.
- Negative or extreme timestamps if the system can receive them.

Do not assume every environment shares the same timezone or date-parsing behavior.

## 9. Arrays, Objects, and Nested Data

A list or object field also has distinct states:

| Data | Meaning to Verify |
| --- | --- |
| Missing field | List or object not provided |
| `null` | No structure or unset value |
| `[]` | List exists with zero elements |
| `{}` | Object exists with zero properties |
| Single element | Minimal case with content |
| Exact element limit | Permitted boundary point |
| Exceeding limit | Check rejection or limit per contract |
| Null element | Check element-level nullability |
| Wrong-type element | Check schema and nested validation |

For example, an API receives a notification recipient list. `[]` may mean send to no one; `null` may leave the list unspecified; an omitted field may use a default list. These meanings must be defined.

### 9.1. Structural Depth and Size

For nested JSON, inspect:

- Maximum nesting depth.
- Element count in arrays.
- Property count in objects.
- Very long strings in child properties.
- Nested `null` or wrong-type elements.
- Recursive structures or circular references in internal models.

Do not send massive payloads in real environments if doing so risks resource exhaustion. Use test environments, size caps, and controlled data.

## 10. Data Types Across System Layers

Data typically flows through multiple layers: UI, client, API gateway, service, message queue, database, and reports. Each layer may convert or normalize data.

### 10.1. Input and Serialization

A value can change type when serialized into JSON or a message. Verify:

- Whether numbers are sent as numbers or strings.
- Whether booleans are serialized as strings.
- Whether `null` is preserved.
- Whether unassigned fields are omitted.
- Whether dates/times preserve offsets and units.
- Whether large numbers are rounded on the client.

Some languages have `undefined`, which has no JSON literal. During serialization, properties with `undefined` may be dropped from objects, while behavior inside arrays may differ. If the application relies on specific serializer behavior, inspect actual payloads at the API boundary.

### 10.2. API and Schema

A schema may specify:

- Which fields are required.
- Which types are accepted.
- Which fields are nullable.
- Min/max ranges.
- String lengths.
- Min/max item counts.
- Nested structures and whether additional properties are allowed.

Tests should verify both valid inputs and error responses. When a payload has wrong types, the system should return structured errors without leaking internal exceptions or half-updated state.

### 10.3. Database

Database constraints can differ from API validation. Examples:

- Nullable vs. `NOT NULL` columns.
- Integer types with specific ranges.
- Decimals with precision and scale.
- `varchar` lengths.
- Unique constraints.
- Default values.
- Foreign key relationships.

An API might accept an empty string that the database rejects; or the API rejects `null`, yet a migration defined a default causing the stored value to differ from expectations. Inspect stored results via authorized access or read APIs rather than relying solely on success messages.

### 10.4. Imports, Exports, and Message Queues

CSV files, Excel sheets, or messages can convert `null`, empty strings, `0`, and dates/times by their own conventions. A blank cell in a file might be interpreted as `null`, empty string, or missing. Testing must establish import/export rules and verify round-trips when data fidelity is required.

## 11. End-to-End Example: User Profile Update

Suppose a profile update API has these fields:

- `displayName`: required string, 2 to 40 characters after normalization.
- `age`: integer from 18 to 120.
- `receiveNotifications`: boolean.
- `secondaryPhone`: can be omitted to leave unchanged; `null` clears it; if a string is sent, it must be a valid phone number.

Cases to distinguish:

| Test ID | Input | Expectation |
| --- | --- | --- |
| PROFILE-01 | `displayName` omitted on create | Reject because field is required |
| PROFILE-02 | `displayName = null` | Reject per contract |
| PROFILE-03 | `displayName = ""` | Reject because length is 0 |
| PROFILE-04 | `displayName` whitespace only | Reject after trimming |
| PROFILE-05 | `displayName` exactly 2 valid chars | Accept |
| PROFILE-06 | `displayName` 41 chars | Reject |
| PROFILE-07 | `age = 0` | Reject as outside business domain |
| PROFILE-08 | `age = 18` | Accept |
| PROFILE-09 | `age = 120` | Accept |
| PROFILE-10 | `age = 121` | Reject |
| PROFILE-11 | `receiveNotifications = false` | Store `false`, do not coerce to default `true` |
| PROFILE-12 | `receiveNotifications` omitted in PATCH | Preserve current state |
| PROFILE-13 | `secondaryPhone = null` | Clear secondary phone per rule |
| PROFILE-14 | `secondaryPhone` omitted in PATCH | Preserve current secondary phone |
| PROFILE-15 | `age = "18"` as string | Accept or reject per published schema |

### 11.1. Verify Post-Update State as Well

For `PROFILE-11`, do not check only that the response contains `false`. Read the profile back via an authorized API or UI to verify the persisted value is `false`. For `PROFILE-13`, verify the secondary phone was cleared. For `PROFILE-14`, verify the old number remains intact.

### 11.2. Verify Atomic Updates

If a request has a valid `displayName` and an invalid `age`, determine whether the API rejects the entire update or allows partial updates. If the contract requires atomicity, verify `displayName` did not change when `age` caused the request to fail.

## 12. Designing the Test Data Suite

### 12.1. Start from Semantics, Not Only Types

Two string fields can have different rules. User name may be required; notes may be optional; an identifier may forbid spaces; a description may allow an empty string. Do not reuse one generic dataset for every field merely because they share a type.

### 12.2. Combining Data Layers

For every critical field, consider:

1. Presence: missing or present.
2. Nullability: `null` or non-null.
3. Emptiness: empty, whitespace-only, or non-empty content.
4. Type: valid type or invalid type.
5. Range: in-range, below min, at min, at max, above max.
6. Extremes: large/small values near representation limits.
7. Relationships: compatibility with other fields.
8. Normalization: before and after trim, parse, convert, or normalize.

There is no need for a Cartesian product of every combination, as case counts grow rapidly. Select combinations likely to alter behavior or carry high consequences.

### 12.3. Using Partitions and Boundary Values

Equivalence partitioning groups values expected to be processed alike. BVA selects values near boundaries between groups. For example, with ages 18 to 120:

- Invalid partition below min: 17, 0, -1.
- Valid partition: 18 through 120.
- Invalid partition above max: 121 and higher.
- Boundary values: 17, 18, 19, 119, 120, 121.

Beyond boundary values, include `null`, missing, `"18"`, and decimal `18.5` if the schema might receive those forms.

### 12.4. Data Matrix

Data can be documented in a table for review:

| Field | Group | Value | Expected result | Risk |
| --- | --- | --- | --- | --- |
| `age` | Lower boundary | `18` | Accept | High |
| `age` | Below boundary | `17` | Reject | High |
| `age` | Wrong type | `"18"` | Per schema | Medium |
| `receiveNotifications` | Boolean `false` | `false` | Store `false` | High |
| `secondaryPhone` | Null | `null` | Clear secondary phone | High |
| `secondaryPhone` | Missing | Key omitted | Keep existing number | High |
| `displayName` | Whitespace-only | Three spaces | Reject after trim | Medium |

Risk levels represent the team's assessment of impact and likelihood; provide rationale rather than assigning labels arbitrarily.

## 13. Expected Results and Oracles for Special Data

A test has value only when the correct outcome is known. For special data, expected results must cover both responses and effects.

### 13.1. When Data Is Rejected

Verify:

- Appropriate error code or response status.
- Messages do not expose unnecessary internal details.
- Faulting field is identified if the contract supports it.
- No partial records or half-completed updates are created.
- Existing data is not unintentionally lost.
- The system continues processing subsequent requests.

### 13.2. When Data Is Accepted

Verify:

- Value after normalization.
- Data type as stored.
- Returned value.
- Behavior when read back.
- Impact on dependent calculations or rules.

### 13.3. Avoid Self-Referential Oracles

Do not use the exact conversion function under test to compute the expected result. For example, when testing number parsing, derive the expected result from a pre-verified standard value or an independent reference tool. If both code and test share a buggy helper, tests can pass falsely.

## 14. Preparing Safe Fixtures and Environments

### 14.1. Reproducible Fixtures

A fixture should specify:

- Initial data.
- Relationships between records.
- Accounts and roles.
- Configuration and versions.
- Required `null`, missing, or default values.
- Reset and cleanup steps.

For stateful data, create fresh fixtures per case or provide explicit reset mechanisms. Avoid order dependencies.

### 14.2. Data Isolation

When tests run in parallel, do not let them mutate the same account or record if doing so affects results. Use unique IDs, test transactions, namespaces, or appropriate isolation mechanisms.

### 14.3. Sensitive Data

Do not use real passwords, tokens, identity document numbers, payment data, or personal information without proper basis and authorization. Prefer synthetic or anonymized data. Logs and screenshot evidence should mask unnecessary information.

### 14.4. Environments Close to the Real Contract

Data types and limits can differ across client, API gateway, service, and database. Test at integration boundaries to catch implicit casting, truncation, or conversion. Record versions, configs, and schemas so results remain explainable.

## 15. Common Defects with Special Values and Data Types

| Defect | Symptom | Test Technique to Detect |
| --- | --- | --- |
| `null` treated as empty string | API clears or retains data wrongly | Send missing, `null`, and empty separately |
| `false` treated as missing | Cannot turn off an option | Send `false` and read state back |
| `0` treated as absent | Wrong counters or balances | Test `0` alongside missing |
| Implicit coercion | `"12"` processed as `12` despite contract ban | Send valid type and wrong type |
| Numeric overflow | Values wrap or corrupt after calculation | Test type min/max and out-of-range |
| Precision loss | IDs or money amounts alter across JSON | Test large numbers and round-trips |
| Wrong rounding | Totals off by one minor unit | Test midpoint rounding values |
| String truncation | Stored data shorter than input | Test lengths near limits and read back |
| Incorrect Unicode counting | Valid names rejected or overlong strings accepted | Use precomposed, combining chars, and emojis |
| Wrong time units | Dates/times wildly skewed | Test seconds/milliseconds and offsets |
| `null` in SQL queries | Reports undercount or filter wrongly | Create `null` data and cross-check queries |
| Non-atomic partial update | One field changed despite rejected request | Send one valid field with one invalid field and read back |

## 16. Evaluating Data Coverage by Risk

Quality cannot be concluded from the sheer volume of data created. Inspect which semantic categories and data type boundaries have evidence.

### 16.1. Semantic Coverage

For optional fields, test missing, `null`, empty, and valid values. For booleans, test `true` and `false`. For numbers, test `0`, business domain ranges, type boundaries, and wrong types where possible. For lists, test missing, `null`, empty, single-element, boundary, and over-limit cases.

### 16.2. Type-Boundary Coverage

Track separately:

- Business min/max.
- Data type min/max.
- Precision/scale or length.
- Payload and structural size.
- Time resolution.
- Normalization and conversion rules.

### 16.3. Risk Prioritization

Prioritize data that can cause:

- Loss or overwriting of user data.
- Wrong money, balances, or transactions.
- Bypassed authorization or security states.
- Overflow, precision loss, or wrong reports.
- Data corruption across integrations/imports/exports.
- Resource exhaustion from extreme payloads or abnormal structures.

Explicitly document untested categories and why. Testing `null` on a single field does not justify claiming the entire API handles `null` properly across all fields.

## 17. Checklist Before Finalizing a Test Dataset

1. **Contract:** Are types, requiredness, and nullability defined?
2. **Semantics:** Are missing, `null`, empty, whitespace, zero, and `false` distinguished?
3. **Types:** Are both valid types and invalid types tested?
4. **Ranges:** Are in-range, out-of-range, and boundary values included?
5. **Extremes:** Are values near representation and storage limits included?
6. **Precision:** Are units, precision, scale, and rounding rules clear?
7. **Strings:** Are Unicode, trimming, length, and byte limits considered?
8. **Time:** Are timezones, resolution, and invalid dates covered?
9. **Structures:** Are empty arrays, empty objects, `null` elements, and large sizes considered?
10. **Integration:** Is data preserved intact across serialization, API, and database?
11. **Impact:** On rejection, does the system maintain consistent state?
12. **Repeatability:** Can fixtures be recreated, reset, and isolated?
13. **Safety:** Is sensitive data appropriately synthesized or masked?
14. **Risk:** Are unexecuted data groups and conclusion limits documented?

## 18. Self-Check Exercise

A notification configuration API has these hypothetical rules:

- Field `enabled` is a required boolean on creation.
- On partial update, if `enabled` is omitted, preserve the current state.
- `false` means the user turned off notifications.
- Field `quietHours` may be `null` to clear quiet hours; if present, it must be an object with valid `start` and `end`.
- Field `dailyLimit` is an integer from 0 to 100.

Design test data for these scenarios:

**Scenario A.** Create without sending `enabled`.

**Scenario B.** Update sending `enabled = false`.

**Scenario C.** Update without sending `enabled`.

**Scenario D.** `quietHours` as `null`, `{}`, and an object with valid `start`/`end`.

**Scenario E.** `dailyLimit` given `-1`, `0`, `1`, `100`, `101`, string `"10"`, and decimal `10.5`.

<details>
<summary>Suggested Answers</summary>

- **A:** Reject because field is required on creation; do not invent a default unless the contract specifies one.
- **B:** Accept and persist `false`. Read the configuration back to verify the value is not treated as missing.
- **C:** Preserve current state during partial update. Compare before and after data.
- **D:** `null` must clear quiet hours; `{}` must be handled per `start`/`end` requiredness rules; a valid object must be stored properly. Also test individual missing fields and out-of-order `start`/`end` if governed by contract.
- **E:** `-1` and `101` are rejected; `0`, `1`, and `100` are accepted; string `"10"` and float `10.5` are accepted or rejected per the published integer schema. Do not assume coercion if the contract forbids it.

</details>

## Key Takeaways

Missing data, `null`, empty strings, whitespace, zero, `false`, and empty structures are distinct cases that can trigger different business behaviors. Establish the data contract before creating tests, inspect both business domains and type representation limits, and trace data across serialization, API, service, and database layers. A valuable dataset needs an independent oracle, reproducible fixtures, post-operation state verification, and traceability to risks. Evaluate coverage by semantics and failure consequences rather than merely counting values tried.
