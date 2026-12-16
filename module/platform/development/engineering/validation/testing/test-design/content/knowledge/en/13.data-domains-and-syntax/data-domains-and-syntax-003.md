# Unicode, Combining Characters, Encoding, and Normalization

Within **VALIDATION_TESTING_TEST_DESIGN**, text data must be tested at multiple layers: bytes transmitted over the network, Unicode code point sequences processed by the program, characters perceived by the user, and business comparison rules. A word can look identical on screen yet be represented by different code point sequences. Conversely, a string may contain multiple code points while the user perceives it as a single character. If tests only perform naive string comparisons or count characters by memory length, bugs in search, login, length validation, storage, and display can easily go unnoticed.

This lesson explains the relationship between Unicode, encoding, and normalization; distinguishes bytes, code units, code points, and grapheme clusters; and shows how to build tests for accented Vietnamese text, combining characters, emojis, multi-source input data, and related security risks.

## 1. Unicode and Encoding Solve Two Different Problems

**Unicode** is the standard that assigns code points to characters and defines their representation, properties, and behavior. A code point is written as `U+` followed by hexadecimal digits, for example:

- Letter A: U+0041.
- Precomposed letter é: U+00E9.
- Combining acute accent: U+0301.
- Vietnamese letter ă: U+0103.
- Replacement character: U+FFFD.

**Encoding** (character encoding) defines how Unicode values are converted into bytes for storage or transmission. UTF-8 is a ubiquitous Unicode encoding that uses 1 to 4 bytes per Unicode scalar value.

Thus:

- Unicode answers: which characters does the string represent?
- Encoding answers: how are those characters converted into bytes?
- Normalization answers: which canonical form are equivalent code point sequences converted into for comparison or processing?

These three are related but cannot substitute for one another. Converting a string to UTF-8 does not automatically make two equivalent Unicode representations identical. Unicode normalization also cannot fix bytes that were decoded using the wrong encoding.

## 2. Distinguishing Byte, Code Unit, Code Point, and Grapheme Cluster

A common mistake is using the word "character" for different units. When designing tests, identify precisely which unit the requirement refers to.

| Unit | Meaning | Example of What to Check |
|---|---|---|
| Byte | Unit of stored or transmitted data | UTF-8 payload size |
| Code unit | Unit of a language/runtime's internal encoding | JavaScript uses UTF-16 code units |
| Code point | A Unicode code value | U+00E9 or U+1F600 |
| Grapheme cluster | Unit closely matching one user-perceived character on display | Letter with combining marks or family emoji |

An accented letter may consist of a single precomposed code point or a base letter plus combining marks. An emoji may consist of multiple code points joined by zero-width joiner (ZWJ) control characters. Consequently, the counts of bytes, code units, code points, and grapheme clusters can all differ.

### Example: The Letter é

The letter é can be represented in two ways:

| Representation | Code Point Sequence | UTF-8 |
|---|---|---|
| Precomposed form | U+00E9 | C3 A9 |
| Base letter e plus combining acute accent | U+0065 U+0301 | 65 CC 81 |

Both strings may render identically, yet their bytes and code point sequences differ. Direct binary comparison can produce different outcomes if the system has not normalized or applied appropriate comparison rules.

### Examples: Emoji and Grapheme Clusters

- An emoji with a skin tone may consist of a base emoji plus a modifier.
- Country flags are typically represented by two Regional Indicator code points.
- A family emoji can consist of multiple base emojis, ZWJ characters, and other components.
- A letter with combining diacritics can consist of a base letter and one or more combining marks.

Users generally regard each of these sequences as one displayed character, even though internally it spans multiple code points and bytes.

### Do Not Use One Length Metric for Every Purpose

In JavaScript, a string's `length` property counts UTF-16 code units. Calling `Array.from` on a string typically splits by code point, yet still does not count grapheme clusters. Counting user-perceived characters requires a Unicode-aware grapheme segmenter, such as `Intl.Segmenter` in supported environments.

Example:

~~~js
const text = "e\u0301";

console.log(text.length);                 // UTF-16 code units
console.log(Array.from(text).length);     // Unicode code points

const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

console.log([...segmenter.segment(text)].length); // Grapheme clusters
~~~

Do not assume these three results are equal. Tests must clarify whether a requirement like "maximum 20 characters" counts bytes, code points, or grapheme clusters.

## 3. UTF-8 and the Encode/Decode Pipeline

UTF-8 encodes a Unicode scalar value into 1 to 4 bytes. Code points in the surrogate range U+D800 to U+DFFF are not Unicode scalar values and cannot be directly encoded into a valid UTF-8 byte sequence.

Examples:

| Character | Code Point | UTF-8 Bytes |
|---|---|---|
| A | U+0041 | 41 |
| Precomposed é | U+00E9 | C3 A9 |
| ă | U+0103 | C4 83 |
| 😀 | U+1F600 | F0 9F 98 80 |

The processing pipeline typically looks like:

~~~text
Unicode text in program
          |
          v
        Encode
          |
          v
      UTF-8 bytes
          |
   Transmit / store
          |
          v
      UTF-8 bytes
          |
          v
        Decode
          |
          v
Unicode text in program
~~~

If both sides agree on UTF-8 and the data is valid, encoding and decoding must preserve the exact code point sequence. If the wrong encoding is used, text can turn into mojibake—for example, Vietnamese text turning into garbled characters.

### Round-Trip Testing

For valid data, verify:

1. Encode the Unicode string into UTF-8 bytes.
2. Decode the bytes using UTF-8.
3. Compare the result with the input string according to the system's normalization policy.
4. Inspect the actual stored or transmitted bytes when the contract requires encoding verification.

Round-trip encoding does not test normalization by itself. If the input is in NFD, proper UTF-8 encoding/decoding preserves NFD; it does not automatically convert it to NFC.

### Invalid Bytes and Replacement Characters

Malformed UTF-8 byte sequences may be rejected by the decoder or replaced with U+FFFD depending on the decoding mode. These two behaviors have different consequences:

- **Strict decoding:** Rejects invalid data, appropriate when the contract requires valid text input.
- **Replacement decoding:** Substitutes malformed byte sequences with U+FFFD, which may suit certain display or data recovery flows.

Tests must verify the exact policy. Do not silently replace malformed bytes with a replacement character if the system is required to preserve data integrity or reject bad input.

### BOM and Protocol Boundaries

UTF-8 data may begin with a byte order mark (BOM), represented as `EF BB BF`. Some formats or tools permit a BOM, while some protocols do not expect it in payloads. Clarify:

- Whether a BOM at the start of a file is accepted.
- Whether the BOM is stripped on read or retained as content.
- How a BOM in the middle of text is handled.
- Whether reading and writing components behave consistently.

Do not blindly strip every U+FEFF character inside content unless specified by requirements, as its position and role can vary.

## 4. Combining Characters and Vietnamese Diacritics

A combining mark is a code point that combines with a preceding character or base sequence according to Unicode rules. In Vietnamese, tone marks and diacritics can be represented by precomposed characters or by a base character followed by combining marks.

For example, the letter ế can exist in precomposed form or be represented by the letter e plus appropriate combining marks. Both forms may be canonically equivalent yet have different code point sequences.

Key points to keep in mind:

- A grapheme can consist of a base character and multiple combining marks.
- Combining marks follow canonical ordering rules; some sequences may be reordered during normalization.
- Not every combination has a single precomposed code point.
- Fonts and text renderers can affect how marks appear, yet identical rendering does not prove identical underlying data.
- A standalone combining mark may render abnormally or fail to attach to the expected letter.

### Vietnamese Test Data to Include

Do not test only ASCII letters or precomposed Vietnamese characters. Include:

- Precomposed accented letters: ắ, ằ, ẵ, ặ, ế, ề, ễ, ệ.
- Equivalent sequences built from base characters and combining marks.
- Letters with multiple combining marks.
- Leading or standalone combining marks.
- Strings with repeated combining marks.
- Strings with combining marks in different orders that are equivalent under canonical ordering.
- Strings mixing Vietnamese with Latin letters, digits, whitespace, and punctuation.

Expected results must rely on the agreed normalization and validation policy, not solely on screenshots.

## 5. What Is Unicode Normalization?

Unicode normalization is the process of transforming strings into a standard form defined by Unicode Standard Annex #15. Its goal is to ensure equivalent representations map to a consistent form for comparison, storage, or processing.

There are four primary normalization forms:

| Form | Name | Characteristics |
|---|---|---|
| NFC | Normalization Form C | Canonical decomposition followed by canonical composition where possible |
| NFD | Normalization Form D | Canonical decomposition |
| NFKC | Normalization Form KC | Compatibility decomposition followed by canonical composition where possible |
| NFKD | Normalization Form KD | Compatibility decomposition |

### Canonical Equivalence

Two canonically equivalent strings represent the same abstract content under Unicode rules even if their code point sequences differ. For example, precomposed é and letter e plus combining acute accent are canonically equivalent.

NFC is commonly used when a composed canonical form is needed for storing or comparing text. NFD transforms characters into decomposed form. Which form to pick depends on the contract, storage engine, search behavior, and interoperability across components.

### Compatibility Equivalence

Compatibility normalization also folds formatting differences that Unicode defines as compatible. For example:

- Fullwidth letters can map to standard Latin letters.
- Some ligatures can decompose into multiple letters.
- Certain superscript digits can map to regular digits.

NFKC and NFKD can discard formatting distinctions or presentational semantics. Therefore, compatibility normalization should not be applied unconditionally to all display text, legal documents, passwords, or content where character form carries meaning.

## 6. Choosing NFC, NFD, NFKC, or NFKD

No single normalization form fits every case. Choose based on business objectives and the data contract.

| Objective | Consideration | Things to Confirm |
|---|---|---|
| Comparing canonically equivalent text | NFC or NFD | Do participating systems share the same policy? |
| Storing text in standard composed form | NFC | Must the original sequence be preserved for auditing? |
| Search or compatibility matching | Consider NFKC/NFKD | Which visual differences are allowed to collapse? |
| Display names or user-generated content | Preserve original content; optionally build a separate canonical form | Are spelling and presentation preservation required? |
| Identifiers needing stable comparison | Published canonicalization policy | Are case folding, script restrictions, or security rules also needed? |
| Passwords | Per published authentication policy | Is normalization applied before hashing/verification? |

NFC is not synonymous with lowercase. NFKC is not synonymous with dangerous-character filtering. Normalization also does not replace validation, escaping, or authorization checks.

### JavaScript Example

~~~js
const composed = "\u00E9";
const decomposed = "e\u0301";

console.log(composed === decomposed); // false
console.log(composed.normalize("NFC") === decomposed.normalize("NFC")); // true
console.log(composed.normalize("NFD") === decomposed.normalize("NFD")); // true
~~~

This snippet illustrates comparing two strings after applying the same normalization form. In production systems, the normalization form must be consistent across input, storage, search, and comparison points.

## 7. Normalization Is Not Case Folding

Normalization handles Unicode representations under canonical or compatibility equivalence. Case folding is a transformation for case-insensitive comparison under Unicode rules.

These two operations are different:

- NFC does not convert uppercase to lowercase.
- Locale-based lowercase is not always equivalent to Unicode case folding.
- Some case-folding mappings expand one character into multiple characters.
- Casing rules can depend on language or locale.

For example, the letter I in Turkish has distinct uppercase/lowercase pairs. If a product needs case-insensitive comparison for international identifiers, choose an appropriate case-folding rule and explicitly test locale-specific or locale-independent policies.

If a requirement merely says "case-insensitive", clarify:

- Is Unicode default case folding or a locale-specific rule used?
- Is normalization performed before case folding?
- Is the original value stored or the canonical value?
- Does it apply to all fields or only selected identifiers?

Do not merge lowercase, case folding, and normalization into a single vague step without understanding the contract.

## 8. Where Should Normalization Be Applied in the Data Flow?

A consistent policy must define the boundaries:

1. **Input:** Data received from UI, API, file import, or external systems.
2. **Decode:** Bytes decoded using the declared encoding with a clear error policy.
3. **Validation:** Checking syntax, value domains, lengths, and allowed characters.
4. **Canonicalization:** Normalizing according to field-specific rules.
5. **Comparison and lookup:** Applying the same policy used for stored data.
6. **Storage:** Recording the original value, canonical value, or both as required.
7. **Output:** Serializing/encoding per contract without unintended transformations.

Reference diagram:

~~~mermaid
flowchart TD
    A[Bytes from UI, API, or file] --> B[Decode using declared encoding]
    B --> C{Valid bytes?}
    C -- No --> D[Reject or handle per policy]
    C -- Yes --> E[Validate syntax and data domain]
    E --> F[Normalize per field policy]
    F --> G[Case folding if required by contract]
    G --> H[Compare, lookup, or check uniqueness]
    H --> I[Store original/canonical per policy]
    I --> J[Encode output per contract]
~~~

The exact order between validation and normalization depends on requirements. For instance, if a length rule applies to grapheme clusters after normalization, normalize before counting. If invalid bytes must be rejected before any transformation, apply strict decoding before validation. Document this ordering in the test case.

### Normalize at One Point or Multiple Points?

Every component does not necessarily have to normalize independently. You can choose an authoritative canonicalization boundary, with downstream components adhering to the normalized contract. However, ensure that:

- No write path bypasses the canonicalization step.
- Lookups use the same rules as writes.
- External services know which representation they receive.
- Legacy data is handled when policies change.
- Repeated normalization with conflicting policies does not occur across layers.

## 9. Testing Equality, Search, and Uniqueness

Normalization commonly affects three critical behaviors:

### Equality Comparison

If business rules treat two canonically equivalent forms as the same content, tests must verify that comparisons match after normalization. Conversely, if business rules must distinguish character forms with separate meaning, tests must verify that the system preserves that distinction.

### Search

Search may use normalization so users can find content entered in either precomposed or decomposed form. However, accent-insensitive search, case-insensitive search, and compatibility equivalence are distinct policies. Do not assume NFC strips accents or enables accent-insensitive search.

Tests should clarify:

- Is search accent-sensitive?
- Is it case-sensitive?
- Is canonical normalization applied before indexing?
- Is compatibility mapping used?
- Does ranking change when input is in NFD?

### Identifier Uniqueness

If two canonically equivalent strings are treated as the same username or identifier, uniqueness checks must apply the same canonicalization policy. Normalizing only in the UI while skipping normalization in the API or database can allow duplicate records from a business perspective.

Also test concurrency: two requests creating the same identifier using two canonically equivalent representations can arrive simultaneously. Uniqueness must be enforced at the authoritative storage layer, not solely by a pre-write check.

## 10. Unicode Data Length and Limits

Length requirements must explicitly state the counting unit:

- UTF-8 bytes: suited for payload limits or byte-bounded storage columns.
- Code points: suited when business rules count Unicode code values.
- Grapheme clusters: better suited when limiting user-perceived characters.
- UTF-16 code units: may be a technical limit of an API or runtime, which must be stated clearly.

For example, an emoji sequence may render as one symbol yet span many code points and many UTF-8 bytes. If the UI allows up to 20 user-perceived characters, counting bytes or code units may reject valid input prematurely.

### Length Test Suite

For a limit `L` in the specified unit, test:

| Case | Objective |
|---|---|
| `L - 1` units | Value just below limit |
| `L` units | Exact limit |
| `L + 1` units | Exceeds limit |
| ASCII string | Simple baseline |
| Precomposed Vietnamese string | Test accented characters |
| NFD Vietnamese string | Test combining marks |
| Single emoji | Test code point outside BMP |
| Emoji with modifier or ZWJ | Test multi-code-point grapheme |
| Mixed string | Test consistency |

Expected results must record both the measurement unit and when measurement occurs (e.g., before or after normalization), rather than merely stating "maximum 20 characters".

## 11. Security Risks and What Normalization Does Not Solve

Normalization unifies certain equivalent representations, yet it does not guarantee that two visually similar strings represent the same identifier.

### Confusables

Characters from different scripts can look nearly identical, such as Latin and Cyrillic letters. Normalization does not automatically collapse all confusables into one character. If identifiers require anti-spoofing protection, implement dedicated script policies, confusable detection, or display rules.

### Invisible and Control Characters

A string may contain zero-width characters, bidirectional (bidi) controls, variation selectors, or formatting characters. Some serve legitimate linguistic or emoji roles; others can be abused to craft misleading display names.

Do not mechanically strip all invisible characters. Clarify:

- Which fields permit formatting characters.
- Which fields allow only a restricted set of scripts/characters.
- Which characters must be rejected, preserved, or flagged with warnings.
- How raw values are logged and audited without exposing sensitive data.

### Not a Replacement for Escaping and Validation

Normalization does not prevent SQL injection, XSS, command injection, or parsing bugs. Data must still be validated against domains and encoded/escaped for its output context.

Do not use normalization to "sanitize" data and assume safety. Authentication, authorization, escaping, and output handling must still be executed properly.

## 12. Common Mistakes When Handling Unicode

1. **Confusing encoding with normalization.** Valid UTF-8 does not mean a string is in NFC.
2. **Comparing raw bytes without considering canonical equivalence.** Visually identical strings can have different bytes.
3. **Treating `.length` as visible character count.** Code units, code points, and grapheme clusters can differ.
4. **Testing only precomposed characters.** Missing combining marks and inputs from external systems.
5. **Applying NFKC to all text.** Compatibility normalization can erase meaningful distinctions.
6. **Treating lowercase as normalization.** Case folding and normalization are distinct transformations.
7. **Inconsistent normalization across layers.** UI, API, imports, and database may create or query different representations.
8. **Undefined invalid-byte policy.** Decoders may reject or substitute U+FFFD, causing silent data loss.
9. **Assuming normalization prevents homograph spoofing.** Lookalike characters from different scripts retain distinct code points.
10. **Normalizing passwords without a policy.** Changing handling can lock users out or alter secret semantics.
11. **Failing to test uniqueness under concurrency.** Pre-write checks do not replace atomic constraints.
12. **Not recording Unicode or library versions.** Segmentation, character properties, and mappings can change across Unicode data versions.

## 13. Recommended Test Suite for Unicode and Normalization

A baseline suite can be organized into groups:

| Group | Data or Operation | Verification Target |
|---|---|---|
| Basic UTF-8 | ASCII, Vietnamese, emoji | Correct encode/decode and data preservation |
| Malformed bytes | Invalid UTF-8 sequences | Reject or replace per policy |
| Canonical equivalence | NFC and NFD of same text | Consistent comparison/storage/lookup per policy |
| Compatibility | Fullwidth, ligatures, superscripts | Collapse only when policy permits |
| Combining marks | Standalone marks, multiple marks, varied ordering | Proper validation, normalization, and display |
| Graphemes | ZWJ emoji, flags, modifiers | Count and truncate using the right unit |
| Case folding | Upper/lowercase and special locales | Comparison follows rules |
| Uniqueness | Equivalent representations submitted concurrently | No duplicate identifiers if policy treats them as one |
| Search | NFC/NFD queries | Consistent results per search policy |
| Security | Confusables, bidi, zero-width | Enforce identifier and display policies |
| Interoperability | UI, API, import, database, export | No unintended transformation or data loss outside contract |

### Example Test Case: Canonical Comparison

~~~text
ID: TC-UNI-001
Objective: Two canonically equivalent representations are compared consistently
Preconditions:
  - The name field is specified to use NFC normalization before comparison.
Input:
  - String A: U+00E9.
  - String B: U+0065 U+0301.
Action:
  - Submit A and B through the same comparison or identifier-creation API.
Expected Result:
  - Both values yield the same canonical key under the NFC policy.
  - If uniqueness is checked, the second request is handled as a duplicate identifier.
  - Raw data is preserved or discarded according to the published storage policy.
Evidence:
  - Values received at the API boundary.
  - Canonical key or lookup result via a supported channel.
  - Uniqueness constraint outcome.
~~~

### Example Test Case: Grapheme Limit

~~~text
ID: TC-UNI-002
Objective: Length limit measured by grapheme clusters
Preconditions:
  - The description field allows at most 5 grapheme clusters.
  - Policy specifies counting after NFC.
Input:
  - String of 5 graphemes, including Vietnamese characters using combining marks.
Action:
  - Submit the string to the description field.
Expected Result:
  - Data is accepted if other conditions pass.
  - String is processed per NFC policy.
  - Adding a sixth grapheme causes the system to reject or apply the published truncation rule.
Evidence:
  - Stored/read-back value.
  - Grapheme count from a compliant segmenter.
  - Validation response.
~~~

### Example Test Case: Invalid UTF-8 Bytes

~~~text
ID: TC-UNI-003
Objective: Handle invalid UTF-8 sequences under strict policy
Preconditions:
  - API accepts raw byte payloads and contract requires valid UTF-8.
Input:
  - Payload containing an invalid UTF-8 byte sequence.
Action:
  - Send the payload directly as bytes.
Expected Result:
  - Request is rejected per contract.
  - Content replaced with U+FFFD is not silently stored.
  - No business side effects occur.
Evidence:
  - API response.
  - Object state after the request.
  - Safe log or parsing error code per contract.
~~~

These examples must be adapted to product policy. In particular, do not assume every name field, password, or free-text field uses the same normalization form or length-counting unit.

## 14. Traceability and Change Management

When a Unicode policy changes, teams must know which components and tests are affected. Trace along the chain:

**Data requirement → Encoding/normalization policy → Data field → Test case → Observation point → Evidence**

Record:

- Data field and intended use.
- Accepted boundary encoding.
- Malformed-byte and BOM handling policy.
- Normalization form, timing of application, and library/Unicode version if required.
- Case folding, locale, and script rules.
- Length measurement unit.
- Storage policy for raw and canonical values.
- Search and uniqueness rules.
- Test cases and legacy data requiring migration.

When upgrading a runtime, Unicode library, database, or collation, re-evaluate related tests. Version updates can change character properties, grapheme segmentation, comparisons, or normalization outcomes in certain edge cases.

## 15. Checklist Before Finalizing Test Design

- [ ] Bytes, code units, code points, and grapheme clusters are distinguished.
- [ ] Input and output encodings are clearly specified.
- [ ] UTF-8 round-trip and malformed-byte tests are included.
- [ ] BOM and U+FFFD replacement policies are clarified.
- [ ] Vietnamese data with combining marks is included in the test suite.
- [ ] Normalization form is chosen according to field purpose.
- [ ] Canonical equivalence and compatibility equivalence are not confused.
- [ ] Case folding is defined separately from normalization.
- [ ] Length rules state both measurement unit and measurement timing.
- [ ] Comparison, search, and uniqueness apply consistent policies.
- [ ] Confusables, bidi controls, and invisible characters are handled per policy.
- [ ] Normalization is not treated as a substitute for validation or escaping.
- [ ] UI, API, import, storage, and export layers have been reviewed.
- [ ] Relevant Unicode or library versions are documented when needed.

## 16. Practice Exercise

An application allows users to create a Vietnamese display name up to 30 characters long and a unique account name. Users can submit input from a web browser, mobile app, or import file.

Perform the following:

1. Determine whether the 30-character limit should count bytes, code points, or grapheme clusters, and state your rationale.
2. Create an NFC/NFD pair for an accented Vietnamese name.
3. Choose appropriate normalization forms for the display name and the account name key.
4. Clarify whether case folding is used and which locale rule applies.
5. Write tests for malformed UTF-8 bytes, combining marks, emojis, fullwidth characters, and strings with invisible characters.
6. Design a test submitting two canonically equivalent account names concurrently to verify uniqueness.
7. Decide whether original input must be retained for display or audit purposes.
8. Build a verification matrix across UI, API, import, database, and export to ensure a unified policy.

**Self-assessment criteria:** Tests distinguish encoding from normalization; use the right counting unit; do not apply compatibility folding unless permitted; enforce consistent comparison and uniqueness; handle invalid data per contract; and explicitly address confusables and control characters.

Unicode, encoding, and normalization directly govern how text is entered, transmitted, stored, compared, and displayed. When tests distinguish data units accurately, specify clear normalization policies, and cover Vietnamese representations, combining marks, and multi-code-point sequences, teams can uncover subtle data defects and maintain consistent behavior across systems.
