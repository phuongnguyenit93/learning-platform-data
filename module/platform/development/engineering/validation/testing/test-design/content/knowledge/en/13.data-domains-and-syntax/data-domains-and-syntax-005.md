# Syntactically Invalid Inputs vs. Syntactically Valid but Semantically Invalid Inputs

When a system receives data, it must determine whether the data is written in the right format, has the right structure and data types, and only then evaluate whether the values are valid according to domains and business rules. These steps are related, yet they answer different questions.

**Syntactically invalid inputs** fail to follow the representation or grammar required by the receiving interface. For example, a JSON string missing a quotation mark or a comma can prevent the parser from reading it. **Syntactically valid but semantically invalid inputs** can be parsed successfully, yet their values or relationships between values are invalid. For example, the JSON `{"quantity": -3}` is syntactically valid JSON, yet a negative quantity may violate order rules.

Distinguishing these two groups helps design accurate tests, pinpoint the exact failing layer, and return appropriate feedback. Testing only whether data can be parsed allows the system to accept meaningless values. Grouping all errors into one bucket makes it hard for users and operations teams to tell whether they need to fix format, data types, or business rules.

After this lesson, learners will be able to:

- Distinguish encoding/representation errors, syntax errors, structure/type errors, and semantic errors.
- Identify data that is syntactically valid yet invalid by domain, rule, or context.
- Design targeted tests for each validation layer and for data flowing across multiple layers.
- Handle missing fields, null, empty values, wrong types, out-of-domain values, and cross-field contradictions.
- Verify error messages, data state, and absence of side effects.
- Maintain expected results and traceability from the data contract to test cases.

## 1. Syntax and Semantics Answer Two Different Questions

### 1.1. Syntax Is How Data Is Represented

Syntax is the set of rules defining how data must be written so a parser can recognize its structure. Syntax may specify:

- Which characters may appear and how they are encoded.
- Where brackets, separators, and quotation marks must be placed.
- How field names and values are structured.
- Ordering or nesting of components if required by the format.
- Which grammar a token, expression, or statement must follow.

For example, JSON requires property names and strings to be enclosed in double quotes, property pairs to be separated by commas, and objects to have balanced curly braces.

```json
{
  "name": "An",
  "quantity": 2
}
```

This is syntactically valid JSON. If a comma between the two properties is missing, a standard JSON parser reports a syntax error.

### 1.2. Semantics Is the Meaning and Validity of Data

Semantics describes what data means and whether it satisfies applicable rules. Data can be syntactically valid yet semantically invalid because:

- A value lies outside the allowed domain.
- A date does not exist on the calendar.
- A referenced identifier does not exist.
- Two fields contradict each other.
- The current state does not permit the requested action.
- The sender lacks permission to perform the action.
- A properly formatted value violates business policy.

Example:

```json
{
  "name": "An",
  "quantity": -3
}
```

The JSON above parses cleanly. However, if quantity must be a positive integer, `-3` is invalid under the business domain.

### 1.3. Quick Comparison Examples

| Input | Syntax | Semantics / Domain | Reason |
|---|---|---|---|
| `{"quantity": 2}` | Valid | Valid assuming positive quantity | Correct structure and allowed value |
| `{"quantity": -3}` | Valid | Invalid | Negative quantity |
| `{"quantity": 0}` | Valid | Invalid if minimum is 1 | Properly formatted yet out of domain |
| `{"quantity": }` | Invalid | Cannot be evaluated yet | Missing value after colon |
| `{"quantity": 2` | Invalid | Cannot be evaluated yet | Missing closing brace |
| `{"quantity": "two"}` | Valid JSON syntax | Wrong type per contract if integer required | JSON allows strings, but schema requires a number |

Key takeaway: a syntax parser generally verifies only that data conforms to format grammar. It cannot know on its own whether negative quantities are permitted in the business or whether a delivery date precedes an order date.

## 2. Distinguishing Input Validation Layers

In production systems, input validation typically spans multiple layers. Names vary across technologies, yet separating responsibilities helps locate the root cause of defects.

### 2.1. Layer 1: Encoding and Transport

Before parsing syntax, the system must receive bytes and interpret them according to the agreed encoding, protocol, and content type.

Example failures:

- Bytes invalid under the declared encoding.
- `Content-Type` header mismatched with the sent payload.
- Body truncated mid-stream due to a dropped connection.
- Payload exceeding transport size limits.
- Content decompressed or decrypted incorrectly.

These are not necessarily JSON or XML grammar errors. If bytes cannot be decoded into text under the required encoding, the parser does not yet have valid text input to analyze.

### 2.2. Layer 2: Syntax and Grammar

The parser checks whether the character sequence or tokens conform to the format's grammar.

Examples:

- JSON missing a comma or closing brace.
- XML with an opening tag lacking a matching closing tag.
- CSV with malformed quoting under the supported dialect.
- Date-time expression not matching the format required by the API.
- Query or expression violating language grammar.

If the parser cannot construct a data structure, downstream domain and rule checks should not execute on an undefined structure.

### 2.3. Layer 3: Structure and Data Types

After parsing, the system checks whether the structure matches the contract: whether required fields appear, whether data types match, whether unknown fields are permitted, and whether arrays have the right element shapes.

For example, the following JSON is syntactically valid yet has the wrong type per schema:

```json
{
  "quantity": "2"
}
```

If the contract requires `quantity` to be an integer, the string `"2"` has the wrong type. The system may reject it or coerce the type if the contract explicitly specifies coercion. Do not implicitly convert types merely because a string looks numeric.

### 2.4. Layer 4: Semantics, Value Domains, and Business Rules

At this layer, data is readable and structurally sound, yet its meaning must be checked:

- Quantity must be greater than 0.
- End date must not precede start date.
- Product ID must exist and still be available for sale.
- Total amount must match line item details.
- A status allows only certain actions.
- An account cannot withdraw beyond its balance or limit.

This is where input data is evaluated alongside current state, reference data, and business rules.

### 2.5. Layer 5: Context, Permissions, and Consistency

A request may be syntactically valid, properly typed, and within domain limits yet still disallowed in the current context.

Examples:

- Order is in `SHIPPED` status, yet the user requests to edit the shipping address.
- Discount code is active, yet its usage limit has been exhausted.
- User submits an existing account ID that they lack permission to access.
- Two concurrent requests attempt to redeem the same single-use code.

These cases typically require checking state, existing records, access control, or concurrency. Do not label all of them "syntax errors"; the input may be completely valid in representation.

### 2.6. Summary Table of Layers

| Layer | Question | Example Failure | How to Test |
|---|---|---|---|
| Transport / encoding | Can bytes be received and decoded? | Wrong encoding, truncated body | Verify protocol, encoding, and integrity |
| Syntax | Does data follow grammar? | JSON missing comma | Parser or grammar validator |
| Structure / type | Do fields and types match contract? | `quantity` is a string instead of integer | Schema / type validation |
| Semantics / domain | Is data meaningful and within domain? | Negative quantity, non-existent date | Domain rules, calendar, and oracle |
| Context / business | Is the value allowed in current state? | Modifying a shipped order | State, permission, and current-data checks |

These layers are not always implemented as five separate modules. They serve as an analytical model for test design and defect isolation.

## 3. Date Example: Matching a Pattern Does Not Guarantee a Valid Date

Dates illustrate the difference between syntax and semantics clearly.

Suppose an API requires dates in `YYYY-MM-DD` format using the Gregorian calendar.

| Value | Matches Character Pattern? | Does Date Exist? | Conclusion |
|---|---|---|---|
| `2025-02-28` | Yes | Yes | Valid |
| `2025-02-30` | Yes | No | Syntactically well-formed yet invalid calendar semantics |
| `2024-02-29` | Yes | Yes | Valid because of leap year |
| `2025-2-8` | No if two-digit month/day required | Interpretable | Format violation per contract |
| `2025/02/28` | No | Interpretable under another format | Invalid format if API accepts only hyphens |
| `2025-13-01` | Yes | No | Month outside calendar domain |
| `2025-00-10` | Yes | No | Month 0 does not exist |

A regular expression can verify the shape `4 digits - 2 digits - 2 digits`, yet it cannot verify that the date exists. A strict date parser or calendar library is needed. Some libraries automatically roll over out-of-range days into the next month; if the contract requires rejecting non-existent dates, test specifically for that behavior.

### 3.1. Sample Test Cases for Dates

| ID | Input | Target Layer | Expected Result |
|---|---|---|---|
| TC-DATE-001 | `2025-02-28` | Syntax and calendar | Accept |
| TC-DATE-002 | `2025-02-30` | Calendar semantics | Reject; do not roll over into March |
| TC-DATE-003 | `2024-02-29` | Leap year | Accept |
| TC-DATE-004 | `2025-2-8` | Format | Reject if zero-padding is required |
| TC-DATE-005 | `2025-13-01` | Month domain | Reject |
| TC-DATE-006 | `2025-01-01` to `2024-12-31` | Cross-field relationship | Reject because end date precedes start date |

TC-DATE-006 demonstrates that both dates can be individually valid while their combination violates the interval rule.

## 4. JSON Example: Parsing Succeeds Yet Data Is Still Invalid

Suppose an order creation API accepts JSON with these rules:

- `productId`: non-empty string referencing an active product.
- `quantity`: integer from 1 to 99.
- `deliveryDate`: existing calendar date in `YYYY-MM-DD` format.
- `items`: at least one line item.

### 4.1. Invalid JSON Syntax

```json
{
  "productId": "P-100"
  "quantity": 2
}
```

Missing comma between two properties. The parser cannot construct a valid JSON object. This is a syntax error.

### 4.2. Valid Syntax, Wrong Type

```json
{
  "productId": "P-100",
  "quantity": "two"
}
```

Valid JSON, yet `quantity` is a string when the contract requires an integer. This is a structure/type error, not a JSON syntax error.

### 4.3. Valid Syntax and Type, Wrong Domain

```json
{
  "productId": "P-100",
  "quantity": -2,
  "deliveryDate": "2025-03-15",
  "items": ["P-100"]
}
```

Fields parse cleanly and match types, yet `quantity=-2` falls outside the valid domain. This is a semantic/domain error.

### 4.4. Valid Syntax and Domain, Wrong Context

```json
{
  "productId": "P-100",
  "quantity": 2,
  "deliveryDate": "2025-03-15",
  "items": ["P-100"]
}
```

Suppose all values are valid, yet product `P-100` has been discontinued. The data remains syntactically and type-valid; the request is rejected due to business rules/context.

## 5. Common Forms of Semantic Errors

### 5.1. Out-of-Range Values

A value has the right type yet lies outside the permitted range.

Examples:

- Age as integer `-1`.
- Quantity `0` when minimum is 1.
- Percentage `125` when valid domain is 0 to 100.
- Temperature entered as a valid number outside device operating limits.

Suitable techniques include equivalence partitioning and boundary value analysis. Test values at, just inside, and just outside each boundary.

### 5.2. In-Range Values That Are Invalid in a Specialized Domain

A string may match a general pattern yet be invalid within a specific domain.

Examples:

- `2025-02-30` has ISO date shape yet does not exist.
- `29:75` matches two-digit pairs, yet minute 75 is invalid in hour-minute format.
- A postal code has the right digit count yet does not exist in the applicable directory.
- An account number has the right length yet fails standard checksum verification.

Do not rely solely on a simple regex as proof of validity when the domain carries deeper rules.

### 5.3. Cross-Field Contradictions

Individual fields may be valid while their combination is invalid.

Examples:

- `startDate` is after `endDate`.
- `currency` is VND, yet `amountScale` specifies incompatible decimal rules.
- `country=VN`, yet `regionCode` belongs to another country.
- `paymentStatus=PAID` with no matching successful payment transaction.
- `minValue` is greater than `maxValue`.

This is why cross-field relationship tests are necessary rather than testing fields in isolation alone.

### 5.4. Non-Existent or Inactive References

An ID may have the right type and pattern yet fail to reference a valid entity.

Examples:

- `customerId` has UUID format yet does not exist.
- `productId` exists yet is discontinued.
- `couponCode` exists yet is expired or exhausted.
- `accountId` exists yet does not belong to the requester.

These cases require testing reference data, timing, and permissions. Since outcomes depend on system state, tests must set up deterministic initial data.

### 5.5. Action Disallowed in Current State

A structurally and data-valid request can still be rejected because the current state forbids the action.

Examples:

- Canceling a delivered order.
- Resubmitting an already-used confirmation code.
- Withdrawing funds from a locked account.
- Editing a record that is already approved and closed.

This is context and state-transition testing. Verify current state, event, guard conditions, and state after rejection.

## 6. Commonly Confused Values

The values `missing`, `null`, empty string, `0`, and default values are not synonymous. The contract must define each one's specific meaning.

| Case | JSON Example | Possible Meaning |
|---|---|---|
| Missing field | `{}` | Sender did not supply the property |
| Null | `{"note": null}` | Property is present with no value |
| Empty string | `{"note": ""}` | String of length 0 is present |
| Whitespace-only | `{"note": "   "}` | Non-empty string that may be treated as blank after trim |
| Zero | `{"quantity": 0}` | Syntactically valid number, possibly invalid under business rules |
| Boolean false | `{"enabled": false}` | Boolean false value, not a missing field |
| Empty array | `{"items": []}` | Array present with zero elements |

If an API automatically collapses all these cases into one value, it can erase distinctions the caller intended to convey. Tests should cover each case per contract.

### 6.1. Default Rules and Optional Fields

When a field is optional, clarify which default applies when the field is absent. Is `null` treated as missing? Is an empty string accepted? Does omitting a field keep its previous value during updates?

Example profile update API:

- Omit `displayName`: retain current name.
- Send `displayName: null`: clear name if contract allows.
- Send `displayName: ""`: reject if name cannot be empty.

These are distinct rules and require separate tests.

## 7. Testing Syntax and Semantics Layer by Layer

### 7.1. Syntax Test Suite

For each input format, create cases for:

- Minimal valid structure.
- Missing delimiters, brackets, or closing tokens.
- Unbalanced quotation marks.
- Invalid tokens or disallowed characters.
- Truncated data.
- Wrong encoding or undecodable characters.
- Syntactically valid body with mismatched MIME or content type.

Expected result is rejection by the parser or ingestion layer per contract, creating no business data or side effects.

### 7.2. Structure and Type Test Suite

For schemas:

- Missing required fields.
- Wrong field types.
- Arrays containing wrong-type elements.
- Nested objects missing required fields.
- Unknown fields if the contract forbids extra properties.
- Enum values outside the allowed list.
- Integer vs. decimal mismatches when distinguished by the contract.

Do not coerce types implicitly unless permitted by the contract. For instance, string `"2"` and number `2` are distinct representations in JSON.

### 7.3. Semantics and Domain Test Suite

- Values below, at, and above boundaries.
- Non-existent calendar dates.
- IDs with no referenced entity.
- Contradictory field pairs.
- Totals or calculations inconsistent with line details.
- Type-valid values violating policy.

### 7.4. Context and State Test Suite

- Action when the entity is in an allowed state.
- Same action when the entity is in a disallowed state.
- Authorized vs. unauthorized users.
- Reference data changing between creation and processing.
- Two concurrent requests competing for the same resource or single-use code.

### 7.5. End-to-End Cross-Layer Tests

Unit tests may verify a validator yet fail to prove that the API gateway, data mapper, and database enforce the same rules. Run integration tests on high-risk paths:

```text
Bytes / HTTP request
    -> decode and validate content type
    -> parse syntax
    -> validate schema and types
    -> validate domain and business rules
    -> validate state, permissions, and references
    -> execute action and persist data
```

At each step, record which layer rejects the request and ensure downstream layers perform no actions once input has failed.

## 8. Designing Test Cases and Expected Results

Each test case should state its target validation layer. If one input contains multiple simultaneous errors, the system may report only the first error encountered in processing order. To test a specific rule, keep all other conditions valid so the target error is not masked.

### 8.1. Layered Test Case Examples

Suppose an API accepts `quantity` as an integer from 1 to 99.

| ID | Input | Target Layer | Expected Result |
|---|---|---|---|
| TC-QTY-001 | `{"quantity": 2}` | Parse + type + domain | Accept |
| TC-QTY-002 | `{"quantity": }` | JSON syntax | Reject at parse; do not invoke business logic |
| TC-QTY-003 | `{"quantity": "2"}` | Type / schema | Reject type error if no coercion rule exists |
| TC-QTY-004 | `{"quantity": 0}` | Domain | Reject for being below minimum |
| TC-QTY-005 | `{"quantity": -1}` | Domain | Reject for negative quantity |
| TC-QTY-006 | `{"quantity": 99}` | Upper boundary | Accept |
| TC-QTY-007 | `{"quantity": 100}` | Upper boundary | Reject for exceeding limit |
| TC-QTY-008 | `{}` | Required field | Reject for missing `quantity` |
| TC-QTY-009 | `{"quantity": null}` | Null / schema | Reject if field does not allow null |

### 8.2. Cross-Field Relationship Test Examples

Suppose a scheduling API requires `startDate` and `endDate` to be valid dates, and `endDate` cannot precede `startDate`.

| ID | `startDate` | `endDate` | Expected Result |
|---|---|---|---|
| TC-RANGE-001 | `2025-04-10` | `2025-04-12` | Accept |
| TC-RANGE-002 | `2025-04-10` | `2025-04-10` | Accept if same-day interval is allowed |
| TC-RANGE-003 | `2025-04-12` | `2025-04-10` | Reject for invalid date ordering |
| TC-RANGE-004 | `2025-02-30` | `2025-03-02` | Reject non-existent date before evaluating interval relationship |

TC-RANGE-004 must determine error precedence per contract: the system may report the invalid start date first or return an error list. Critically, it must not accept the date range merely because both strings have the right shape.

### 8.3. Expected Results Must Cover Side Effects

For invalid inputs, do not check only HTTP 400 or an error message. Verify:

- No invalid order or record is created.
- No funds are deducted, inventory reserved, or state altered.
- No success business event is emitted.
- No unintentionally normalized or truncated data is written.
- The response identifies the failing field/layer clearly enough for the caller to fix the data.
- No stack traces, internal details, or sensitive data are leaked.

For valid inputs, verify that persisted data is accurate without unintended type changes, precision loss, or off-contract normalization.

## 9. Validation Order and Error Reporting

A request may contain multiple errors. The system must define which error is detected first or whether multiple errors are returned together.

### 9.1. Typical Processing Order

An illustrative order:

1. Validate protocol, content type, and body size limit.
2. Decode content.
3. Parse syntax.
4. Validate structure and data types.
5. Validate value domains and cross-field relationships.
6. Validate state, permissions, and reference data.
7. Execute action and persist data.

Actual order depends on architecture and contract. Some systems validate authorization before returning detailed field errors to prevent information disclosure. Confirm allowed behavior instead of imposing a rigid order on every application.

### 9.2. Fail Fast vs. Collect Errors

Two common approaches:

- **Fail fast:** Stop at the first error. Simple and appropriate when parsing cannot continue.
- **Collect errors:** Gather multiple independent errors and return them together. Useful for forms, though cascading misleading errors should be avoided.

If a syntax error prevents parsing the structure, the system generally cannot reliably collect semantic errors for inner fields. Conversely, once JSON parses cleanly, the validator can return multiple field errors at once.

### 9.3. Useful Error Structure

An error response may contain:

- Stable error code.
- Field path or character position if determinable.
- Error category: syntax, type, domain, or context.
- Brief description and remediation hint.
- Correlation ID for log lookup when needed.

Do not return internal details such as stack traces, queries, server paths, or configuration secrets. Error responses must be helpful to callers without exposing non-public data.

## 10. Data Normalization and Risk of Changing Meaning

Some systems normalize data before or after validation: trimming whitespace, changing case, normalizing Unicode, converting time zones, or formatting numbers. This can be useful when specified by the contract.

### 10.1. Validate Before or After Normalization?

Ordering can change outcomes. For example, the name `" An "` is 4 characters long before trimming and 2 characters after trimming. If a length limit applies to the normalized value, validate after the corresponding normalization step. When whitespace carries meaning, trimming can corrupt data.

Clarify:

- Which normalizations are applied.
- Where in the pipeline normalization occurs.
- Whether expected results apply to raw or normalized values.
- Whether raw values must be retained for auditing.
- Whether two different representations are treated as equivalent.

### 10.2. Unicode and Equivalent Characters

Visually identical characters can have multiple Unicode representations. For instance, an accented character can be a precomposed code point or a base letter plus combining mark. If the system uses Unicode normalization, tests must verify that equivalent forms follow policy without data loss.

Do not use normalization to erase meaningful differences. For passwords, digital signatures, or identifier tokens, arbitrary normalization can alter values and break security or compatibility.

### 10.3. Number and Date-Time Conversions

Strings like `"1,25"`, `"1.25"`, or `"1 000"` can be interpreted differently by locale. Date `03/04/2025` could mean April 3 or March 4. If an API specifies a canonical format, do not guess based on server locale.

Tests must verify published formats, separator handling, time zones, and ambiguous values. Never silently convert an ambiguous input into another value unless explicitly permitted by the contract.

## 11. Syntax Edge Cases and Ambiguities

### 11.1. Duplicate Keys

A JSON object can syntactically contain two properties with the same name:

```json
{
  "role": "user",
  "role": "admin"
}
```

Parsers or libraries may handle duplicate keys differently—keeping the first value, keeping the last value, or rejecting. If the contract requires unique field names, test and reject duplicate keys consistently rather than relying on implicit parser behavior.

### 11.2. Unknown or Undeclared Fields

The following JSON is syntactically valid:

```json
{
  "quantity": 2,
  "admin": true
}
```

If the schema forbids unknown properties, `admin` must be rejected. If the schema allows extensibility, the field may be ignored or stored per contract. This is a schema rule, not a syntax error.

### 11.3. Numbers and Numeric Representations

In JSON, `1`, `1.0`, and `1e0` are all valid numeric literals, yet a contract may require integers and define how decimals are handled. The string `"1"` is a string type, whereas `01` is not valid JSON number syntax.

Tests should distinguish numeric syntax, type/schema, and domain rules. If an API requires an integer, do not assume `1.0` counts as an integer solely because its mathematical value equals 1; follow the data type contract.

## 12. Safety When Handling Invalid Inputs

Input validation is not merely about friendly error messages. It prevents malformed data from propagating deeper into the system and causing unintended impact.

Testing principles:

- Do not execute business logic if parsing or validation fails.
- Do not persist partial data when transactions require atomicity.
- Do not rely solely on UI checks; APIs and trust boundaries must revalidate.
- Do not pass unvalidated data unsafely into queries or system commands.
- Bound payload size, nesting depth, and element counts to prevent resource exhaustion.
- Return structured errors without leaking internal details.
- Log enough for investigation while avoiding unnecessary storage of passwords, tokens, or sensitive data.

Malformed input may arrive intentionally or from integration defects. The system must handle it gracefully without crashing, hanging, or leaving partial state.

## 13. Test Design Checklist

Before finalizing a test suite, review:

- Are input formats and encodings specified?
- Are malformed syntax and truncated payloads tested?
- Are structure, required fields, and data types tested?
- Are missing, null, empty, whitespace, `0`, and `false` distinguished?
- Are type-valid yet out-of-domain values tested?
- Are non-existent dates, invalid references, and cross-field relationships tested?
- Are state and permissions in the current context tested?
- Are validation order and multi-error reporting rules defined?
- Are normalization and data conversion tested against the contract?
- When inputs are rejected, is the absence of side effects verified?
- Are end-to-end tests covering gateway, parser, validator, service, and storage?
- Are expected results linked to rule sources and traceable?

## 14. Knowledge Check

1. Why is `{"quantity": -3}` not a JSON syntax error yet still potentially rejected?
2. At which validation layer does `{"quantity": "2"}` differ from `{"quantity": 2}` if the contract requires an integer?
3. Why can `2025-02-30` pass a regex check yet still require rejection?
4. Should a missing field, a `null` field, and an empty string be treated as the same case?
5. A request has individually valid `startDate` and `endDate`, yet end date is earlier than start date. Which layer does this error belong to?
6. If JSON is syntactically malformed, why shouldn't business validators keep running on the unparsed structure?

**Suggested Answers:**

1. The JSON parses cleanly; a negative quantity violates the business domain if quantity must be a positive integer.
2. Both are syntactically valid JSON, yet the first value is a string and the second is a number. Because the contract requires an integer, the string fails schema/type validation.
3. Regex validates only character shape; the Gregorian calendar has no February 30. Calendar semantic validation is needed.
4. No. They carry different meanings and must be handled per contract.
5. Semantic error caused by a cross-field relationship, not an individual syntax or type error.
6. Because the parser has not produced a reliable structure; the fields and relationships to check are undefined. Rejection must happen at the syntax layer first.

## 15. Takeaways for Syntax and Semantics Testing

- Syntax defines how data is represented; semantics determines whether data is meaningful and valid under rules.
- Data that parses cleanly is not guaranteed to have the right type, domain, or contextual validity.
- Separate transport/encoding, syntax, structure/type, domain/semantics, and state/permission checks.
- Test both individual fields and relationships across multiple fields.
- Distinguish missing, null, empty, whitespace, `0`, and `false`.
- Normalize or coerce types only when explicitly defined by the contract.
- For rejected inputs, verify no data is saved and no side effects occur.
- Design tests across layers to catch discrepancies between parser, validator, service, and database.
