# Testing Double Encoding and Canonicalization Mismatch

Output testing must verify that data is interpreted accurately at the final receiver. A string may pass through multiple layers of encoding, decoding, parsing, and normalization before being rendered or used to access a resource. If the producer encodes once, the gateway decodes, the consumer decodes again, or two components normalize using different rules, the final value can differ from the validated value. Such discrepancies can lead to XSS, injection, path traversal, allowlist bypasses, authorization flaws, or data corruption.

Double encoding occurs when an already encoded value is treated as raw data and encoded an additional layer, encoding the escape sequences themselves. Canonicalization mismatch happens when components disagree on how to convert representations into a canonical form or compare differing forms. The two phenomena are related but distinct: double encoding is a layer-mismatch bug between representations, whereas canonicalization mismatch can occur even without encoding twice—for example, when two parsers treat delimiters or Unicode differently.

The goal of testing is to establish clearly:

- Whether the initial value is raw bytes or an already decoded string.
- Which component owns responsibility for encoding, decoding, parsing, and canonicalization.
- How many times each encoding layer is processed.
- Which value is used for validation, authorization, and the final operation.
- That output is encoded for the exact target context without being re-encoded or decoded by downstream layers.

## 1. Distinguishing Encoding, Decoding, and Canonicalization

Each operation plays a distinct role:

| Concept | Purpose | Examples | Risk When Misused |
|---|---|---|---|
| Encoding | Represent data according to a protocol or context's syntax. | URL percent-encoding, HTML entity encoding, JSON serialization. | Encoding for the wrong context or repeatedly alters data. |
| Decoding | Restore data according to a specified encoding layer. | Decoding percent-encoding in URL paths or parsing JSON escapes. | Repeated decoding can turn data into new syntax or delimiters. |
| Parsing | Interpret the structure of a format. | URL parser, HTML parser, JSON parser, multipart parser. | Different parsers may interpret the same input differently. |
| Canonicalization | Convert defined equivalent representations into a single canonical form. | Unicode NFC for identifiers; resolving paths per filesystem rules. | Divergent normalization causes checks and operations to use different values. |
| Validation | Verify a value is permitted by schema and business rules. | Resource ID allowlists, URL scheme checks, length limits. | Validating non-canonical forms can miss equivalent representations. |
| Output encoding | Ensure data is treated purely as data in the target sink. | HTML-escaping text, JSON serializers, passing process arguments separately. | Context-mismatched encoders can lead to injection or XSS. |

No single encode or decode function is safe across all formats. HTML entities, URL percent-encoding, JSON escapes, and JavaScript string escaping follow different rules. A string safely encoded for HTML text is not necessarily safe for HTML attributes, JavaScript, URLs, or CSS.

## 2. How Double Encoding Happens

Double encoding typically arises when a processing layer receives an already encoded string, treats it as raw data, and encodes it again. For instance, a percent character in a percent-encoded URL has an escape prefix; if the entire string is percent-encoded a second time, the percent sign of the earlier escape gets encoded too. When a downstream layer decodes once, the result reverts only to the previously encoded state rather than the original value.

Common causes include:

- A producer encodes data before storage, and the consumer treats the stored value as a raw string and encodes it again.
- A framework automatically encodes URL parameters, while the application manually encodes them before calling the framework.
- Middleware decodes one layer, and then a controller or library decodes again.
- A service stores HTML entity-encoded text, and the template engine encodes it again on render.
- JSON data is serialized and then serialized again into a JSON string containing JSON.
- One layer encodes path segments while another encodes the entire URL as a single string.

Double encoding is not always a bug. A protocol may legitimately wrap an encoded string inside an outer layer, such as JSON containing a URL. What matters is that the contract explicitly defines which layer wraps which and consumers decode strictly to that structure. Bugs happen when layers fail to distinguish raw data from encoded data or decode speculatively.

### 2.1 Example with URL Percent-Encoding

Suppose a value containing a space is placed in a URL path. One pass of encoding produces the percent-encoded form. If the application encodes the entire encoded string again, the percent sign itself gets encoded. A consumer decoding once receives a string still containing escapes rather than the original value.

~~~text
Raw segment:       report final.txt
Encoded once:      report%20final.txt
Encoded again:     report%2520final.txt
Decode once:       report%20final.txt
Decode twice:      report final.txt
~~~

If the gateway inspects the string after one decode while the backend decodes a second time, the two layers can disagree on the resource name. Test at the real boundary of the URL parser and router, not merely by calling decode functions in isolation.

### 2.2 Example with HTML Entities

When text is encoded for an HTML text context, ampersands and angle brackets are represented as HTML character references. If one layer encodes before saving and a template engine auto-encodes on render, users may see literal entity strings instead of intended characters. Conversely, if a layer decodes entities after rendering or before a different sink, data can become markup.

Tests must distinguish:

- Raw text passed to the template engine and auto-escaped exactly once.
- Pre-HTML-encoded text handled under an explicit separate contract without implicit re-encoding or decoding.
- Permitted HTML content passing through a dedicated sanitizer and rendered in the proper context.
- HTML entities never used as a secrecy mechanism; users can read and decode them.

### 2.3 Example with Nested JSON

An API may return a JSON object where the application serialized an inner object into a string and placed it inside another JSON field. This can be valid design if the schema specifies that field as JSON text. However, if a consumer expects an object, it may parse the wrong number of times or handle escape sequences differently.

Testing must confirm the schema at each layer: whether the outer response is a JSON object or JSON string, whether child fields are strings or objects, and which parser is responsible for parsing the inner layer. Never repeatedly parse a field simply because it looks like JSON.

## 3. Canonicalization Mismatch Between Components

Canonicalization mismatch arises when two components receive the same input yet produce different canonical forms. Frequent causes include:

- Differing counts of percent-decoding or HTML entity decoding.
- Differing Unicode normalization, case folding, or whitespace handling rules.
- Differing parsing of URL paths, queries, duplicate parameters, or encoded delimiters.
- Differing treatment of forward/backslashes, single/parent dot segments, and filesystem symlinks.
- Differing charsets or handling of malformed byte sequences.
- Differing JSON parsing for duplicate keys, large numbers, or unusual data types.
- Differing rules for hostname normalization, IDNA, trailing dots, or ports.

For example, a WAF inspects a path after one decode and sees no directory traversal segment. The backend decodes again and the router resolves the path to a different resource. Another example is a gateway checking the first query parameter while the backend uses the last value when a parameter is repeated. In both cases, controls at the earlier layer no longer apply to the value actually used.

### 3.1 Validating One Value, Using Another

This is the core flaw to detect:

1. The system receives an input representation.
2. One component normalizes or decodes it for validation.
3. Another component parses or decodes it again.
4. The value used to access the resource differs from the validated value.

To prevent this, store and pass a clearly typed canonical value after parsing. Authorization and the final operation must use the exact validated identifier. Never reconstruct paths, URLs, or resource identifiers from raw strings in a later step.

## 4. Defining a Representation Contract per Boundary

Before testing, document the data contract across producer, proxy, gateway, consumer, and sink:

| Contract Element | Questions to Answer |
|---|---|
| Data type | Is the value bytes, text, URL, path segment, JSON object, or JSON string? |
| Charset | UTF-8 or another charset? Are invalid bytes rejected or handled by a defined rule? |
| Encoding | Which encoding layer is applied and by which component? |
| Decoding | Which component decodes that layer? Is single-pass handling guaranteed? |
| Parser | Which library or framework parses the format? Are configurations consistent? |
| Canonicalization | Which canonical form applies to this field? Does it depend on OS or library version? |
| Validation | Which form does validation run on? Which value is used after validation passes? |
| Authorization | Which principal and resource identifier are checked for permissions? |
| Output sink | Does data enter HTML text, attribute, URL, JavaScript, JSON, SQL, shell, or logs? |
| Errors | How are ambiguous data, encoding errors, or parser failures rejected? |

Never tag a string with a vague flag like "safe" or "encoded." If state tracking is needed, use types or variable names that indicate exact context, such as `rawBytes`, `parsedUrl`, `canonicalPath`, and `htmlText`. An HTML-encoded value must never be treated as URL-encoded or JavaScript-safe.

## 5. Double Encoding Testing Workflow

Testing can be structured into the following steps:

1. **Identify entry points:** record exact input bytes or strings, `Content-Type`, charset, and protocol.
2. **Trace each layer:** identify every component that encodes, decodes, and parses; record the value after each boundary in the test environment.
3. **Construct paired test data:** include raw, encoded-once, encoded-twice, malformed escapes, and contract-equivalent representations.
4. **Define expected outcomes:** specify which values must parse, be accepted, be rejected, or remain unchanged.
5. **Verify validation:** confirm allowlists, schemas, and bounds run against the canonical value that will actually be used.
6. **Verify authorization:** confirm the same validated resource identifier is used in the final operation.
7. **Inspect the sink:** observe the DOM, actual URL, JSON object, parameterized query, or process arguments.
8. **Verify error handling:** ambiguous or badly encoded data must fail safely without falling into a less controlled branch.

In integration tests, record representations at boundaries using synthetic fixtures. Avoid logging real tokens, passwords, or personal data. Test logs should note clearly whether a value is raw bytes, a parsed string, or a canonical form so the observation tool itself does not introduce an extra encoding layer.

## 6. Double Encoding Test Matrix

A baseline matrix should cover both valid encodings and repeated representations:

| Layer | Test Cases | What to Verify |
|---|---|---|
| URL percent-encoding | Raw segment, encoded once, encoded twice. | Router processes the exact contract-defined pass count; no unintended decoding. |
| URL delimiters | Slash, backslash, and encoded delimiters. | Gateway and backend agree on path; forbidden forms are rejected. |
| HTML entities | Raw text, entity-encoded text, multi-layer entity encoding. | Templates encode once; entities never decode into unintended markup. |
| JSON | Object, JSON string, nested JSON string. | Schema governs parse count; no speculative repeated parsing. |
| Unicode | NFC/NFD and strings with compatibility characters. | Services apply identical canonicalization rules for the field. |
| Form/query | Plus signs, percent-encoding, duplicate parameters. | Query parser and backend select the same value or reject ambiguous parameters. |
| Charset | Valid UTF-8, invalid bytes, mismatched declared charset. | Strict and consistent decoding behavior. |
| Filesystem paths | Parent dot segments, cross-platform separators, symlinks. | Path resolution and containment checks run on the exact final value. |

Each test case should store inputs as exact bytes or explicit representations rather than merely a printable string. For Unicode, store code points or byte fixtures. For URLs, specify whether the target is a path or query component. For HTML, specify whether the sink is a text node, attribute, or script data block.

## 7. URL and Path Traversal Testing Examples

URL paths frequently traverse reverse proxies, gateways, routers, and filesystems. These layers may decode or normalize paths under different rules. Tests must cover:

- Path segments containing spaces and Unicode characters.
- Valid percent escapes and incomplete escapes.
- Percent-encoded delimiters.
- Multi-encoded sequences that decode into dots or separators.
- Single dots and parent directory segments.
- Backslashes on operating systems that treat them as separators.
- Absolute paths, drive prefixes, and UNC paths if running on applicable platforms.
- Symlinks or filesystem changes between validation and file open.

Example test fixtures:

~~~text
Case A
Input: /documents/annual%20report.pdf
Expected: one URL parse produces the documented path segment

Case B
Input: /documents/%252e%252e%252fprivate.txt
Expected: reject ambiguous or forbidden encoded traversal; never decode repeatedly

Case C
Input: /documents/%2Fprivate.txt
Expected: behavior matches the router contract; reject if encoded separator is disallowed
~~~

Do not check only the decoded string. Resolve the path using filesystem APIs and confirm it stays inside the allowed root directory. Avoid string-prefix comparisons for containment checks. For uploads or archives, also check symlinks, absolute paths, and decompressed size limits.

## 8. HTML and XSS Testing Examples

HTML entity encoding is applied per context. Tests should verify:

- Text nodes display characters literally without creating extra elements or attributes.
- HTML attributes preserve structure and cannot break out of quotes.
- URLs inside attributes have their schemes validated prior to HTML encoding.
- Data is not inserted into event handlers or inline scripts via string concatenation.
- Auto-escaping template engines do not receive pre-encoded data as raw text without an explicit contract.
- No entity-decoding step runs after data enters the DOM in a way that turns text into markup.

For example, if a comment field is stored as raw text, each render must use template auto-escaping or DOM text APIs. Never store pre-HTML-escaped text and reuse it across multiple distinct sinks. If the product allows user-formatted HTML, use a dedicated allowlist sanitizer; encoding does not replace sanitization for permitted HTML content.

Tests should inspect both the rendered DOM and the initial HTML response. A string may look normal visually in a browser while the response still hides secrets or dangerous markup in an unseen area.

## 9. Testing JSON and Nested Data

Double serialization can turn an object into an escaped JSON string. This can be valid when the schema specifies JSON text, yet dangerous if consumers speculatively parse it again.

Tests must verify:

- Response `Content-Type` and charset.
- Schema type of each field: object, array, number, or string.
- JSON serializer and parser used at each layer.
- Behavior with duplicate keys, Unicode escapes, unpaired surrogates, and deep nesting.
- No string field is parsed again unless specified by contract.
- Internal objects containing secrets or out-of-scope fields are never serialized.
- When JSON is embedded inside HTML script data, handle the embedding context explicitly; JSON serialization alone does not guarantee safety across all HTML positions.

A round-trip test must confirm that the object after serialize-then-parse is schema-equivalent, rather than merely comparing JSON strings. Key ordering and whitespace can change without altering object semantics, whereas duplicate keys or type changes can alter interpretation.

## 10. Testing Unicode and Charset Mismatches

Canonicalization mismatches also arise when layers disagree on charset or normalization:

- Producer sends UTF-8 while the gateway interprets another charset.
- One component replaces invalid bytes with replacement characters while another rejects them.
- Producer normalizes to NFC while the consumer keeps NFD or applies NFKC.
- One service trims Unicode whitespace while another preserves it.
- One layer case-folds identifiers while another is case-sensitive.
- IDNA or hostname handling differs by version between proxy and application.

Tests must use real byte fixtures for invalid encodings, code point fixtures for normalization, and cross-service contract tests. For identifiers, verify uniqueness and authorization on the unified canonical form. For passwords, tokens, signatures, and opaque data, never normalize or trim outside protocol rules.

Normalization does not eliminate homoglyphs or all invisible characters. If the application must prevent confusing display names, test permitted-character policies and display rules separately; do not expect NFC/NFKC to solve the whole problem.

## 11. Verifying the Validated Value Is the Used Value

A critical check is confirming zero divergence between the validated value and the acted-upon value:

1. Capture raw input at the first boundary.
2. Parse and canonicalize using published rules.
3. Validate the canonical value.
4. Perform authorization on the same resource identifier.
5. Pass that exact value to the database, filesystem, or upstream.
6. Confirm no downstream layer decodes, normalizes, or transforms it further.

Using distinct data types helps prevent mixing up `RawInput`, `ParsedValue`, and `CanonicalResourceId`. Avoid passing raw strings back into resource-access APIs after validating a derived value.

For SQL, use prepared statements so data remains a parameter; never rely on canonicalization to prevent SQL injection. For shells, pass executables and arguments separately via process APIs; never concatenate command strings. For URLs, use standard parsers and check individual components. For filesystems, resolve paths with platform APIs and then verify containment.

## 12. Property-Based Testing and Fuzzing

Double encoding and canonicalization mismatches have too many permutations to enumerate manually. Property-based testing and fuzzing help generate escape sequences, Unicode characters, invalid bytes, and multi-layer representation combinations.

Useful properties:

- **Encode/decode round-trip:** for valid data under a given charset and protocol, encoding and decoding once restores the value per contract.
- **No repeated decoding:** a parser layer never re-decodes data already processed by an upstream parser.
- **Normalization idempotence:** canonicalizing an already canonicalized value again leaves the canonical form unchanged under the chosen algorithm.
- **Canonical equivalence:** representations defined as equivalent by contract yield the exact same canonical value.
- **Invalid encoding rejection:** malformed byte sequences are rejected consistently across components.
- **Stable authorization target:** the checked resource identifier equals the identifier used in the final operation.
- **Context-safe output:** encoded data introduces no new syntax in the target sink.
- **Bounded resource use:** deeply nested strings or heavy escaping never trigger decode loops or unbounded resource consumption.

Fuzzers must enforce size, time, and memory limits. Save seeds and reproducible fixtures for every failure. Never use production secrets or personal data in a fuzz corpus unless anonymized and approved.

## 13. Integration Testing Matrix

| Flow | Failure to Simulate | Evidence to Collect |
|---|---|---|
| Browser → CDN → gateway → API | Proxy and backend decode a different number of times. | Path after each parser, final route, and validation decision. |
| Producer → queue → consumer | Producer sends encoded data; consumer encodes/decodes again. | Schema version, byte payload, parsed value, and canonical value. |
| Form → controller → database | Plus signs, duplicate parameters, or mismatched charsets. | Parsed parameters, query values, and accessed rows. |
| Upload → archive extractor → filesystem | Entry path contains separators or multi-layer traversal segments. | Resolved path, root containment, and actual created files. |
| User text → template → DOM | HTML entities encoded/decoded multiple times. | HTML response, text nodes, and post-render DOM structure. |
| Object → JSON → HTML hydration | JSON serialized as a string and parsed repeatedly. | Data types at each layer and fields actually transmitted. |

Integration tests should run using the exact proxy, framework, parser, and OS versions deployed in production. Testing a single decode function in isolation is insufficient to prove end-to-end consistency.

## 14. Diagnosing and Fixing Failing Tests

When a mismatch is detected, locate the first component that alters the value outside the contract:

1. Compare input bytes with the string after the first decode.
2. Identify which parser or middleware automatically decodes, normalizes, or canonicalizes.
3. Check whether the framework automatically encodes URLs, HTML, or JSON.
4. Compare gateway, reverse proxy, and application configurations.
5. Verify validation and authorization use the same canonical value.
6. Inspect the final sink to see how data is parsed or displayed.
7. Fix ownership of decoding/encoding or the parser contract, then add a regression fixture.

Never patch by adding another decode or encode call in an arbitrary spot. Localized workarounds can make one flow work while introducing mismatches for another consumer. Fix the contract at the proper boundary, eliminate duplicate operations, and use standard parsers/serializers.

## 15. Review Checklist

- [ ] Each encoding layer has a single clearly responsible component.
- [ ] Already encoded data is not re-encoded unless the contract specifies an outer wrapper layer.
- [ ] Repeated speculative decoding or decode-until-clean loops are never used.
- [ ] URLs, HTML, JSON, and multipart payloads use protocol-appropriate parsers.
- [ ] Gateway, proxy, and backend share consistent canonicalization rules.
- [ ] Validation runs on the exact canonical value that will be used.
- [ ] Authorization and the final operation use the same resource identifier.
- [ ] Unicode normalization and charset rules are explicit per field.
- [ ] Passwords, tokens, signatures, and opaque data are not normalized outside protocol rules.
- [ ] Output encoding happens at the sink for the exact target context.
- [ ] Tests cover raw, encoded-once, encoded-twice, malformed, and parser-differential cases.
- [ ] Integration tests cover proxies, gateways, consumers, and filesystems where applicable.
- [ ] Fuzzing has resource limits and saves reproducible failure fixtures.
- [ ] Test logs contain no real secrets and distinguish raw/parsed/canonical states.

Testing double encoding and canonicalization mismatch must trace data along the entire path from producer to consumer and final sink. When decode counts, parsers, canonical forms, validation, and actual usage align, applications reduce the risk of one layer checking one value while another acts on a different one.
