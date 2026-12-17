# Testing Unicode, encoding, and normalization

Input testing cannot rely solely on strings visible in the user interface. A text value can have multiple byte representations or multiple code point sequences while still rendering identically. Transport layers and parsers can also decode the same data in different ways. If the gateway, framework, application, and data store do not agree on interpretation, security checks may run on one value while the final operation uses another.

Testing Unicode, encoding, and normalization helps uncover those discrepancies before they lead to validation bypasses, authorization bugs, injection, XSS, path traversal, identifier collisions, or data leaks. In the input/output security module, the goal is to verify that data is decoded strictly per protocol, normalized according to the field's contract, checked against the actual value that will be used, and encoded appropriately for the output context.

## 1. Layers of representation to distinguish

A string can be viewed across several distinct layers:

1. **Bytes:** the actual data transmitted over the network, stored in a file, or received from a device.
2. **Encoding:** the rule mapping bytes to characters, such as UTF-8.
3. **Code points:** the Unicode value of each character in the string.
4. **Grapheme clusters:** the unit users generally perceive as a single visible character; may consist of multiple code points.
5. **Protocol representation:** percent-encoding in URLs, JSON escapes, HTML character references, or multipart encoding.
6. **Field canonical form:** the representation defined by the application for comparing and processing a specific type of data.

These layers must not be conflated. Two strings can look identical yet have different bytes; two different byte sequences can decode into strings with equivalent meaning; and two Unicode-equivalent strings can still differ under application business rules.

For example, the character `é` can be represented by one code point `U+00E9` or by two code points `U+0065` and `U+0301`. Both forms typically display the same, yet their UTF-8 bytes differ. If one service compares the first form while another stores the second, uniqueness, allowlist, or authorization checks can become inconsistent.

## 2. Unicode normalization and choosing a canonical form

Unicode provides normalization forms to handle strings with equivalent representations under Unicode rules. Common forms include:

| Form | General meaning | Use cases and caveats |
|---|---|---|
| NFC | Canonical decomposition followed by canonical composition. | Often suitable for text identifiers needing a stable representation; must be applied consistently on creation, storage, and lookup. |
| NFD | Canonical decomposition into decomposed form. | Useful for certain text processing; do not choose as storage form if the system specifies another form. |
| NFKC | Compatibility decomposition followed by canonical composition. | Can collapse multiple compatibility characters into the same form; use only when business logic intentionally accepts semantic changes or loss of character distinctions. |
| NFKD | Compatibility decomposition. | Can be useful for auxiliary search or matching; should not be used by default as the primary identifier value. |

NFC and NFD handle canonical equivalence. NFKC and NFKD also apply compatibility equivalence, which can erase meaningful distinctions in some systems. Therefore, NFKC should not be applied globally to all inputs. For instance, presentation symbols, full-width characters, or special characters can be transformed into different forms.

The normalization rule must be selected per field semantics:

- For user-chosen usernames or identifiers, NFC may be specified and applied before uniqueness checks, storage, and lookup.
- For technical codes, enums, or reference IDs, prefer a narrow character set and published comparison rules.
- For internationalized domain names, use a suitable IDNA library and align versions and processing rules across services.
- For passwords, opaque tokens, cryptographic keys, signatures, or binary data, do not silently normalize, trim, or change case unless explicitly required by the protocol.
- For free-form text content, the original input may be preserved while producing an auxiliary normalized form only for search or comparison; do not alter user-supplied source data.

Normalization does not solve every Unicode problem. It does not eliminate homoglyphs, automatically handle all control characters, or prove two visually identical display names belong to the same person. Separate policies are required for invisible characters, bidirectional control characters, zero-width characters, and confusing display-name rules.

## 3. Protocol-specific encoding and decoding

Encoding defines rules for converting data between representations. Each protocol has its own syntax and parser; a generic decoding chain should not be applied to all input types.

| Data source | Appropriate parser or processing step | Bugs to test for |
|---|---|---|
| JSON HTTP body | Verify Content-Type/charset, then use a JSON parser. | Malformed JSON escapes, invalid UTF-8 bytes, excessive nesting, duplicate keys. |
| URL path | Use the designated router or URL parser; handle percent-encoding per path component. | Double encoding, encoded separators, invalid escapes, differences between proxy and application. |
| Query string or form-urlencoded | Use the corresponding query/form parser. | Plus signs, invalid percent-encoding, duplicate parameter names, charset handling. |
| HTML | Let the HTML parser handle character references; encode data at the output sink. | Repeated entity decoding, parser differentials, inserting data into the wrong context. |
| Multipart upload | Use a multipart parser and enforce size limits. | Malformed headers or boundaries, unusual file names, invalid charset. |
| Text files | Select charset per contract or trusted metadata; decode strictly. | Invalid byte sequences, unexpected BOMs, files declaring fake charsets. |
| Message queues | Use the schema and encoding published in the message contract. | Producer/consumer version mismatch, legacy data, differing parsers. |

Key rules:

- Decode protocol-layer encoding only at the designated component. Do not repeatedly decode a value until it no longer contains escape markers.
- Do not manually decode data and then pass it to a parser that decodes the same layer again.
- Reject invalid byte sequences if the contract requires valid UTF-8; do not silently replace bad bytes with replacement characters and continue security checks.
- Do not guess charsets arbitrarily when the protocol or contract already specifies one.
- Distinguish URL percent-encoding from HTML entities and JSON escapes. Each form must be processed by its corresponding parser.
- Preserve raw bytes when verifying signatures, MACs, or hashes defined over wire bytes. Do not normalize before verification if the protocol signs raw bytes.

A common point of confusion is the plus sign. In `form-urlencoded` data, `+` usually represents a space; in a URL path, `+` is normally a literal plus character. Using the wrong parser alters the data. Tests must include the same character across paths, queries, and forms to ensure the application applies each component's exact rules.

## 4. Defining a contract for each field

Before writing tests, document how the application handles each field. A minimal contract should state:

1. Data kind: free text, identifier, file name, URL, password, token, or binary data.
2. Input encoding: e.g., strict UTF-8, or a specific protocol format.
3. Normalization: NFC, none, or another rule with business justification.
4. Comparison rules: case-sensitive or case-insensitive, case folding or not, trimming or not.
5. Allowed characters: allowlist, length limits, and rules for control characters.
6. Behavior on malformed data: reject, controlled error, or defined replacement policy.
7. Stored representation: keep original bytes, store canonical string, or store both original and auxiliary canonical form.
8. Output handling: serializer or output encoding required for HTML, JavaScript, URL, JSON, SQL, shell, or logs.

Individual services should not decide normalization or decoding independently. If multiple services process the same identifier, all must use the same rules and library versions or have contract tests proving compatibility.

## 5. Essential Unicode test cases

Do not test only a few common Vietnamese characters. The test suite should include these groups:

| Group | Example test data | What to verify |
|---|---|---|
| Precomposed and combining characters | `U+00E9` vs. `U+0065 U+0301`; Vietnamese accented letters in NFC/NFD. | Normalization outcome, uniqueness, and consistent lookup. |
| Non-BMP characters | Emojis or characters with code points above `U+FFFF`. | No splitting surrogate pairs; lengths and limits computed in the specified unit. |
| Combining marks | A base character followed by multiple combining marks. | Code point count limits, rendering, and handling of unusually long sequences. |
| Homoglyphs | Visually similar Latin, Cyrillic, or Greek characters. | Do not treat normalization as anti-spoofing; verify naming policies and alerts. |
| Invisible characters | Zero-width joiner/non-joiner, zero-width space, and directional controls. | Allow/reject policy, rendering, comparison, and logging. |
| Whitespace and newlines | Space, tab, CR, LF, non-breaking space, and Unicode space variants. | Trimming, limits, line parsing, and log injection prevention per contract. |
| Compatibility characters | Full-width forms, ligatures, or compatibility variants. | NFKC applied only when the field policy permits it. |
| Null and controls | NUL and control characters allowed or forbidden by protocol. | Rejected or handled properly; no unintended string truncation downstream. |
| Bi-directional controls | Text directionality control characters. | Safe display, warnings, and no misleading reviews or logs. |
| Very long strings | Strings with many code points or combining marks. | Size limits, processing time, and avoiding excessive resource consumption. |

String length must be clearly defined. Systems may count UTF-8 bytes, code points, UTF-16 code units, or grapheme clusters; these counts are not identical. If the UI limits visible characters while the backend limits bytes, tests must verify both limits and ensure error messages are unambiguous.

## 6. Multi-layer encoding and decoding tests

For each protocol, build tests for valid data, malformed data, and representations open to differing interpretations:

- Valid UTF-8 at length boundaries and with multi-byte characters.
- Truncated UTF-8, invalid continuation bytes, overlong encodings, surrogate encodings, or code points beyond the Unicode range.
- Presence or absence of BOM per contract.
- Valid percent-encoding, incomplete escapes, encoded separators, and multi-layer encoded sequences.
- Valid JSON escapes, Unicode escapes, invalid surrogate pairs, and truncated JSON.
- Named and numeric HTML character references, missing semicolons, or multi-layer encoded references.
- Header-declared charset mismatching actual bytes.
- Multipart data with file names containing Unicode, separators, or invalid bytes.

For example, a URL test may compare:

~~~text
Input path: /files/report%20final.txt
Expected decoded path: /files/report final.txt

Input path: /files/%2Fprivate
Expected: follow the documented path-decoding policy; reject if encoded separators are forbidden

Input path: /files/%252e%252e%252fsecret
Expected: do not decode repeatedly; reject ambiguous or forbidden encoded traversal forms
~~~

Expected outcomes must follow the router and application contract. Do not use a single test case to assume all URL parsers handle encoded slashes identically; instead, identify the parser in use, proxy settings, and the behavior guaranteed at each boundary.

For UTF-8, distinguish invalid data from valid but rare data. Systems should not reject valid Unicode characters simply because test fixtures only use ASCII. Conversely, invalid byte sequences must not be silently accepted and interpreted differently by another library.

## 7. Testing normalization, validation, and authorization on the same value

A common bug is normalizing at one step while using the original value at another. For example, an application normalizes a username to check an allowlist, then queries the database with the unnormalized string. Or it checks permissions on one path while the filesystem operation uses a path that is decoded or normalized again.

Tests must verify:

- Values are normalized before uniqueness or allowlist checks per contract.
- The value used for authorization is the same canonical value used to access the resource.
- No downstream parser re-decodes or re-normalizes in a way that alters meaning.
- Stored data and lookup queries share the same normalization rules.
- Two representations defined as equivalent cannot accidentally create two separate identifiers.
- Two representations defined as distinct are not merged by overly broad normalization.
- Forbidden values are rejected consistently across APIs, message consumers, file uploads, and background jobs.

For passwords, tokens, and signatures, tests must verify that the application preserves the exact value per protocol. If the system accidentally trims or normalizes them, two distinct secrets can collapse into one value or signature verification can fail.

## 8. Testing parser differentials across components

A parser differential occurs when two components interpret the same data differently. This is a risk at boundaries between CDNs, reverse proxies, WAFs, API gateways, frameworks, applications, queues, and databases.

Examples to test:

- The proxy URL-decodes once, while the application decodes a second time.
- Gateway and backend pick different values when a query has duplicate parameters.
- One JSON parser keeps the first duplicate key while another keeps the last.
- One component replaces invalid UTF-8 bytes with a replacement character while another rejects them.
- One service applies Unicode NFC normalization while another does not.
- Windows and Linux interpret slashes or paths differently.
- One layer treats `+` as a space while another preserves `+`.

Set up integration tests to send the same fixture through the entire chain of components and record the value after each boundary. Compare parse results, canonical values, validation decisions, and the final resource accessed. If components cannot align, designate one parser as authoritative and reject ambiguous representations before forwarding.

~~~mermaid
flowchart LR
    A[Fixture bytes] --> B[Proxy / WAF]
    B --> C[Gateway]
    C --> D[Application parser]
    D --> E[Canonical value]
    E --> F[Validation and authorization]
    F --> G[Resource operation]
    B -. compare .-> H[Test recorder]
    C -. compare .-> H
    D -. compare .-> H
    E -. compare .-> H
    G -. compare .-> H
~~~

The test recorder should collect only synthetic or masked data; never write real secrets into test logs.

## 9. Testing output after normalization

Normalization is not output encoding. A normalized string can still contain quotes, angle brackets, control characters, or user-controlled content. Therefore, normalized strings must be tested when emitted to each sink:

| Sink | Test to perform |
|---|---|
| HTML text | Strings containing angle brackets, ampersands, quotes, and Unicode must render as text. |
| HTML attributes | Unicode values and quotes must not break out of the attribute or alter DOM structure. |
| JavaScript | Data must not be concatenated directly into source code; verify serializers and data-passing mechanisms. |
| URLs | Encode per component; verify scheme, host, and separators after parsing. |
| JSON | Serializer produces valid JSON, round-trips per schema, and leaks no sensitive fields. |
| SQL | Use parameter binding; Unicode must not alter query structure or cause unintended matching. |
| Shell/process | Pass arguments separately; Unicode and whitespace cannot become flags or new commands. |
| Logs | CR/LF, control characters, and directional controls cannot forge log entries or mislead readers. |

Do not store an HTML-escaped string and reuse it inside JSON or URLs. Encoding must happen at the point of output for the specific context. Tests should verify both visible output and the actual structure produced by the target parser.

## 10. Property-based testing and fuzzing

Fixed test suites are useful for known cases, but Unicode has a vast representation space. Property-based testing and fuzzing help generate additional random strings, combining marks, non-BMP characters, escapes, and invalid bytes.

Properties worth checking:

1. **Normalization idempotence:** normalizing an already-normalized value again must yield the same result for the chosen algorithm and version.
2. **Canonical equivalence:** strings defined as canonically equivalent by Unicode must produce the same NFC form when the contract uses NFC.
3. **Round-trip encoding:** for valid Unicode strings, encoding and decoding with the same charset must recover the exact string per contract.
4. **Strict invalid-input handling:** invalid byte sequences must be rejected consistently, never silently replaced in one layer and accepted in another.
5. **No double-decoding:** parsers must not turn an already-decoded layer into new syntax through uncontracted repeated decoding.
6. **Stable authorization target:** the checked resource identifier must be the exact identifier used in the final operation.
7. **Bounded resource use:** long strings or many combining marks must not cause parsers to exceed resource limits.
8. **Context-safe output:** after serialization or encoding, data remains data in the target context without creating extra nodes, attributes, or executable syntax.

Fuzz tests should run with limits on time, memory, and input size. Save seeds and reproducible fixtures for every bug found. Do not use production data containing secrets or personal information as a corpus unless properly anonymized and approved.

## 11. Fixtures and automated test examples

A fixture suite can be organized by case and expected outcome:

~~~yaml
cases:
  - id: unicode-canonical-equivalence
    field: username
    input_forms:
      - codepoints: ["U+00E9"]
      - codepoints: ["U+0065", "U+0301"]
    normalization: NFC
    expected: same_canonical_value

  - id: password-preserved
    field: password
    input_forms:
      - value: "example with significant spaces"
    normalization: none
    expected: preserve_exact_value

  - id: malformed-utf8
    field: display_name
    input_bytes: "invalid-utf8-fixture"
    charset: UTF-8
    expected: reject

  - id: url-decode-once
    field: resource_path
    input: "/docs/%252e%252e%252fprivate"
    expected: reject_ambiguous_or_forbidden_form
~~~

This is an illustrative structure; the test runner must construct real byte fixtures rather than using descriptive strings in place of invalid bytes. In particular, not all invalid byte sequences can be represented as valid Unicode strings and expected to be handled identically by decoders.

Example pseudocode for a normalization test:

~~~text
test "username canonical equivalence":
    composed = decodeUtf8(bytesForCodePoints(U+00E9))
    decomposed = decodeUtf8(bytesForCodePoints(U+0065, U+0301))

    canonicalA = normalizeNFC(composed)
    canonicalB = normalizeNFC(decomposed)

    assert canonicalA == canonicalB
    assert accountLookup(canonicalA) == accountLookup(canonicalB)
~~~

Password tests must reflect the opposite contract:

~~~text
test "password is not silently normalized":
    supplied = exactInputBytes()
    storedVerifier = passwordVerifierFor(supplied)

    assert verifyPassword(supplied, storedVerifier)
    assert normalizationPolicyForPassword == "none"
~~~

Do not store real passwords in fixtures or logs. Use synthetic data and verify through test-oriented verification APIs.

## 12. Controlling the test environment and completion criteria

Encoding and normalization tests can yield different results if environments use different Unicode versions, IDNA libraries, parsers, or operating systems. For repeatability:

- Record versions of the runtime, Unicode library, URL/JSON parsers, and IDNA library.
- Pin critical dependency versions or run compatibility tests when upgrading.
- Run tests across supported operating systems, especially when handling file names and paths.
- Use fixtures specifying code points, input bytes, charset, and expected results.
- Separate unit tests for normalization from integration tests through proxies, gateways, and backends.
- Save fuzz test seeds and failure artifacts to reproduce fixes.
- Test valid cases as well to prevent overly strict controls from breaking normal Unicode data.

A test suite is well-grounded when it demonstrates that:

- Charset and decoding rules are applied exactly once at designated boundaries.
- Unicode normalization is chosen per field rather than applied blindly.
- Validation and authorization operate on the same canonical value as the final operation.
- Parsers across components do not create conflicting interpretations, and ambiguous cases are rejected.
- Valid data is preserved per contract; malformed data is consistently rejected.
- Output encoding is still applied per sink after all normalization steps.
- The test suite is repeatable and contains no real secrets or personal data.

## 13. Review checklist

- [ ] Bytes, charsets, code points, grapheme clusters, and canonical forms are clearly distinguished.
- [ ] Each field has an explicit normalization policy.
- [ ] NFKC or global case folding is not applied without business justification.
- [ ] Passwords, tokens, signatures, and opaque data are preserved per protocol.
- [ ] Malformed UTF-8, BOMs, and charset mismatches have explicit tests.
- [ ] URL, JSON, HTML, and multipart use protocol-appropriate parsers; no repeated decoding.
- [ ] Tests cover NFC/NFD, non-BMP characters, combining marks, homoglyphs, and invisible characters.
- [ ] Length is verified in the specified unit.
- [ ] Proxy, gateway, and backend have parser differential tests.
- [ ] Authorization and final operations use the same normalized resource identifier.
- [ ] Output encoding is tested separately for HTML, JavaScript, URL, JSON, SQL, shell, and logs.
- [ ] Property-based tests or fuzzing exist with resource limits and reproducible fixtures.
- [ ] Unicode/parser library versions are recorded and tested upon upgrades.

Testing Unicode, encoding, and normalization must verify the entire path from incoming bytes to the value used and the data emitted. When representation contracts are explicit, parsers are consistent, and tests cover equivalence classes, encoding errors, and cross-component discrepancies, applications reduce the risk of validation bypass, injection, XSS, and improper resource handling.
