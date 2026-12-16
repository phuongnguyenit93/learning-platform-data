# Round-Trip Testing and Lossy Conversion Cases

## Objective

Round-trip testing verifies whether data retains its essential information after passing through a sequence of conversions and returning to its original form. Familiar examples include serializing and deserializing, writing data to a database and reading it back, converting date-time formats, or exporting and re-importing a file. When both directions are designed to preserve data, the post-round-trip result must be equivalent to the input per contract.

Not every conversion can preserve all information. Converting decimals to integers, normalizing Unicode, converting timezones, exporting to CSV, lossy image compression, or migrations dropping legacy fields can all discard parts of representation or semantics. In those cases, testing with strict equality is usually wrong. The test designer must define which information is allowed to be lost, which must be preserved, and by what criteria the converted output must match.

Within `VALIDATION_TESTING_TEST_DESIGN`, this lesson explains round-trip relations, semantic equivalence, normalization, and data projections after lossy conversions. It guides building oracles, bidirectional checks, designing boundary test data, detecting unintended loss, and tracing requirements to test cases.

## 1. What Is Round-Trip Testing?

A round-trip is a sequence of operations converting data from representation A to representation B, then converting back from B to A or to an equivalent form of A.

General example:

```text
original A --encode/convert--> representation B
           <--decode/convert--
restored A'
```

The test compares `A'` against `A` per the defined contract. If the conversion must be lossless, results must match according to the data definition. If controlled loss is permitted, results must match the normalized or projected value per rules.

### 1.1. Common Examples

- Object → JSON → object.
- Object → database row → object.
- Date-time with offset → UTC instant → date-time rendered in original timezone.
- Unicode text → NFC normalization → normalized Unicode representation.
- Internal file → CSV → re-imported typed data.
- Original image → JPEG compression → decoded image.
- Old schema version → new schema → read-back data.

These examples behave differently. JSON preserves structure yet does not automatically preserve every language primitive type. CSV may blur the distinction between null and empty strings. Time conversion can preserve an instant while losing the original timezone name or input formatting. JPEG compression cannot restore every original pixel identically.

### 1.2. Goals of Round-Trip Tests

Round-trip tests can uncover:

- Fields dropped during serialization or persistence.
- Unintended data type changes.
- Lost leading zeros in identifiers.
- Lost decimal or timestamp precision.
- Lost distinction among missing, null, and empty.
- Wrong timezones or rounding rules.
- Corrupted Unicode data or broken encodings.
- Unsupported fields silently discarded.
- Migrations dropping data beyond allowed scope.
- Converters failing to parse data they generated themselves.

Round-trip tests are especially valuable when systems span multiple formats, services, schema versions, or storage boundaries.

## 2. Round-Trip Relations and Comparison Conditions

Let:

- `E` be the encode or forward conversion from form A to form B.
- `D` be the decode or inverse conversion from form B back to form A.
- `x` be the input data.
- `x' = D(E(x))` be the post-round-trip data.

If the pair must preserve data, the expected relation is:

```text
D(E(x)) = x
```

This is the round-trip identity. It holds only when both the input domain and target format can represent all information that must be kept, and both conversions follow the same contract.

### 2.1. Structural Equality vs. Semantic Equivalence

Objects do not always need byte-for-byte or representational equality.

**Representational equality** may require:

- Character-for-character string equality.
- Identical property or element ordering if dictated by the format.
- Identical timestamp formatting.
- Identical decimal scale.
- Byte-identical output.

**Semantic equivalence** requires only that meaningful information is preserved. Examples:

- Two timestamps with different offsets representing the same instant.
- Two Unicode strings with different code point sequences sharing the same canonical normalized form.
- Two objects with different key orders holding identical key-value pairs.
- Two decimals with different scales representing the same numeric value, if scale is outside the contract.

Picking the wrong criterion creates false failures or hides bugs. Turning identifier `"00123"` into `"123"` is data loss even if both strings parse to the same number. Changing JSON key order when the contract attaches no meaning to order should not fail purely on differing bytes.

### 2.2. Define Equality Before Writing Tests

For every data type, explicitly specify:

- Which fields must match verbatim?
- Which fields need only semantic equivalence?
- Which fields are normalized?
- Which fields may be lost per contract?
- Which fields must not appear in the target format?
- Comparison by value, type, order, unit, or specific precision?

Avoid a single generic `equals` across all data types when fields carry different semantics. You may need a domain comparator or canonicalization step before comparing.

### 2.3. Bidirectional Round-Trips Are Not Automatically Symmetric

Between A and B, you can test:

```text
D(E(x)) ≈ x       // starting from A, going A -> B -> A
E(D(y)) ≈ y       // starting from B, going B -> A -> B
```

These two relations are not identical. The first tests whether A data survives passing through B and returning. The second tests whether B representations can be parsed and re-emitted.

If B permits non-canonical syntax or multiple spellings for the same meaning, `E(D(y))` may yield a canonical form of `y` rather than identical input bytes. Thus, the second direction often compares against `canonicalize(y)`.

## 3. When Is Information Loss Permitted in Round-Trips?

A conversion may be designed to discard or alter part of the information. What matters is that loss is predicted, bounded, and documented in the contract.

Examples:

- Rounding monetary amounts to supported currency units.
- Normalizing letter case on case-insensitive codes.
- Converting timestamps to UTC and discarding the original offset formatting.
- Exporting to a format that lacks support for comments or metadata.
- Lossy image compression.
- Migrations removing deprecated fields.
- Converting a richly typed structure into a string-only format.

### 3.1. Data Projection

If a conversion is permitted to drop information, model the expected result with a projection `P`:

```text
D(E(x)) = P(x)
```

`P(x)` is the input version after applying the exact approved lossy rules. For instance, `P` might round a field to two decimal places, drop a field unsupported by the target format, and NFC-normalize strings.

Tests must verify outputs against `P(x)`, not a loose "looks close enough" comparison. Projections must specify which fields change and how.

### 3.2. Intentional vs. Unintended Loss

| Category | Description | Verification Approach |
|---|---|---|
| Intentional | Contract explicitly specifies removed or transformed info | Compare against defined projection |
| Conditional | Lost only when exceeding representation limits or config-dependent | Test trigger conditions and responses |
| Unintended | Field or precision lost due to a bug | Test must fail and identify the broken field |
| Unspecified | Documentation does not clarify whether loss is permitted | Flag for clarification; do not invent expected output |

Never label a loss "expected" merely because the target format struggles to support it. That decision must come from the contract or an authorized owner.

### 3.3. Projections Must Stabilize

When `P` represents normalization or loss rules, verify idempotence:

```text
P(P(x)) = P(x)
```

Once data is in canonical form, applying the rule again must not alter it further. If each round-trip loses additional digits, characters, or fields, an accumulation defect may exist.

### 3.4. Avoid Arbitrary Tolerances

For conversions with error margins—such as image compression or floating-point math—error thresholds may be needed. Thresholds must derive from requirements: max error, metric, data domain, and evaluation criteria.

Never set loose tolerances just to pass tests. A tiny discrepancy in a currency or permission field can be critical despite its small numerical magnitude.

## 4. Designing Round-Trip Oracles

The oracle defines what must be preserved and what may change. For round-trips, derive oracles from contracts on both directions and representation rules.

### 4.1. Per-Field Preservation Matrix

Before writing tests, tabulate every field:

| Field | Form A | Form B | Round-Trip Rule | Assertion |
|---|---|---|---|---|
| `orderId` | String | String | Preserve character-for-character | Exact equality |
| `quantity` | Integer | Number | Preserve value and integer type | Exact value + type |
| `amount` | Decimal | String/decimal | Preserve scale or round per contract | Decimal comparison |
| `createdAt` | Zoned date-time | UTC timestamp | Preserve instant; initial offset may drop | Instant equality |
| `displayName` | Unicode | UTF-8 text | Preserve content or canonicalize per rule | Normalized equality |
| `comment` | Text with line breaks | CSV cell | Preserve newlines per escaping rule | Exact text after parse |
| `legacyNote` | Optional field | No corresponding field | Dropped per approved migration | Expected projection |

This table is illustrative. Real contracts must specify exact types and rules for every field.

### 4.2. Decouple Expected Transformations from the Implementation

Do not compute expected results by calling the exact `encode` and `decode` functions under test. If encoder and decoder share the same bug, the test still passes.

Valid oracle sources include:

- Approved business rules.
- Schemas and format standards.
- Independent field-mapping tables.
- Reviewed reference examples.
- Independent reference formulas.
- Another verified reference implementation, if available.

For lossy data, define `P(x)` independently of SUT code. For tolerant conversions, define metrics and bounds from requirements before running tests.

### 4.3. Check Both Dropped and Extra Fields

Round-trip tests do more than catch missing fields. They also catch:

- New fields auto-populated with wrong defaults.
- Sensitive fields leaking into exports out of scope.
- Legacy fields resurrected from stale sources.
- Duplicated metadata.
- Defaults overwriting values already present in input.

For schemas or APIs, verify allowed fields, mandatory fields, and fields that must be stripped.

## 5. Example 1: Objects and JSON

JSON supports objects, arrays, strings, numbers, booleans, and null. It lacks dedicated date, decimal, integer-width, or binary types. Mapping language objects to JSON may require additional conventions.

### 5.1. Lossless Round-Trip

Given object:

```json
{
  "orderId": "000123",
  "quantity": 2,
  "isPaid": false,
  "tags": ["priority", "gift"],
  "note": null
}
```

After `serialize` and `parse`, verify:

- `orderId` stays string `"000123"`, not coerced into number `123`.
- `quantity` stays integer with value 2.
- `isPaid` stays boolean `false`, not confused with `null` or string `"false"`.
- Order of `tags` is preserved if arrays are ordered.
- `note` stays `null` if the contract distinguishes null from omitted fields.

If object key order carries no meaning, do not require byte-identical JSON output after re-serialization. Compare structure and data types.

### 5.2. Lossy Cases

Suppose a runtime has `BigInt` while JSON numbers follow format and parser limits. Converting large `BigInt` values to standard JSON numbers loses precision. The contract must pick a safe representation, typically a formatted string or type-tagged wrapper.

Similarly, objects with `undefined` properties may have those fields dropped during serialization. If that differs from `null` or missing in business semantics, tests must specify exact expected behavior.

### 5.3. Illustrative Property

```text
for every supported object x:
    encoded = serialize(x)
    restored = parse(encoded)
    assert semantically_equal(restored, x)
```

`semantically_equal` must check per contract: preserving types, values, nullability, and collection order where meaningful. Avoid comparators that ignore every discrepancy.

## 6. Example 2: CSV and Data Types

CSV is a tabular plain-text format. It has no standard types for numbers, dates, nulls, or strings. Importing relies heavily on schemas, headers, or configuration.

### 6.1. Hazards When Exporting and Re-Importing CSV

- Code `"00123"` inferred as number 123.
- Empty strings and nulls collapsed into one representation.
- Embedded commas not properly quoted.
- Double quotes not properly escaped.
- Newlines inside cells shifting row counts.
- Encoding failing to preserve Vietnamese diacritics.
- Dates like `03/04/2026` misparsed between day/month and month/day.
- Decimals parsed under a different locale.
- Duplicate or missing headers misaligning fields.

### 6.2. Defining Import/Export Schemas

Before testing, define:

- Column order and names.
- Data type per column.
- Quoting and escaping rules.
- Encoding and BOM if used.
- Representation of null, empty, and missing values.
- Date formats, timezones, and decimals.
- Handling of unknown or missing columns.

### 6.3. Controlled CSV Round-Trip

Suppose export/import uses a schema declaring `orderId` as text, `quantity` as integer, and `amount` as decimal. Tests must pass that schema instead of letting the importer guess types.

Property example:

```text
restored = importCsv(exportCsv(rows), schema)
assert rows_equal_by_schema(restored, rows)
```

If CSV cannot store metadata or original types, define a projection. For instance, unsupported columns may be stripped; reflect that in the expected projection and export report.

### 6.4. Testing Special Characters

Create cells containing commas, double quotes, newlines, Vietnamese diacritics, empty strings, and leading zeros. Verify that after export/import, values land in the exact right columns and rows.

Do not merely count rows. A file with the right row count but shifted columns still corrupts data.

## 7. Example 3: Decimals, Rounding, and Currencies

Converting decimals between formats can lose scale or precision. For example, `12.3400` and `12.34` share the same numeric value but differ in scale. In some systems scale is display-only; in others it signifies price or quantity precision.

### 7.1. Clarifying Scale Semantics

Determine:

- Compare by numeric value only or also scale?
- What is the maximum decimal precision?
- Half-up, half-even, truncation, or another rounding rule?
- Round per line or after summing?
- Which currency uses which precision?
- Are conversions allowed to strip trailing zeros?

### 7.2. Projection Permitting Rounding

If the contract mandates half-even rounding to two decimal places, define `P(amount)` as that exact rounding. Property:

```text
restoredAmount = decode(encode(amount))
assert restoredAmount == P(amount)
```

Do not use `abs(actual - expected) < 0.01` when the contract demands exact cent-level rounding. A 0.009 error can still be a business defect.

### 7.3. Data Cases to Generate

- Values with exact two decimal places.
- Values with trailing zeros.
- Midpoint values sitting halfway between rounding steps.
- Negative values if supported.
- Values near maximum bounds.
- Multi-line sums exposing differences between per-line and total rounding.
- Currencies with differing precisions.

### 7.4. Testing Cumulative Loss

Run single and multiple round-trips. If each conversion rounds again, values can drift over time.

For an idempotent projection `P`, expect:

```text
P(P(amount)) = P(amount)
```

After the first round-trip, subsequent cycles must not mutate the normalized value further.

## 8. Example 4: Dates, Times, Instants, and Timezones

Date-time data mixes distinct concepts: instants on a timeline, local date-times, offsets, timezones, and display formats. Round-trips must specify which quantity is preserved.

### 8.1. Preserving Instants

Example:

```text
2026-06-01T09:00:00+07:00
2026-06-01T02:00:00Z
```

Both denote the same instant. When converted to UTC and rendered back in the original offset, tests should compare instants. If the contract mandates preserving the original offset or timezone name, verify that metadata too.

### 8.2. Local Times Without Timezones

`2026-06-01 09:00` does not identify a unique instant without a timezone or offset. Never assume UTC or a default timezone without a rule.

For local time data, verify:

- Which timezone applies.
- Whether local wall-clock time is preserved or converted to an instant.
- How ambiguous or non-existent times during DST transitions are handled.
- Whether original timezone is stored for region-specific re-rendering.

### 8.3. Boundary Cases

- Just before, exactly at, and just after expiration instants.
- Start and end of day in business timezones.
- Month boundaries, year boundaries, and leap years.
- Positive and negative offsets.
- Timestamps at second, millisecond, or microsecond precision.
- Ambiguous or non-existent local times in DST zones.

### 8.4. Semantic Oracles

If the goal is preserving instants, compare epochs or normalized instants. If the goal is preserving local display time, compare local date-time and timezone per contract. Do not compare raw strings if formatting may change while the instant remains valid.

## 9. Example 5: Unicode and Text Normalization

A visible character can have multiple Unicode encodings. For instance, accented letters can be encoded as a precomposed code point or a base character plus combining diacritic.

### 9.1. Exact Round-Trip vs. Normalized Round-Trip

If the system must preserve exact code point sequences, round-trips must keep the original encoding. If the system intentionally normalizes to NFC, outputs may differ in code points yet remain equivalent under normalization rules.

Property for normalization:

```text
normalized = normalizeNfc(input)
restored = decode(encode(normalized))
assert restored == normalized
assert normalizeNfc(restored) == restored
```

If preserving display content while allowing normalization is required, compare under the defined rule. Never strip accents, alter letter case, or drop characters unless explicitly specified, as doing so alters identifiers or meaning.

### 9.2. Cases to Test

- NFC and NFD.
- Combining diacritics.
- Emoji and multi-code-point sequences.
- Non-BMP characters.
- Control characters or format-invalid characters.
- Strings with malformed byte encodings.
- Length limits measured in bytes, code points, or grapheme clusters.

### 9.3. Avoid Out-of-Contract Normalization

If identifiers are case-sensitive or carry leading zeros, do not apply case folding or numeric parsing. If search is accent-insensitive, that belongs to search indexing, not necessarily raw record storage.

## 10. Example 6: Lossy Conversions Such as Image Compression

In JPEG compression, decoding compressed images rarely reproduces every pixel of the source image. Exact round-trip identity does not apply.

### 10.1. Defining Expected Quality

Contracts must specify criteria such as:

- Dimensions and aspect ratio.
- Unchanged orientation or orientation-normalization rules.
- Supported color spaces or profiles.
- Quality thresholds using an appropriate metric.
- File size limits.
- Which metadata is kept or stripped.

Metrics may include PSNR, SSIM, or project-selected measures. Metrics and thresholds must fit display requirements; there is no universal threshold across all image types.

### 10.2. Separating Exact vs. Approximate Properties

| Property | Applicable Expectation |
|---|---|
| Width and height | Exact preservation when not resizing |
| Orientation | Preserved or normalized per contract |
| Pixels | May differ due to lossy compression |
| Visual quality | Within defined metric thresholds |
| EXIF metadata | Preserved or stripped per policy |
| File size | Not necessarily equal to original |

### 10.3. Multi-Generation Compression Tests

Repeated compression and decoding can degrade quality further. If a product promises quality only after one encode, document cycle count in tests. If workflows re-save and re-export repeatedly, test cumulative degradation and define acceptable limits.

Do not evaluate images solely by file size or a single metric while ignoring crucial properties like orientation and metadata.

## 11. Example 7: Schema Migrations and Version Compatibility

Migrations move data from an old schema to a new schema. Fields may be renamed, merged, split, or dropped. Round-tripping back to the old schema may not recover dropped data.

### 11.1. Migration Model

```text
schema v1 --migrate--> schema v2
schema v2 --read/export--> representation v1-compatible
```

If v2 adds new fields, projecting back to v1 may strip them. If v1 fields merge into v2 structures, specify what remains recoverable.

### 11.2. Per-Field Mapping Checks

| Old Schema | New Schema | Rule |
|---|---|---|
| `fullName` | `firstName`, `lastName` | Split per confirmed rule; complex names handled explicitly |
| `amountCents` | `amount` decimal | Exact unit conversion, no lost cents |
| `statusCode` | `status` enum | Map every code; unknown codes handled by dedicated rule |
| `legacyNote` | Removed | Dropped only if migration policy permits |
| Absent | `createdBy` | Default value or specified backfill source |

Never assume every full name splits cleanly into two parts. When conversions are irreversible, clarify where original info is kept or whether loss is permitted.

### 11.3. Idempotency and Repeated Migration Tests

Migrations typically must be safe to re-run or explicitly reject a second run. Tests verify the specified behavior:

- Running migration once produces valid schema and data.
- Re-running neither duplicates nor mutates data further when designed as idempotent.
- Rollbacks or compatible exports obey policy.
- Failed records are reported rather than silently skipped.
- Total record counts and referential links match mapping rules.

### 11.4. Do Not Claim Lossy Migration Is an Exact Round-Trip

If a field was removed, `v1 → v2 → v1` cannot equal original `v1`. Compare against the approved projection and separately verify fields required to remain intact.

## 12. Metamorphic Relations Related to Round-Trips

Metamorphic testing uses relations across runs when exact single-input outputs are hard to obtain. Round-trip is a common metamorphic relation.

### 12.1. Identity Relation

For lossless conversions:

```text
D(E(x)) = x
```

Examples: object serialize/parse within supported types, or lossless byte encode/decode.

### 12.2. Projection Relation

For conversions with defined loss:

```text
D(E(x)) = P(x)
```

Examples: decimal rounding, stripping fields unsupported by target format, or rule-based Unicode normalization.

### 12.3. Canonicalization Relation

For representation B having multiple valid forms:

```text
E(D(y)) = C(y)
```

`C(y)` is the canonical form. Parsing and re-serializing may standardize whitespace, key order, or formatting without altering semantics.

### 12.4. Idempotence Relation

For normalization `N`:

```text
N(N(x)) = N(x)
```

Examples: Unicode normalization, format canonicalization, or idempotent migrations. If a second pass keeps mutating data, cumulative loss or unstable logic may exist.

### 12.5. Commutativity When Contract Permits

Sometimes ordering of two independent transformations does not alter results:

```text
T1(T2(x)) = T2(T1(x))
```

For instance, trimming whitespace and normalizing independent fields may commute if definitions do not interact. Never assume commutativity blindly: rounding before vs. after summing lines yields different numbers. Test this relation only when rules confirm order is irrelevant.

### 12.6. Composition Relation

If `A → B → C` coexists with a direct conversion `A → C`, compare both paths semantically:

```text
convertAC(x) ≈ convertBC(convertAB(x))
```

Useful when replacing conversion pipelines or adding intermediate formats. If paths follow different rounding or normalization rules, define the expected relation rather than assuming strict equality.

## 13. Multi-Step Round-Trips and Cumulative Loss

A conversion pipeline may span several stages: object → JSON → message queue → database → CSV export → re-import. Each stage can preserve or transform data.

### 13.1. Verify Each Boundary

Checking only the initial input and final output makes it hard to pinpoint which stage lost data upon mismatch. Test key boundaries individually:

1. After serialization.
2. After message transport.
3. After database persistence.
4. After reading back.
5. After export.
6. After re-import.

Not every boundary needs a giant integration test when component or contract tests verify stages separately. Still, maintain end-to-end tests proving the full chain holds together.

### 13.2. Establish a Loss Budget for Approximate Conversions

For approximate transformations, define allowable error per stage and total end-to-end error. If individual stages introduce error `e_i`, do not assume total error equals the maximum single error; it depends on operations and error accumulation.

For instance, if each stage rounds to two decimal places, repeating stages can diverge from rounding once at the end. Model the exact pipeline specified by contract.

### 13.3. Compare Checkpoints

Record critical fields at every checkpoint alongside expected transformations. This pinpoints the exact boundary where unintended mutation occurred.

### 13.4. Test Multiple Cycles

Run one, two, and multiple round-trip cycles matching real usage. If projections or canonicalization should stabilize, results after the first pass must remain stable across subsequent cycles.

## 14. Designing Generators for Round-Trip Tests

Generators should emit common cases, boundary cases, and structurally tricky data. For lossy conversions, tag cases so tests know which expected projection applies.

### 14.1. Generating Data by Class

For objects:

- Minimal objects with mandatory fields only.
- Full objects with every optional field populated.
- Null, missing, and empty fields.
- Unicode strings and near-limit strings.
- Large integers and scaled decimals.
- Empty, single-element, multi-element, and duplicate-containing arrays if allowed.
- Unknown fields or extension metadata.

### 14.2. Generating Representation-Boundary Data

Examples:

- Largest integer representable exactly in the target format.
- Timestamps at maximum supported precision.
- Strings right at encoded byte limits.
- Decimals with more digits than the target format supports.
- CSV cells containing quotes, commas, and newlines.
- Images at dimension, orientation, or metadata limits.

### 14.3. Generating Invalid Data Separately

Malformed bytes, invalid schemas, missing required fields, or out-of-range values belong to a separate generator. Expected behavior may be rejection, error responses, or fallback per contract.

Do not feed corrupted data into a valid round-trip generator and treat decoder rejection as a bug. Those test categories serve distinct objectives.

### 14.4. Shrinking While Preserving Failure Conditions

If a bug triggers on combining Unicode marks, the shrinker must not strip the combining mark and make the bug vanish. If a bug depends on decimal boundary precision, shrinking must preserve proximity to the threshold. If two coupled fields trigger a failure, shrinking must preserve the needed pair.

Save both the original and shrunk inputs alongside seed, generator version, and transformations.

## 15. Frequently Overlooked Edge Cases

### 15.1. Missing, Null, and Empty

These three states can mean different things:

- Field omitted entirely.
- Field present with `null` value.
- Field present with empty string or empty collection.

Intermediate formats may collapse them. Tests must clarify which distinctions must survive and which projections are permitted.

### 15.2. Default Values

When a field is missing, a parser may assign a default. Re-serializing then emits that field with the default value. This may be valid per contract, though it is no longer a byte-for-byte round-trip.

Tests must distinguish user-supplied values from system-injected defaults if that difference matters.

### 15.3. Unknown Fields

A newer version may send fields unknown to an older version. Decoders may ignore, preserve, or reject them. If forward compatibility is required, stripping unknown fields breaks round-trips passing through older nodes.

Version-compatibility tests must specify unknown-field policies and check whether data returns intact to newer versions.

### 15.4. Ordering and Duplicates

Some formats preserve element order; some structures do not guarantee key order. Duplicate keys or duplicate headers can trigger undefined behavior. Tests must check whether parsers reject, keep first/last, or apply another rule.

### 15.5. Encoding and Newlines

UTF-8, BOM, CRLF, and LF change bytes without necessarily changing text meaning. If the contract normalizes newlines, compare post-normalization; if raw bytes must stay preserved, assert byte equality.

### 15.6. Precision and Overflow

Target formats can cap integer, decimal, or timestamp ranges. Test near-limit values and confirm systems reject or convert per rules. Never accept silent overflow or wrap-around.

### 15.7. Metadata and Provenance

Source info, author, creation time, checksums, or lineage may reside outside the main payload. If traceability is required, verify where metadata is stored and how it stays linked post-conversion.

## 16. Illustrative Test Case: Exporting and Re-Importing Customer Data

Suppose a customer object has fields:

- `customerId`: identifier string.
- `displayName`: Unicode text.
- `creditLimit`: decimal with two decimal places.
- `createdAt`: timestamp with offset.
- `middleName`: optional; may be missing, null, or string.
- `internalRiskScore`: internal field prohibited from export.

Published CSV export schema includes `customerId`, `displayName`, `creditLimit`, and `createdAt`. `middleName` follows dedicated formatting rules. `internalRiskScore` is intentionally omitted.

### 16.1. Primary Test Case

**TC-RT-CUSTOMER-01 — CSV round-trip preserves supported fields**

- **Objective:** Verify CSV export then import preserves retained fields and omits only permitted fields.
- **Sources:** Export schema, import schema, and internal-field protection policy.
- **Preconditions:** Customer fixture with leading-zero ID, Unicode name, valid credit limit, zoned timestamp, and populated `middleName`.
- **Data:** `customerId = "000045"`; `displayName` with Vietnamese diacritics; `creditLimit = 1234.50`; `createdAt` with supported offset; `middleName` containing a comma.
- **Action:** Export customer to CSV, then re-import with the exact schema.
- **Expected result:** Supported fields remain intact per type and semantic rules; `internalRiskScore` never appears; `middleName` parses intact despite its embedded comma.
- **Assertion:** `customerId` remains string `"000045"`; Unicode name matches per encoding rules; credit limit keeps value and scale per contract; `createdAt` preserves instant; `middleName` keeps content; internal field is absent from export.
- **Evidence:** Exported CSV, import schema, imported object, and field-by-field diff.
- **Limitations:** If the format cannot distinguish null from empty, confirm the permitted projection before marking the test passed.

### 16.2. Additional Variations

| Test | Data | What to Verify |
|---|---|---|
| RT-02 | `middleName` missing | Column omission or default rule |
| RT-03 | `middleName = null` | Whether null is distinguished from missing |
| RT-04 | `middleName = ""` | Whether empty string stays preserved |
| RT-05 | `customerId = "000000"` | Not inferred as integer 0 |
| RT-06 | Name with quotes, commas, and newlines | Proper CSV escaping and cell parsing |
| RT-07 | `creditLimit` at precision limit | No digits lost outside rules |
| RT-08 | Timestamp near boundary instants | Instant and offset per contract |
| RT-09 | CSV missing required header | Rejected with clear deterministic error |
| RT-10 | CSV containing unknown column | Ignored, retained, or rejected per policy |

## 17. Measuring and Reporting Round-Trip Results

Do not report a blanket "round-trip pass" for an object when several fields were ignored or left uncompared.

### 17.1. Per-Field Reporting

For every field, record:

- Whether it is mandatory to preserve, allowed to normalize, or allowed to drop.
- Comparator used.
- Actual and expected outcomes.
- Magnitude of discrepancy, if any.
- Evidence and source rule.

### 17.2. Reporting by Data Class

Explicitly state which classes were covered: typical, boundaries, Unicode, missing/null/empty, precision, unknown fields, schema versions, or invalid inputs.

### 17.3. Outcome Distinctions

- **Exact pass:** representation preserved identically per contract.
- **Semantic pass:** representation shifted while meaning held per comparator.
- **Projected pass:** loss matched the approved projection.
- **Fail:** critical information lost or mutated out of contract.
- **Blocked / needs clarification:** oracle or suitable environment missing.

Never merge projected passes into exact passes. Reports must show readers the exact strength of gathered evidence.

### 17.4. Coverage and Traceability

Link each test to:

- Requirements or acceptance criteria.
- Schema/contract version.
- Field mappings or projection rules.
- Data classes and boundaries.
- Properties or metamorphic relations.
- Execution outcomes and evidence.

When schemas change, teams can query which tests are impacted and which fields need re-review.

## 18. Common Mistakes in Round-Trip Testing

| Mistake | Consequence | Fix |
|---|---|---|
| Always comparing raw bytes or strict objects | False failures when order or format carries no meaning | Define semantic equality or canonicalization |
| Using overly loose comparators | Masks dropped fields or changed types | Compare field by field per contract |
| Assuming all conversions must be lossless | Wrong expected results for lossy formats | Define explicit projections |
| Accepting any small discrepancy | Unexpected data loss | Set grounded metrics and tolerances |
| Computing expected using SUT encoder/decoder | Shared bugs in both directions slip past | Use an independent oracle |
| Testing only one direction | Misses bugs on read-back or re-export | Test both directions when contract requires |
| Skipping multi-cycle round-trips | Misses cumulative degradation | Test idempotence and repeated round-trips |
| Ignoring missing/null/empty distinctions | Loses field semantics | Generate dedicated inputs per state |
| Neglecting leading zeros and types | Identifiers silently coerced to numbers | Declare schemas and assert types |
| Ignoring timezones | Identical strings yielding wrong instants or vice versa | Compare instants vs. local times per goal |
| Skipping Unicode cases | Broken diacritics, normalization, or lengths | Cover NFC/NFD, combining marks, and encoding cases |
| Not documenting permitted losses | Unintended loss mistaken for normal behavior | Maintain reviewed mappings and projections |
| Not saving failing inputs | Hard to reproduce bugs | Store seeds, files, payloads, and schema versions |

## 19. Round-Trip Test Design Process

1. **Identify both representations:** document source form, target form, and every conversion step.
2. **Define the input domain:** schemas, types, bounds, states, and realistic data.
3. **Build a preservation matrix:** classify every field as exact, semantic, normalized, or intentionally lossy.
4. **Define comparators or projections:** specify expected calculation independently of implementation.
5. **Define test directions:** A→B→A, B→A→B, or both.
6. **Build generators:** typical, boundary, edge, and separate invalid data.
7. **Write properties:** identity, projection, canonicalization, idempotence, or composition relations.
8. **Verify errors and side effects:** invalid data must be rejected or handled per contract without unintended side effects.
9. **Execute multiple cycles where needed:** test cumulative loss and stability.
10. **Preserve evidence:** inputs, intermediate outputs per stage, schemas, seeds, actual/expected, and versions.
11. **Assess gaps:** fields lacking oracles, unsupported formats, or ungenerated data classes.
12. **Update regression suites:** keep defect-exposing examples and corresponding mapping rules.

## 20. Pre-Finalization Round-Trip Checklist

- [ ] Source representation, target representation, and conversion chain are clearly identified.
- [ ] Data domain and schema versions are specified.
- [ ] Representational equality is distinguished from semantic equivalence.
- [ ] Every field is classified: exact, semantic, normalized, or intentionally lossy.
- [ ] All permitted information loss has an approved projection or rule.
- [ ] Comparators and oracles are independent of the implementation under test.
- [ ] Missing fields, extra fields, and unintended defaults are checked.
- [ ] Missing, null, empty, and unknown fields are accounted for.
- [ ] Types, leading zeros, decimal precision, and overflow are covered.
- [ ] Timezones, offsets, locales, and timestamp precision are covered.
- [ ] Unicode, encodings, newlines, quotes, and delimiters are covered.
- [ ] Both directions are tested when required by the contract.
- [ ] Idempotence or multi-cycle round-trips are tested if cumulative loss risk exists.
- [ ] Invalid inputs and failure side effects are tested.
- [ ] Inputs, per-step outputs, seeds, and versions are stored for reproducibility.
- [ ] Exact, semantic, projected, fail, and blocked results are reported separately.
- [ ] Tests trace back to requirements, schemas, field mappings, or risks.

Round-trip testing does not merely ask whether data returns identically to how it started. It must verify the exact kind of information preserved, proper normalization rules, and permitted losses. When equality, projections, and oracles are clearly defined, round-trip becomes a testable and traceable metamorphic relation capable of catching silent drift across serialization, persistence, import/export, time conversions, text, numbers, and schema versions.
