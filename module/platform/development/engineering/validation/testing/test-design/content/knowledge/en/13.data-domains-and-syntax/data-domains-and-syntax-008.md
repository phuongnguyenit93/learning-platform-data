# Designing Parser Tests and Verifying Meaning Preservation During Conversion

## Objectives

A parser accepts input in a given syntax, analyzes its structure, and converts it into a representation the system can process. In many products, data is also converted across formats or versions: CSV to JSON, XML to an internal model, date-time strings to temporal types, legacy configs to new configs, or user expressions to executable structures. A parser may accept valid syntax yet misinterpret meaning; a conversion step may produce syntactically valid output yet lose critical information.

Within `VALIDATION_TESTING_TEST_DESIGN`, parser test design must verify both syntax recognition and rule-based data interpretation. During conversion, the focus is on preserving semantic properties required by the contract while clarifying permitted transformations such as format normalization, field renaming, or rounding under approved rules.

This lesson explains how to define syntax and semantic contracts for parsers, distinguish syntax errors from semantic errors, build valid and invalid data partitions, test conversions without confusing semantic equivalence with byte-for-byte identity, use round-trip, metamorphic, and differential testing, and establish traceable oracles and evidence.

## 1. Parsers and Data Conversions in Testing Scope

A parser is a component that reads input under a grammar or format and produces a data structure or parse result. Parsers handle JSON, XML, CSV, YAML, expressions, query languages, date-time formats, configs, or product-specific protocols.

A data processing pipeline typically includes these stages:

1. Receive input bytes or characters.
2. Decode encoding and handle delimiters or tokens.
3. Parse syntax against the grammar.
4. Construct an intermediate representation such as an AST, object, or record.
5. Validate types, value domains, and business rules.
6. Transform or normalize data.
7. Serialize into the target format.
8. Transmit or store the result.

Not every system separates all stages explicitly. When designing tests, however, distinguishing them helps locate where bugs occur and at which layer expected results should be checked.

### 1.1. Distinguishing Parser, Validator, and Converter

- **Parser:** Determines input structure per syntax and builds a structured representation.
- **Validator:** Checks types, bounds, relationships, and rules applied to parsed data.
- **Converter:** Maps data from one representation or format to another.
- **Serializer:** Turns a data structure into a string or byte stream in the target format.

One library may combine multiple roles. Test cases should still identify a specific target: is the string parsed properly, are values validated properly, or is meaning preserved after conversion?

### 1.2. Valid Syntax Does Not Guarantee Valid Meaning

For example, the following JSON string is syntactically valid:

```json
{
  "quantity": "12",
  "price": 15000
}
```

However, if the contract requires `quantity` to be an integer, the string `"12"` may be type-invalid. Conversely, a parser might auto-convert the string to a number, yet implicit conversion is right only if permitted by the contract.

Similarly, date `03/04/2026` can mean April 3 or March 4 depending on convention. A string with a valid-looking shape lacks enough information to establish meaning if locale or format is unspecified.

### 1.3. Valid Output Does Not Prove Data Preservation

A converter might produce valid JSON after reading CSV while stripping leading zeros from product codes, turning empty strings into `null`, rounding monetary amounts, or shifting time zones. Output syntax remains valid, yet business data has changed.

Therefore, testing must specify which properties must be preserved verbatim, which may be normalized, and which losses must be documented or rejected.

## 2. Defining the Syntax and Semantic Contract

Before writing tests, know which formats the parser accepts and how results are interpreted. The contract should describe:

- Encoding, BOM, and decoding rules.
- Grammar, tokens, delimiters, brackets, and escaping.
- Data types and value domains for each field.
- Required, optional, default, `null`, and missing field rules.
- Whitespace handling, field ordering, and duplicate field rules.
- Locale, time zone, units, and precision.
- Handling of invalid, incomplete, or unsupported inputs.
- Normalization and conversion rules.
- Size, depth, record count, and processing time limits if specified.

### 2.1. Grammar and Canonical Examples

A grammar defines permitted structures. It can be expressed in BNF, EBNF, JSON Schema, or format specs. When using a grammar, each major syntactic branch should have both valid and invalid examples.

Simple grammar example for a positive integer quantity:

```text
quantity  = digit, { digit } ;
digit     = "0" | "1" | "2" | "3" | "4" | "5" | "6" | "7" | "8" | "9" ;
```

This grammar describes only a digit sequence. The rule `quantity > 0` is a separate semantic or domain check. The string `0` is syntactically valid yet invalid under the positive-quantity rule.

### 2.2. Distinguishing Missing, Empty, and Null

For structured data, these three states can carry different meanings:

```json
{}
```

```json
{"middleName": ""}
```

```json
{"middleName": null}
```

A missing field may mean do not update; an empty string may be an explicitly supplied blank value; `null` may mean clear the value or unknown. Do not merge them unless the contract defines them as equivalent.

### 2.3. Defining Policies for Unknown or Duplicate Fields

A format may permit extension fields or repeated property names. The contract must define whether the parser ignores, preserves, rejects, or resolves them by rule. For example, some JSON parsers resolve duplicate keys by keeping the last value, whereas others reject or preserve special structures. Do not adopt a library's default behavior as the oracle if the product has not chosen a policy.

Similarly, unknown fields may be preserved for version compatibility or rejected to prevent typos from going unnoticed. Tests must reflect the agreed policy.

## 3. Data Partitioning for Parsers

Equivalence partitioning selects representative inputs by parser behavior. Each partition needs clear defining conditions and expected results. Distinguish at least the following groups, subdividing further if the contract specifies different behaviors.

### 3.1. Syntactically Valid Data

Common partitions:

- Minimal valid structure.
- Full structure with all optional fields.
- Nested structures or lists.
- String values containing characters requiring escaping.
- Integer, decimal, boolean, and `null` values in valid positions.
- Data with whitespace, line breaks, or varied field ordering if allowed by the format.
- Valid data at size or depth limits.

Do not rely on a single minimal example. A parser might handle simple objects cleanly yet fail on empty arrays, deep nesting, Unicode characters, or strings containing internal delimiters.

### 3.2. Syntactically Invalid Data

Invalid syntax partitions may include:

- Missing brackets, quotes, or delimiters.
- Disallowed tokens.
- Invalid escape sequences.
- Unexpected end of input mid-structure.
- Extra or missing delimiters.
- Invalid encoding or undecodable bytes.
- Unbalanced nesting.

Each test should isolate one primary cause when verifying specific error messages. If an input simultaneously lacks a closing brace, uses bad encoding, and exceeds size limits, the outcome may report only the first error detected.

### 3.3. Valid Syntax with Invalid Type or Domain

Examples:

- Quantity as a string when the contract requires an integer.
- Negative or zero quantity when only positive values are allowed.
- Correctly formatted date that does not exist.
- Enum with valid string syntax yet unsupported value.
- Identifier with invalid length or checksum.
- Value exceeding business limits.

These cases separate parser errors from validator errors. Responses must follow each layer's contract and need not share syntax error codes.

### 3.4. Ambiguous or Environment-Dependent Data

Inputs such as date `04/05/2026`, number `1,234`, decimal separators, missing time zones, or decomposed Unicode characters can be interpreted differently by locale, configuration, or encoding.

If the contract mandates a fixed format, tests must verify the parser does not guess from host machine settings. If the product supports multiple locales, each locale needs representative inputs and clear expected results.

### 3.5. Unusual Yet Valid Structures

Do not test only "pretty" inputs. Consider:

- Omitted optional fields.
- Empty arrays or empty objects.
- Strings with escaped delimiters, quotes, or newlines.
- Very large numbers still within limits.
- Non-ASCII Unicode, combining characters, and emojis if supported.
- Reordered properties.
- Duplicate records where permitted by rules.

These cases often expose hidden assumptions inside parsers or converters.

## 4. Designing Tests Across Common Data Domains

### 4.1. Integers and Decimals

Specify type, sign, magnitude, precision, and representation. Values to consider:

- Positive integers, zero, and negative integers.
- Numbers with leading plus or minus signs if allowed by format.
- Decimals with varying fractional digit counts.
- Very large or very small numbers.
- Scientific notation if supported by format.
- Locale-specific thousands and decimal separators.
- Non-finite values such as `NaN` or `Infinity` if the parser may encounter them.
- Overflow, precision loss, or unintended type conversion.

For currency, specify smallest unit, rounding method, and representation type. Do not use approximate float comparisons to mask a one-unit currency discrepancy when business rules require exact smallest-unit precision.

### 4.2. Strings and Unicode

Test:

- Empty strings, whitespace-only strings, and leading/trailing spaces.
- Quotes, backslashes, and escape sequences.
- Newlines, tabs, and control characters.
- Accented letters, non-ASCII characters, and emojis.
- Precomposed Unicode vs. base character plus combining marks.
- NFC/NFD normalization if required by contract.
- Length limits measured in bytes, code points, or defined character units.

Two strings may render identically while having different Unicode representations. Normalize only if specified by contract; otherwise, the parser may need to preserve the raw string.

### 4.3. Dates, Times, and Time Zones

A timestamp requires format, precision, and time zone rules. Consider:

- Valid dates and non-existent dates.
- Leap years and month-end dates.
- Instants with `Z` or explicit offsets.
- Timestamps without time zones.
- Positive and negative offsets.
- Instants near midnight or year boundaries.
- Second, millisecond, or microsecond precision.
- Instants inside DST transition windows if the system supports DST-observing zones.

For example, `2026-04-05T10:00:00+07:00` and `2026-04-05T03:00:00Z` denote the same instant. If a converter normalizes to UTC, output strings differ while the underlying instant remains equivalent.

### 4.4. Booleans, Enums, and Default Values

Do not assume a parser treats `true`, `TRUE`, `1`, `yes`, and `on` as equivalent. Accept only the representations enumerated in the contract.

For enums, test every supported value, unknown values, casing, legacy aliases, and behavior upon encountering a new value from a future version. For defaults, distinguish an omitted field from an explicitly passed value.

### 4.5. Lists, Nested Objects, and Relationships

Test empty arrays, single items, multiple items, duplicate items, `null` items, ordering, and nested structures. If order carries business meaning, the converter must preserve it; for unordered sets, the oracle can compare by membership instead of position.

For reference relationships, verify IDs point to valid targets, parent-child links are not inverted, and data is not attached to the wrong entity during conversion.

### 4.6. Encoding and Delimiters

For files or byte streams, identify supported encodings, BOM handling, `LF`/`CRLF` newlines, delimiters, quoting, and escaping. The same text can encode into different bytes; tests must verify the parser decodes cleanly without corrupting content.

## 5. Stage-by-Stage Parser Testing

Where processing layers are observable, isolate tests to pinpoint failing stages. You do not always need to test every internal helper function, yet critical boundaries should have evidence.

### 5.1. Testing Input Decoding

Verify bytes decode accurately under the declared encoding. Check BOM, out-of-charset characters, malformed bytes, and newlines. If encoding is unsupported, the parser must reject or apply the defined fallback mechanism.

### 5.2. Testing Tokens and Grammar

Verify the parser recognizes tokens, delimiters, quotes, escapes, and nesting properly. Include at least one valid example for every major grammar branch, and an isolated invalid example for every major syntax error.

### 5.3. Testing Intermediate Representations

If the parser builds an AST or object tree, verify nodes, types, and relationships are constructed accurately. For example, an expression `a + b * c` must reflect operator precedence if the grammar gives multiplication higher precedence than addition.

AST check example:

```text
Input: a + b * c

Expected structure:
Add
├── Identifier(a)
└── Multiply
    ├── Identifier(b)
    └── Identifier(c)
```

If the AST is wrong, execution output or conversion results can be wrong even when the input string is valid.

### 5.4. Testing Types and Semantic Rules

After parsing, check field types, value domains, references, uniqueness, and cross-field conditions. For example, `startDate` and `endDate` may both be valid dates while violating `startDate <= endDate`.

### 5.5. Testing Error Messages and Recovery

For invalid inputs, verify:

- The system identifies the correct error category per contract.
- Error location, line, column, or field path is reported if required.
- Messages do not leak sensitive data or unnecessary internal details.
- No partial state or records are created outside rules.
- Whether the parser continues processing subsequent records after an error or aborts the whole batch per policy.

If the parser reports multiple errors in a single pass, verify ordering and error-count caps. Do not assume the parser collects all errors if the contract specifies fail-first.

## 6. Testing Meaning Preservation During Conversion

When converting between two formats, output bytes rarely match input bytes. Whitespace, property order, quoting, or date formatting may be normalized. What must be preserved is meaning under the contract.

### 6.1. Defining a Canonical Semantic Model

Before testing conversions, define an intermediate model or canonical set of semantic attributes. For example, a product record might comprise:

| Attribute | Semantic Type | Preservation Requirement |
|---|---|---|
| `sku` | Identifier string | Preserve every character, including leading zeros |
| `quantity` | Integer | Preserve exact integer value |
| `unitPrice` | Decimal and currency unit | Preserve exact value per currency rules |
| `active` | Boolean | Preserve true/false state |
| `createdAt` | Instant | Preserve same instant and supported precision |
| `description` | Unicode string | Preserve content; normalize only if specified |

A semantic model enables comparing data across formats without depending on specific string formatting.

### 6.2. Defining Semantic Equivalence

Two representations are equivalent when all contract-critical attributes share the same meaning. Expressed generally:

\[
SemanticEqual(x, y) \iff \forall p \in P,\; normalize_p(x) = normalize_p(y)
\]

Where `P` is the set of properties to preserve and `normalize_p` performs only permitted normalizations for property `p`.

For example, timestamps with different offsets are equivalent if they represent the same instant. Code string `00123` and number `123` are not equivalent if the code is an identifier where leading zeros carry meaning.

### 6.3. Identifying Permitted Changes vs. Impermissible Losses

Conversions may intentionally:

- Rename fields to match the target schema.
- Normalize ordering or whitespace.
- Convert timestamps to UTC.
- Map legacy enum aliases to canonical values.
- Convert units via exact formulas.

These changes must follow explicit rules. Losses such as dropping leading zeros, truncating decimals, discarding unknown fields, turning `null` into empty string, or misrounding must not be treated as normalization without justification.

### 6.4. Structural Comparison Rather Than String Comparison

When output is JSON, XML, or objects, parse the output and compare semantic structures. Do not assert byte-identical JSON strings if property order and whitespace are outside the contract.

Conversely, if the format requires preserving record order, element order, or byte signatures, compare those properties strictly. Clearly separate semantic content from formatting requirements.

## 7. Round-Trip Testing

Round-trip testing verifies a bidirectional conversion chain, such as:

`Source → Parse → Internal model → Serialize to target → Parse target → Compare`

Or:

`A → Convert A to B → Convert B back to A`

### 7.1. Round-Trip Condition

For lossless conversions, the expectation after a round-trip is semantic equivalence with the original data, not necessarily identical strings or bytes.

In the expression below, `meaning(...)` interprets a representation into the canonical semantic model prior to comparison.

\[
SemanticEqual(meaning(x), meaning(roundTrip(x))) = true
\]

If a conversion permits controlled loss, specify which properties may be dropped or transformed and verify that all remaining properties are preserved. Do not use round-trip testing to rubber-stamp off-contract losses.

### 7.2. Round-Trip Is Not Always a Pure Inverse

A converter may normalize input—for instance, converting `2026-04-05T10:00:00+07:00` into `2026-04-05T03:00:00Z`. Converting back may return the UTC string rather than restoring the original offset. The two strings differ yet denote the same instant.

Choose the appropriate oracle accordingly:

- Byte comparison when byte preservation is required by contract.
- Normalized string comparison when a canonical format is specified.
- Object or semantic-attribute comparison when surface forms vary.
- Relational or invariant checks when no single unique output exists.

### 7.3. Testing Each Direction as Well as the Full Round-Trip

A passing round-trip does not prove each individual direction is correct. If both directions symmetrically lose an attribute, the final comparison may fail to catch the defect.

Verify:

1. Source parsing produces the right intermediate model.
2. Serializing to target produces the right structure.
3. Parsing the target format produces the right model.
4. Reverse conversion preserves required properties.
5. Full round-trip satisfies semantic equivalence.

### 7.4. Example: Converting CSV to JSON

Suppose CSV has an agreed schema:

```csv
sku,quantity,unit_price,active
00123,2,12500.50,true
00456,10,0.00,false
```

Expected semantic model:

```json
[
  {
    "sku": "00123",
    "quantity": 2,
    "unitPrice": "12500.50",
    "active": true
  },
  {
    "sku": "00456",
    "quantity": 10,
    "unitPrice": "0.00",
    "active": false
  }
]
```

In this example, `sku` is an identifier string and must retain leading zeros; `quantity` is an integer; `unitPrice` is represented as an exact decimal per the illustrative schema; `active` is a boolean. If the target schema uses a dedicated Decimal type or currency string, match the actual contract.

Key assertions:

- Output record count equals input data record count.
- `sku` values are preserved verbatim.
- `quantity` is an integer equal to source value.
- `unitPrice` is not passed through binary floating-point introducing drift.
- `active` parses to the right boolean.
- Record ordering is preserved if required by contract.
- No records are fabricated or dropped.

## 8. Metamorphic Testing for Parsers and Converters

Metamorphic testing is useful when enumerating exact expected outputs for all inputs is impractical. Instead of checking one result against a fixed oracle, verify relationships that must hold when input is transformed without changing meaning.

### 8.1. Changing Insignificant Whitespace

If the grammar permits arbitrary whitespace in certain positions, adding or changing whitespace must not alter the parsed semantic model.

For example, these two JSON inputs are equivalent when whitespace is outside strings:

```json
{"name":"Lan","active":true}
```

```json
{
  "name": "Lan",
  "active": true
}
```

Do not strip whitespace inside string values when whitespace is significant.

### 8.2. Reordering Fields

If format and schema attach no meaning to property ordering, changing field order must not alter the post-parse model. This relation does not apply automatically to lists, where ordering is often significant.

### 8.3. Normalizing Equivalent Representations

If two timestamps have different offsets yet denote the same instant, the parser/converter must produce equivalent instants. If the schema permits enum aliases, aliases must map to the same defined canonical value.

### 8.4. Adding Non-Interfering Extension Fields

If the contract specifies ignoring unknown fields, adding an extension field must not alter known attributes. If the contract requires rejecting unknown fields, this relation does not apply.

### 8.5. Repeated Conversion Must Be Idempotent

For normalizing converters, after the first conversion, repeating conversion should not continue modifying the data:

\[
normalize(normalize(x)) = normalize(x)
\]

This is idempotence of normalization. It helps catch repeated rounding or truncation across intermediate steps.

## 9. Differential Testing and Independent Parsers

Differential testing compares outputs of two parsers or converters on identical inputs. This helps when a reference library, verified legacy version, or multiple standards-compliant implementations exist.

### 9.1. When to Use It

- Comparing a new parser against a legacy parser during migration.
- Comparing two serializers expected to produce equivalent representations.
- Comparing two libraries adhering to the same grammar.
- Testing multiple converter versions on a shared benchmark corpus.

### 9.2. Differences Are Not Automatically Defects

Two parsers can differ on extensions, duplicate fields, or unspecified error cases. Before filing a defect, check:

- Do both implementations target the same standard version and settings?
- Is the input within the domain supported by both?
- Does the difference lie in syntax, types, normalization, or error messages?
- Which implementation is the authoritative oracle and why?

Do not use the parser under test as its own sole oracle. Reference parsers must also be verified and versioned.

## 10. Fuzzing and Property-Based Testing

Because parsers handle diverse inputs, they benefit from automated input generation. Fuzzing generates random or mutated inputs to uncover crashes, hangs, out-of-bounds reads, or inconsistent outputs.

### 10.1. Grammar-Based Fuzzing

Generating inputs from a grammar produces many valid and near-valid structures. Vary:

- Field or element counts.
- Nesting depth.
- String lengths.
- Placement of delimiters and escapes.
- Data types within nodes.
- Boundary and special values.

Valid inputs test parser and converter behavior; near-valid inputs test error handling.

### 10.2. Mutation-Based Fuzzing

Start from valid samples and alter parts—deleting braces, flipping bytes, inserting control characters, duplicating fields, or truncating payloads. This often yields edge cases closer to real-world defects than purely random bytes.

### 10.3. Property-Based Testing

Rather than listing only fixed examples, define properties that must hold across generated inputs:

- Parser does not crash on inputs within contract bounds.
- Valid inputs parse into schema-compliant structures.
- Serializing and reparsing preserves semantic equivalence.
- Repeated normalization produces stable results.
- Record counts and referential relationships are preserved.
- Out-of-bounds data is rejected in a controlled manner.

Fuzzing does not replace explicit example-based test cases for business rules. When a failure is found, save the failing input as a reproducible regression test.

### 10.4. Resource Limits

Parsers can encounter huge inputs or deep nesting. If the contract defines limits, test:

- Maximum byte size.
- Record or token count.
- Nesting depth.
- Field length.
- Execution time and memory within specified budgets.
- Behavior when limits are exceeded: controlled rejection without hanging or corrupting state.

Do not invent arbitrary test thresholds without approved performance requirements or criteria. Large inputs can still be used to observe stability, though pass/fail decisions require clear thresholds.

## 11. Designing Oracles and Expected Results

Parsers and converters often allow multiple valid surface representations. Oracles must reflect the contract accurately.

### 11.1. Oracle Sources

Suitable sources include:

- Selected grammar or format standard.
- Schema and API contract.
- Business rules for types, units, and domains.
- Approved intermediate semantic model.
- Independently verified reference corpus.
- Confirmed invariants or metamorphic relations.

Record version and scope of applicability. If two sources conflict, obtain an owner decision before locking expected results.

### 11.2. Distinguishing Result Types

| Result Type | Example | How to Evaluate |
|---|---|---|
| Parse success | Properly structured object created | Compare nodes, types, and values |
| Syntax error | Missing brace or bad escape | Check error category and location if required by contract |
| Semantic error | Unsupported enum value | Check validation result or error code |
| Conversion success | CSV mapped to JSON | Compare semantic attributes and relationships |
| Normalization | Timestamp converted to UTC | Compare instants, not original strings |
| Permitted loss | Extension field dropped per contract | Verify against published loss policy |
| Impermissible loss | Code `00123` becomes `123` | Flag data-preservation defect |

### 11.3. Make Assertions Specific

Avoid generic expected results like "parses successfully" or "converts properly". State:

- Node or record counts.
- Types of critical fields.
- Values and units.
- Cross-field relationships.
- Ordering when significant.
- Fields that must be preserved, normalized, or dropped by rule.
- Error location and category for invalid inputs.

## 12. Example Test Suite: CSV-to-JSON Parser and Converter

Assume an illustrative contract specifying:

- CSV uses commas as delimiters and double quotes around values containing commas or newlines.
- Required headers are `sku`, `quantity`, `unit_price`, `active`.
- `sku` is an identifier string; leading zeros must not be stripped.
- `quantity` is a positive integer.
- `unit_price` is a non-negative decimal with at most two decimal places.
- `active` accepts only lowercase `true` or `false`.
- `description` is an optional column; if present, its content must be preserved verbatim, including delimiters or newlines inside quoted fields.
- Invalid records must be reported per policy; this example assumes the entire file is rejected if any record is invalid.
- Record ordering is preserved.

These rules are illustrative assumptions. Real projects must follow approved schemas and error policies.

### 12.1. Partition Matrix

| Case | Partition | Representative Data | Expected Result |
|---|---|---|---|
| Complete header | Valid | All four required column names | Parser maps fields accurately |
| Missing header column | Invalid schema | Missing `quantity` | Reject file and identify missing column |
| SKU with leading zeros | Valid | `00123` | Preserve string `"00123"` |
| Positive quantity | Valid | `2` | Parse as integer `2` |
| Zero quantity | Out of domain | `0` | Reject per positive-quantity rule |
| Decimal quantity | Wrong type | `2.5` | Reject per integer schema |
| Unit price with 2 decimals | Valid | `12500.50` | Preserve exact decimal value |
| Unit price with 3 decimals | Out of domain | `12500.505` | Reject per max precision |
| Valid boolean | Valid | `true` or `false` | Parse as boolean |
| Uppercase boolean | Invalid enum per assumption | `TRUE` | Reject for invalid representation |
| Field containing comma | Valid when properly quoted | `"Bút, mực"` | Single field preserving internal comma |
| Optional description column | Valid when properly quoted | `description = "Bút, mực"` | Preserve description content without splitting into extra column |
| Unclosed quote | Invalid syntax | `"Bút, mực` | Report syntax error |
| Blank line | Per policy | Empty line amidst data | Skip or reject per contract |

### 12.2. Detailed Test Case: Preserving Identifiers

**TC-CSV-001 — Preserve leading zeros of SKU when converting to JSON**

- **Objective:** Verify the parser does not interpret SKU codes numerically.
- **Source:** CSV/JSON schema and rule that `sku` is an identifier string.
- **Preconditions:** Converter is configured with the target schema version.
- **Data:** One CSV row with `sku = 00123` and other fields valid.
- **Action:** Parse CSV and serialize to JSON.
- **Expected result:** JSON contains `sku` as string `"00123"`, not number `123`.
- **Assertions:** Field type is string; value matches verbatim; record count equals 1.
- **Evidence:** Parsed output JSON, field type, and `sku` value.

### 12.3. Detailed Test Case: Preserving Decimals

**TC-CSV-002 — Preserve exact monetary value during conversion**

- **Objective:** Verify decimals suffer no drift from inappropriate floating-point conversion.
- **Data:** `unit_price = 12500.50`.
- **Action:** Parse CSV and serialize under target schema.
- **Expected result:** Decimal value equals `12500.50` exactly in the specified unit.
- **Assertions:** Not truncated to `12500.5` if scale is part of the contract; numeric value is exact; no wrong unit scaling.
- **Evidence:** Decimal value in intermediate model and reparsed JSON.

Note: if the contract cares only about numeric value rather than display scale, `12500.5` may be equivalent to `12500.50`. In that case compare by decimal value rather than string. This is why scale semantics must be defined explicitly.

### 12.4. Detailed Test Case: Delimiters Inside Fields

**TC-CSV-003 — Correctly parse comma inside quoted field**

- **Data:** CSV fixture including optional `description` column with value `"Bút, mực"` per chosen CSV grammar.
- **Action:** Parse record.
- **Expected result:** Comma inside quotes belongs to field content, creating no extra column.
- **Assertions:** Column count matches; field value preserves content; subsequent columns do not shift.

### 12.5. Detailed Test Case: Rejecting File with Invalid Record

**TC-CSV-004 — Reject file containing a row with `quantity = 0`**

- **Data:** File containing one valid row and one row with `quantity = 0`.
- **Action:** Submit file to converter.
- **Expected result:** Under the all-or-nothing assumption, the entire file is rejected; no partial data is published as if fully imported.
- **Assertions:** Error identifies offending row/field if required by contract; no partial import state created; prior data remains untouched.

If the product supports partial imports, adjust expected results per policy: valid records may be accepted, invalid records reported individually, and success/failure counts must match accurately.

## 13. Golden Corpus and Regression Suites

A golden corpus consists of verified inputs and expected outcomes. It protects parsers and converters whenever grammars, libraries, or schemas evolve.

### 13.1. Corpus Components

- Minimal and complete valid samples.
- Samples for each critical grammar branch.
- Syntactically invalid samples with known errors.
- Boundary samples for length, depth, and element counts.
- Unicode, escaping, encoding, and newline samples.
- Data type, locale, decimal, and timestamp samples.
- Conversions prone to information loss.
- Sanitized regression samples captured from real defects.

### 13.2. Versioned Oracles

Each sample should record an ID, source, schema/grammar version, expected semantic model, result category, and notes on permitted normalization. If expected outputs were generated by a reference parser, record its version and independent verification method.

### 13.3. Avoiding Brittle Golden Files

If whitespace and property ordering are not part of the contract, do not compare entire files byte-for-byte. Parse output and compare structures. For fields requiring byte preservation or signatures, use dedicated byte-level checks.

## 14. Common Mistakes When Testing Parsers and Conversions

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only that parsing succeeded | Misses wrong types or semantics | Verify structure, types, domains, and semantic rules |
| Merging syntax errors and business errors | Hard to locate failing layer | Separate parser validation from semantic validation |
| Byte-for-byte string comparisons everywhere | Tests break on insignificant whitespace or key order | Compare structures or semantic models when appropriate |
| Comparing numbers only after conversion | Drops leading zeros or identifier formatting | Classify fields as ID, string, or number per schema |
| Using uncontrolled floating-point for money | Precision drift or off-rule rounding | Use decimals and currency-unit oracles |
| Ignoring null, missing, and empty | Loses update semantics distinctions | Create separate partitions per contract |
| Skipping Unicode and encoding checks | Failures on accented or special characters | Add encoding and Unicode corpus samples |
| Relying on an unverified reference parser | Repeats identical defects on both sides | Verify reference oracle and pin version |
| Checking only final round-trip output | Symmetric losses can hide data corruption | Check each individual stage as well as round-trip |
| Guessing locale or time zone | Results vary across environments | Specify format, locale, and time zone explicitly |
| Failing to save failing inputs | Bugs are hard to reproduce and regress | Save sanitized regression samples |
| Leaving resources unbounded | Parsers can hang or exhaust memory | Test contract limits and safe rejection |

## 15. Checklist Before Finalizing the Test Suite

- [ ] Grammar, schema, and format version are specified.
- [ ] Encoding, BOM, newlines, and decoding rules are clarified.
- [ ] Minimal, full, nested, and special-character valid samples exist.
- [ ] Isolated syntax-error and decoding-error partitions exist.
- [ ] Syntax errors are separated from type, domain, and semantic errors.
- [ ] Missing, empty, `null`, unknown fields, and duplicate fields are handled per contract.
- [ ] Numbers, decimals, units, dates/times, locales, and time zones have clear oracles.
- [ ] Unicode, escaping, delimiters, and newlines are tested.
- [ ] Canonical semantic model and properties to preserve are defined.
- [ ] Permitted normalizations and impermissible losses are documented.
- [ ] Output comparisons use appropriate byte, string, structural, or semantic levels.
- [ ] Round-trip is tested stage-by-stage and end-to-end.
- [ ] Metamorphic or differential relations have clear rationale and applicability conditions.
- [ ] Size, depth, and time limits are tested where required.
- [ ] Failing inputs are captured safely in a regression corpus.
- [ ] Each test case has oracle source, data, expected result, and traceable evidence.

Parser testing must prove that data is read accurately according to the grammar and interpreted accurately according to schemas and business rules. Conversion testing must prove that essential semantic properties are preserved while permitted transformations occur in a controlled way. By separating syntax, type, semantics, and representation, teams can choose sharper oracles and uncover data-loss bugs that a naive "output parses cleanly" check would never catch.
