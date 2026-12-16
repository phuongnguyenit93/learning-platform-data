# Designing Tests from Input Format, Structure, or Grammar

A system typically receives data through forms, APIs, import files, messages, or query languages. Data may contain the right value in the wrong written form; it may be syntactically valid yet missing required fields; or it may have the right structure yet violate business rules. Testing only a few valid examples makes it easy for a team to miss bugs in parsing, data type handling, value domain validation, or input misinterpretation.

Designing tests from format, structure, and grammar helps systematically verify which inputs the product accepts or rejects. This approach is especially useful for JSON/XML APIs, CSV files, multi-field forms, search filters, configuration expressions, and data exchange protocols.

Within **VALIDATION_TESTING_TEST_DESIGN**, each test must link a specific input to its corresponding rule and expected result. This article distinguishes data domains from syntax, describes the layers of input validation, and walks through creating tests from a schema or grammar, including valid, invalid, and boundary cases.

## 1. Distinguishing Data Domain, Syntax, and Structure

These concepts are related but answer different questions:

| Concept | Question | Example |
|---|---|---|
| Data domain | Which values are allowed? | Quantity is a positive integer; status is one of `DRAFT`, `SUBMITTED`, `APPROVED` |
| Syntax | How must values be written and arranged? | Dates follow `YYYY-MM-DD`; strings must be enclosed in quotes; commas separate CSV fields |
| Structure / schema | Which components must be present, what are their types, and how are they nested? | JSON has `customerId`, `items` is an array, and each item has `sku` and `quantity` |
| Semantics | Is the data meaningful and consistent in the business context? | End date is not before start date; total amount matches the line items |

For example, the string `"2026-02-31"` may match the `YYYY-MM-DD` pattern yet not represent a valid calendar date. A JSON payload may parse cleanly yet lack `customerId`. An object with all required fields and types may still contain `quantity = -2`, violating the data domain. Therefore, it is essential to define clearly what the system validates at each layer.

### 1.1. Example of the Same Input Across Multiple Layers

Suppose an API receives an order creation request:

```json
{
  "customerId": "CUS-1042",
  "currency": "VND",
  "items": [
    { "sku": "SKU-01", "quantity": 2 }
  ]
}
```

This input can be examined through several questions:

- **Format:** Is the body valid JSON and encoded in a supported encoding?
- **Structure:** Is the root an object; do `customerId`, `currency`, and `items` have the right types; does `items` contain properly structured objects?
- **Data domain:** Is `quantity` a positive integer; is `currency` in the supported list?
- **Semantics:** Does the SKU exist and is it available for sale; can the customer purchase this item; is the quantity within available inventory?
- **Business rules:** Does the account have permission to create orders; does the order meet minimum requirements or limits?

These layers may be implemented across different components. When designing tests, identify the input contract and published outputs at each layer, and avoid assuming that every error must return the same code or message.

## 2. Input Processing Layers

A common pipeline can consist of the following steps. The actual order depends on the architecture, but separating layers helps pinpoint the source of errors and the expected result.

1. **Ingestion and decoding:** Validate size, encoding, content type, and readability of the payload.
2. **Lexical analysis:** Identify tokens, characters, delimiters, numbers, strings, and keywords.
3. **Parsing:** Verify whether the tokens conform to the grammar or format.
4. **Structural validation:** Check required fields, types, cardinality, nesting structure, and schema rules.
5. **Domain and semantic validation:** Check values, cross-field relationships, references, and business conditions.
6. **Execution or transformation:** Normalize, persist, compute, or forward data to another system according to the contract.

Not every system separates lexical analysis and parsing in source code, yet this classification is useful for test design. A single test may traverse multiple layers, but the expected result must specify which layer is responsible for rejecting the input and how the system must surface the outcome.

### 2.1. Distinguishing Syntax Errors and Semantic Errors

| Input | Syntax / Structure | Domain / Semantics | Illustrative Expected Result |
|---|---|---|---|
| `{"quantity": 2}` | Valid JSON, valid object | Valid quantity | Accept if other conditions are satisfied |
| `{"quantity": }` | Malformed JSON syntax | Domain check not reached | Reject with JSON parse error |
| `{"quantity": "two"}` | Valid JSON, wrong field type if schema requires integer | Wrong domain type | Reject with data type error |
| `{"quantity": -2}` | Valid JSON, valid structure and numeric type | Violates positive quantity domain | Reject with value domain error |
| `{"quantity": 2, "sku": "UNKNOWN"}` | Valid syntax and structure | Non-existent SKU reference | Reject with business or reference error |

Specific error messages and error codes must follow the API contract. The table above describes error categories rather than imposing a single response format across all products.

## 3. Defining the Value Domain for Each Field

For every field, document its data type, valid domain, default value, requiredness, limits, and relationships with other fields. A domain description should be specific enough for testers to select representative values and boundary values.

| Attribute to Define | Question | Example |
|---|---|---|
| Type | String, integer, decimal, boolean, date, or enum? | `quantity` is an integer |
| Requiredness | Can the field be omitted, sent as `null`, or sent as an empty string? | `customerId` is required and does not accept null |
| Value range | Minimum/maximum value or allowed set of values? | `quantity` from 1 to 100 |
| Length | Does a string have a character or byte limit? | `sku` at most 32 characters |
| Format | Is there a pattern or representation standard? | Customer code starts with `CUS-` followed by digits |
| Uniqueness | Can duplicates appear across records or within one request? | Each SKU appears on only one line after merging |
| Relationships | How does this field depend on other fields? | `endDate` is not before `startDate` |
| Normalization | Is trimming, case folding, or Unicode normalization applied? | Identifiers are compared case-insensitively per contract |

Do not conflate omitting a field, sending `null`, sending an empty string, and sending a whitespace-only string if the system handles them differently. Similarly, the number `0`, the string `"0"`, and `false` are distinct types in JSON; do not treat them as equivalent unless the contract specifies coercion.

### 3.1. Partitioning the Domain and Selecting Representative Values

Suppose `quantity` must be an integer from 1 to 100. Initial partitions can be:

| Partition | Values | Objective |
|---|---|---|
| Below domain | Integers less than 1 | Verify rejection of values that are too small |
| Valid | Integers from 1 to 100 | Verify normal processing |
| Above domain | Integers greater than 100 | Verify rejection of values that are too large |
| Wrong type | String, float, boolean, object, or array | Verify type constraints |
| Missing / empty | Omitted field, null, or empty value per contract | Verify requiredness and emptiness rules |

Partitions should be subdivided further if behavior differs. For example, `null` may mean "unspecified", whereas omitting a field may mean "use default". Test them separately when the specification distinguishes the two cases.

## 4. Designing Tests from Format and Structure

A schema or format specification is a strong source for systematically generating tests. For every structure, test valid cases, missing components, wrong types, extra components, and invalid nesting.

### 4.1. Required, Optional, and Nullable Fields

For each field, answer three separate questions:

- Must it be present?
- If present, may it take the value `null`?
- If it has a value, is an empty value valid?

For example, `middleName` may be optional yet reject `null`; `deliveryNote` may be absent, null, or an empty string; `customerId` may be required and reject all three (missing, null, and empty). A test table should explicitly represent each form instead of having a single "missing data" case.

### 4.2. Data Types and Type Coercion

Test both valid and invalid types across the UI and API. Notable cases include:

- Integer vs. decimal: are `2` and `2.0` treated as the same valid type?
- Number vs. numeric string: are `2` and `"2"` automatically converted?
- Boolean vs. string: are `true` and `"true"` distinguished?
- Single-element array vs. scalar value: is `["A"]` accepted where a string is required?
- Empty object vs. null: how do `{}` and `null` behave?
- Large numbers exceeding the parser's or storage type's representation limits.

Do not assume the system performs automatic type coercion. If coercion is supported, explicitly test the converted value, unconvertible inputs, and how lossy conversions are handled.

### 4.3. Extra Fields and Duplicate Fields

For a schema with a defined field list, clarify how the system handles undeclared fields: reject, ignore, or preserve them. For formats that allow duplicate keys or where parsers interpret them differently, establish a clear policy. For example, a JSON object with two identical keys may be handled differently by different libraries; the API should define whether to reject or how to resolve them to avoid inconsistent results across components.

For CSV, test column counts per row, duplicate headers, unknown columns, and rows with too few or too many columns. For XML, test undeclared elements, namespaces, element ordering if required by the schema, and required attributes.

## 5. Designing Tests from Input Grammar

A grammar describes how tokens combine into valid expressions or structures. It is commonly used for search filters, configuration languages, calculation expressions, commands, queries, or formats with nested syntax.

A grammar can be written in BNF or EBNF. For example, a simple filter for an order list:

```text
filter      = condition, { whitespace, logicalOp, whitespace, condition } ;
condition   = field, whitespace, operator, whitespace, value ;
field       = "status" | "createdAt" | "total" ;
logicalOp   = "AND" | "OR" ;
operator    = "=" | "!=" | ">" | ">=" | "<" | "<=" ;
value       = quotedString | number | date ;
quotedString = "\"", { character }, "\"" ;
number      = digit, { digit }, [ ".", digit, { digit } ] ;
date        = digit, digit, digit, digit, "-", digit, digit, "-", digit, digit ;
```

The grammar above describes only basic syntactic form. It does not state that `total` can only be compared with numbers, that `createdAt` must use an appropriate operator, or that `status` accepts only specific enum values. Those conditions belong to semantic and domain validation.

### 5.1. Generating Tests from Grammar Rules

For each production or rule, create at least one valid case demonstrating that rule. If a rule has alternatives, test each branch. If it has repetition, test the minimum count, one element, and multiple elements. If it has recursion or nesting, test representative depths and supported limits.

Example using the grammar above:

| Rule | Sample Input | Objective |
|---|---|---|
| `condition` with field `status` | `status = "APPROVED"` | Verify field and quoted string |
| `condition` with field `total` | `total >= 1000` | Verify operator and number |
| `condition` with field `createdAt` | `createdAt >= 2026-01-01` | Verify formatted date |
| `filter` with one condition | `status = "DRAFT"` | Verify minimal case |
| `filter` with multiple conditions | `status = "PAID" AND total > 0` | Verify repetition rule and logical operator |
| `logicalOp` OR branch | `status = "PAID" OR total >= 1000` | Verify alternative branch |

Covering grammar rules does not replace domain and semantic checks. For instance, `total = "abc"` may be syntactically valid if the grammar allows strings, yet invalid under the type rules of the `total` field.

### 5.2. Creating Invalid Tests via Mutation

Starting from valid inputs, create intentional invalid mutations to verify that the parser rejects them properly without corrupting state:

- Omit a required token, such as `status =`.
- Swap token order, such as `= status "PAID"`.
- Use an operator outside the grammar, such as `status ~~ "PAID"`.
- Omit a closing quote or use an invalid escape sequence.
- Insert a logical operator at the beginning or end of an expression.
- Duplicate an operator or place two operators consecutively.
- Add unbalanced parentheses if the grammar supports grouping.
- Use an unknown token or a character outside the supported set.

For each mutation, specify where the parser must reject it, what information the error response must include, and whether the system preserves existing data. Avoid tests that only assert "an error occurred" if the contract requires specific error codes, character positions, or messages.

### 5.3. Testing Nested Structures and Depth

With recursive grammars such as parenthesized expressions, nested JSON objects/arrays, or XML child elements, the number of possible structures grows rapidly. Select representative depths: unnested, single-level nesting, valid multi-level nesting, at the depth limit, and exceeding the depth limit.

Also test structurally valid nesting that is semantically invalid, such as a syntactically valid child object referencing a non-existent ID. If size or depth limits exist to protect resources, the expected result must specify controlled rejection rather than hanging or running out of memory.

## 6. Examples Across Common Formats

### 6.1. JSON

For JSON, test syntax, encoding, object/array structure, value types, required fields, extra fields, null values, large numbers, escaped strings, and nesting depth. For example:

| Case | Example | Validation Layer |
|---|---|---|
| Valid JSON | `{"id":"A1","active":true}` | Syntax acceptance |
| Missing comma | `{"id":"A1" "active":true}` | Syntax rejection |
| Wrong type | `{"id":10,"active":true}` when `id` must be a string | Schema / type rejection |
| Missing required field | `{"active":true}` | Structure rejection |
| Out-of-domain value | `{"id":"A1","quantity":-1}` | Domain rejection |
| Escaped string | `{"note":"line1\nline2"}` | Proper JSON string decoding |

Test empty bodies, `null` at the root, an array at the root, and an object at the root separately if the API requires a specific root type. Do not confuse valid JSON with a valid request.

### 6.2. CSV

CSV looks simple but involves many rules for delimiters, quotes, line breaks, and encoding. Identify the dialect supported by the system: comma or semicolon, quoting rules, quote escaping, CRLF or LF, presence of a header, and BOM handling.

Cases to test include:

- Valid, missing, extra, or duplicate column names in the header row.
- Rows with the exact column count, too few columns, or too many columns.
- Fields containing commas inside quotes.
- Fields containing quotes escaped according to the dialect.
- Empty fields, whitespace, and blank lines.
- Unicode data, Vietnamese characters, and unsupported encodings.
- Final line of the file without a trailing newline character.
- Large files, overly long lines, or row counts exceeding limits.

For example, `"Nguyen, An",HCM,100` must be parsed into three fields if the dialect specifies that commas inside quotes belong to field content. If the parser splits it into four columns, the data has been misinterpreted even though the file remains readable text.

### 6.3. XML

For XML, separate well-formedness checking (valid XML syntax) from validation against an XSD or schema. Well-formed XML can still lack required elements, have wrong schema types, or violate business rules. Test namespaces, attributes, element ordering when specified, encoding, empty elements, and nested structures. If the system does not need to process DTDs or external entities, test the policy for rejecting or disabling those constructs according to security requirements.

### 6.4. Dates, Times, and Locale Formats

Date formats can be ambiguous, such as `03/04/2026` (April 3 or March 4). Prefer an unambiguous format such as ISO 8601 if the contract allows. Tests should distinguish:

- Well-formed and a real calendar date.
- Well-formed yet non-existent date, such as day 31 of a 30-day month.
- Leap years and February 29.
- Time zones, offsets, and day boundaries.
- Timestamps with or without fractional seconds.
- Empty strings, null, missing fields, and unsupported locale formats.

If the system stores instants in UTC and displays them in the user's time zone, verify stored values and displayed values against two separate rules. Do not compare timestamps as strings if the contract specifies instant-based comparison.

## 7. Testing Normalization and Representation Equivalence

A value may be written in multiple ways that the system treats as equivalent, or look identical yet actually differ. Establish the normalization policy before writing tests.

Common factors include:

- Leading/trailing whitespace and multiple internal spaces.
- Uppercase/lowercase in identifiers or enums.
- Precomposed vs. decomposed Unicode characters.
- Locale-specific decimal and thousands separators.
- File BOM and encoding.
- LF/CRLF line endings.
- URL encoding or string escaping.

For example, two Vietnamese strings may look identical visually yet have different Unicode code point sequences due to accent representation. If business rules require Unicode-normalization-insensitive comparison, the system must normalize before comparing. Without such a requirement, tests should not impose normalization behavior arbitrarily.

For each normalization rule, check the original input, normalized value, comparison result, and stored or returned value. Normalization must not alter data in a way that loses meaning, such as stripping internal spaces inside codes or dropping leading zeros from identifiers.

## 8. Techniques for Generating Test Suites from Schema and Grammar

These techniques can be combined to achieve clear coverage:

1. **Field coverage:** Every required, optional, and nullable field has corresponding tests.
2. **Type coverage:** Every type is tested with valid-type values and representative invalid types.
3. **Domain coverage:** Every valid/invalid partition, boundary value, and special value has representation.
4. **Production coverage (grammar):** Every grammar rule and every alternative branch appears at least once.
5. **Structure coverage:** Key forms of objects, arrays, nesting, empty elements, and element counts are tested.
6. **Semantic / constraint coverage:** Cross-field constraints, references, and business rules are verified.
7. **Mutation-based negative testing:** Mutate a valid input by deleting, replacing, reordering, or repeating a token/field to create intentional invalid inputs.
8. **Combinatorial testing:** Use pairwise or t-way testing when multiple fields interact, respecting valid constraints.

No single coverage metric represents all layers. Reports must state clearly whether they measure field, type, domain, production, structure, or semantic coverage. Achieving 100% production coverage does not mean every input string or every domain value has been tested.

### 8.1. Using Data Generators

For large schemas or complex grammars, data generators can produce many valid and invalid inputs. Configure generators with the confirmed schema/grammar, size and depth bounds, and required business constraints.

Generated results still require review:

- Do they actually cover the target rules and branches?
- Do they produce impossible combinations because constraints were omitted?
- Are important boundary values or partitions missing?
- Do invalid inputs actually test the intended rejection layer?
- Are results reproducible via a fixed seed or fixture?
- Are counts, sizes, and execution times bounded so tests do not exhaust resources?

## 9. Example Test Matrix for an Order Creation API

Suppose an API requires a JSON object root containing a non-empty string `customerId`, `currency` in `VND` or `USD`, and `items` as an array of 1 to 50 elements; each item has a string `sku` and an integer `quantity` from 1 to 100. SKUs must exist and the customer must be allowed to place orders. This is a hypothetical specification for illustration.

| Test ID | Input / Variant | Validation Layer | Expected Result |
|---|---|---|---|
| ORD-01 | Valid JSON object, one valid item | Syntax, structure, domain | Accept if business references are valid |
| ORD-02 | Body missing closing `}` | Syntax | Reject with JSON syntax error |
| ORD-03 | Root is an array instead of an object | Structure | Reject with wrong root type |
| ORD-04 | Missing `customerId` | Required field | Reject for missing field |
| ORD-05 | `customerId: null` | Nullability | Reject per non-nullable contract |
| ORD-06 | `currency: "EUR"` | Enum domain | Reject value outside supported set |
| ORD-07 | `items: []` | Cardinality | Reject because array requires at least one item |
| ORD-08 | `items` has 51 elements | Cardinality boundary | Reject for exceeding maximum element count |
| ORD-09 | `quantity: 1` and `quantity: 100` | Boundary values | Accept if other conditions are valid |
| ORD-10 | `quantity: 0` or `101` | Out-of-domain value | Reject |
| ORD-11 | `quantity: 2.5` or `"2"` | Data type | Reject if schema requires integer without coercion |
| ORD-12 | Non-existent SKU | Reference / semantics | Reject with SKU error |
| ORD-13 | Suspended customer | Business rule | Reject per account policy |
| ORD-14 | Undeclared field such as `unexpected` | Extra field | Reject or ignore per API contract |

These tests should be completed with concrete inputs, preconditions, requirement IDs, execution steps, and evidence. For ORD-14, the expected result must align with the extra-field policy. For ORD-11, if the API permits coercion, the test must verify the converted value instead of forcing rejection.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Merging syntax, structure, and semantics | Unclear which layer failed and hard to define expected results | Separate validation layers and record specific error categories |
| Using only valid examples | Fails to catch parsers accepting invalid input or rejecting incorrectly | Create negative tests by mutating valid inputs |
| Treating regex match as valid data | Syntactically matching strings may not be valid dates or domain values | Verify calendar validity, domains, and business rules |
| Ignoring null and missing fields | System may apply defaults or handle them incorrectly | Test missing, null, empty, and whitespace separately when behavior differs |
| Leaving coercion undefined | Layers or versions may handle the same data differently | Specify type conversion rules and test for information loss |
| Testing each field only in isolation | Misses cross-field constraints and nested structures | Add semantic constraints and relationship tests |
| Ignoring encoding/Unicode | Visually identical data compares or persists differently | Test encoding and normalization per contract |
| Generating from grammar without depth limits | Tests can consume excessive resources | Set size, depth, and time limits |
| Reporting a single overall coverage number | Readers misunderstand what has been tested | Report each coverage criterion separately |

## 11. Workflow for Designing Tests from Format, Structure, and Grammar

1. **Collect the input contract:** Identify supported formats, encodings, content types, schemas, grammars, and versions.
2. **Inventory fields and tokens:** Record type, requiredness, nullability, domain, length, pattern, default value, and relationships.
3. **Separate validation layers:** Distinguish decoding, lexical, syntax, structure, domain, semantic, and business rules.
4. **Define valid and invalid partitions:** Select representative values, boundaries, missing forms, null, wrong types, invalid tokens, and nested structures.
5. **Generate tests from schema/grammar:** Cover each field, production, alternative branch, repetition, and key nesting level.
6. **Create controlled negative tests:** Delete, replace, swap, or duplicate a component; identify which layer must reject it.
7. **Test relationships and normalization:** Verify references, dates, totals, Unicode, locale, and conversion rules.
8. **Choose combinatorial coverage by risk:** Apply pairwise/t-way or targeted tests for critical cross-field rules.
9. **Record expected results and evidence:** State response, error code, error location if applicable, data state, and side effects.
10. **Trace and maintain:** Link tests to schema/grammar versions and requirements; update when the input contract changes.

Before finalizing the design, check:

- Have format, syntax, structure, data domain, and semantics been distinguished?
- Do all required, optional, and nullable fields have corresponding tests?
- Have types, lengths, cardinality, and boundary values been tested?
- Are grammar rules and branches represented?
- Have nested structures, missing tokens, extra tokens, and out-of-order tokens been tested?
- Are cross-field constraints and business references tested?
- Do encoding, Unicode, locale, and normalization affect the input?
- Do expected results clearly state the rejecting layer and observable response?
- Are coverage criteria and remaining limitations documented?

## 12. Conclusion

Designing tests from format, structure, and grammar begins by identifying which representations, structures, and values the system accepts. Syntax defines how data is written; schemas define shape and types; data domains define allowed values; semantics and business rules determine whether the data makes sense in context.

Create valid tests from every rule and field, create negative tests through intentional mutations, test boundaries and cross-field relationships, and choose appropriate coverage criteria. When each test has reproducible inputs, a target validation layer, an expected result, and links to the contract version, teams can catch data parsing bugs early and maintain the test suite as formats evolve.
