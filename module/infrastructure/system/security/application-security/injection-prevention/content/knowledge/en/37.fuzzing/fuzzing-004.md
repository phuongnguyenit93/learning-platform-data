# Encoding fuzzing — testing encoding and decoding discrepancies to prevent injection

> **Chapter:** Fuzzing  
> **Lesson:** Encoding fuzzing  
> **Scope:** Application Security — Injection Prevention  
> **Focus:** Testing untrusted data as it is **encoded, decoded, normalized, parsed, stored, and reinterpreted** across multiple layers. The goal is to uncover discrepancies that can turn data into executable syntax or cause security controls to disagree about a value.

## Learning objectives

After this lesson, you will be able to:

1. Define **encoding fuzzing** and distinguish it from random byte fuzzing, grammar fuzzing, property-based testing, and load testing.
2. Map the **data transformation chain** from wire bytes to Unicode strings, URLs/paths, JSON, HTML/DOM, SQL/NoSQL, shells, LDAP/XPath, templates, logs, and LLMs.
3. Build corpora covering **valid/invalid UTF-8, percent encoding, HTML entities, Unicode normalization, double encoding, control characters, and delimiters**.
4. Write **test oracles** for security invariants: rejecting on parse disagreement, no double-decoding, preserving structural boundaries, not altering identity/authorization, and preventing unintended syntax execution.
5. Use **differential fuzzing, metamorphic testing, boundary tests, and stateful fuzzing** to detect discrepancies across gateway–app–database–browser.
6. Build illustrative harnesses using **Python/Hypothesis, JavaScript/Vitest or fast-check, and Go fuzzing** with bounded data, iterations, and timeouts.
7. Capture and shrink failures into **minimal reproducers**, classify false positives, and turn them into CI regression tests.
8. Plan safe fuzzing in test environments without turning the fuzzer into a DoS or running dangerous data against production.

## 1. What is encoding fuzzing?

**Encoding** is a way of representing data under a set of rules; **decoding** converts that representation into another form. In web applications, the same character sequence may pass through many steps:

```text
HTTP bytes
  -> HTTP content decoding / URL parsing
  -> UTF-8 or another character decoder
  -> JSON/XML/form parser
  -> Unicode normalization and business validation
  -> storage and transport
  -> SQL/HTML/JavaScript/CSS/LDAP/path interpreter
```

**Encoding fuzzing** intentionally generates variants across these steps to verify whether components **interpret the same value identically and enforce the same policy**.

For example, consider an API expecting a path segment as data:

```text
uploads/reports/2026
```

A client may send separators literally, percent-encoded, or wrapped in another encoding layer. If the gateway checks **before decoding**, while the application **decodes once more** and joins it into a file path, the rule "must not contain path separators" may no longer hold at the sink.

**The goal of fuzzing is not to craft the weirdest payload possible**, but to pinpoint where an invariant breaks, using a small and repeatable case.

## 2. Relationship to injection prevention

Injection occurs when untrusted data is treated by an interpreter as a **command, query, template, markup, or special syntax**.

Encoding confusion is a common root cause because two components process data differently:

- A filter inspects a **not-yet-decoded** string.
- A downstream parser **decodes/normalizes** and sees a new delimiter.
- A backend properly encodes a string for JSON yet embeds it directly into HTML.
- A server-HTML-encoded value is decoded into text by the browser, then fed back into `innerHTML` by JavaScript.
- Unicode normalization alters an identifier's representation after uniqueness/permission checks ran.
- Path APIs on different OSes accept separators or Unicode filenames under different rules.
- A validator counts code points while the database limits bytes, causing unexpected errors or truncation.

**Fuzzers hunt for discrepancies in representation and meaning.** Ultimate protection still relies on safe APIs: SQL parameter binding, argv arrays, context-aware output encoding, allowlists, authorization, and limits.

## 3. How does general fuzzing differ from encoding fuzzing?

| Technique | Data generated | Primary focus |
| --- | --- | --- |
| Random byte fuzzing | Arbitrary bytes | Crashes, parser robustness |
| Grammar-aware fuzzing | Grammar-valid structures | Parser states, deep nesting |
| Boundary fuzzing | Values near thresholds | Off-by-one, overflow, length mismatches |
| Property-based testing | Many inputs satisfying constraints | Data/logic invariants |
| **Encoding fuzzing** | Representation variants of same/different values | Decode order, canonicalization, context confusion |
| Differential fuzzing | One input across multiple implementations | Parser disagreements |
| Metamorphic fuzzing | One input and related transformations | Consistency and invariants |
| Stateful fuzzing | Sequences of encode/store/read/render operations | Second-order injection and policy drift |

Encoding fuzzing can combine with other techniques. For instance, a **grammar-aware JSON generator** creates strings with Unicode escapes, then **differential testing** compares how the gateway and app interpret the value.

## 4. Core concepts: bytes, code units, code points, and graphemes

A "character" can be measured in multiple units:

| Unit | Example and meaning |
| --- | --- |
| **Bytes** | UTF-8 can take 1–4 bytes for a single Unicode scalar value |
| **UTF-16 code units** | Non-BMP emoji usually occupy two code units |
| **Unicode code points** | `😀` is one code point |
| **Grapheme clusters** | One user-perceived cluster, potentially spanning multiple code points |
| **Escaped representation length** | JSON `\uXXXX` or URL `%XX` has more representation characters than decoded data |

Example:

```text
Text:              é
NFC code points:   U+00E9
NFD code points:   U+0065 U+0301
UTF-8 NFC bytes:   C3 A9
UTF-8 NFD bytes:   65 CC 81
```

Two Unicode representations can render similarly yet differ in byte sequences and lengths. Fuzzers should check:

- Which normalization rule applies.
- Whether it applies **before or after validation**, and before or after lookup/permissions.
- Whether API/database/index comparisons match.
- Whether entities are unintentionally merged or split.

**Do not auto-normalize all data types**: passwords, signatures, tokens, opaque IDs, and bytes used for HMAC verification require dedicated contracts.

## 5. Model of transition points

```mermaid
flowchart TD
  A[Raw HTTP bytes] --> B[Transport decoding / decompression]
  B --> C[URL / content-type parser]
  C --> D[Unicode decoding]
  D --> E[JSON / XML / form parsing]
  E --> F[Normalization + type/grammar validation]
  F --> G[Business logic / AuthZ]
  G --> H[Storage / queue / cache]
  H --> I{Output sink}
  I --> J[SQL/NoSQL bound query]
  I --> K[HTML text/attribute encoder]
  I --> L[Fixed process argv]
  I --> M[LDAP/XPath safe API]
  I --> N[Template / LLM tool policy]
  O[Encoding fuzzer + oracles] -.-> C
  O -.-> D
  O -.-> F
  O -.-> I
```

For each arrow, ask:

1. Is the data **bytes or a Unicode string**?
2. Does that step decode, normalize, case-fold, trim, or strip?
3. Does any step **repeat decoding** already handled by an earlier layer?
4. Do the validator and sink use the same representation?
5. If representations differ, is re-validation run after transformation?
6. Does the post-parse value carry the right **type**, **purpose**, **provenance**, and **authorization**?
7. Does the test observe actual parser results rather than only comparing raw strings?

## 6. Core principle: canonicalization is a contract, not a string-filtering trick

**Canonicalization** picks one permitted representation for a data type, such as NFC for display names or a consistent format for identifiers.

A sound pipeline typically:

1. Parses and decodes per a **published protocol** at an explicit boundary.
2. Checks encoding validity; chooses rejection or replacement based on justified policy.
3. Normalizes **only if the field requires it**, never universally.
4. Validates type, length, grammar, canonical form, and authorization.
5. Ensures no downstream layer unexpectedly re-decodes or alters meaning.
6. Chooses a safe output API/encoder when handing off to the target interpreter.

You cannot blindly mandate "decode once" across all protocols, because JSON parsing, URL parsing, and HTML parsing occupy **distinct syntax layers**. The true principle is that **each layer parses strictly once per contract**, without unintended second decodes.

### Testable invariant

```text
If field is an opaque identifier:
  validate(canonical_value)
  -> lookup(canonical_value)
  -> authorize(canonical_value)
  -> store(canonical_value)

Forbidden:
  validate(raw_value)
  -> decode_or_normalize_again()
  -> lookup(different_value)
```

Discrepancies between the validated representation and the consumed representation are a primary target of encoding fuzzing.

## 7. Which classes belong in a fuzzing corpus?

Build a small, auditable corpus containing these groups:

| Group | Harmless example | What to observe |
| --- | --- | --- |
| Plain ASCII | `report-2026` | Baseline |
| Reserved separators | `a/b`, `a?b`, `a&b` | Grammar boundaries |
| Percent encoding | `a%2Fb`, `a%20b` | URL decode path |
| Repeated percent encoding | `a%252Fb` | Double-decoding |
| Plus/space | `a+b`, `a%20b` | Form vs URI semantics |
| HTML entities | `&lt;b&gt;` | Entity decoding then reparsing |
| JSON Unicode escapes | `\u0061` | String decode before validation |
| NFC/NFD | `é` / `e◌́` | Normalization equality |
| Compatibility forms | Full-width/compatibility characters | NFKC surprises |
| UTF-8 malformed bytes | Isolated continuation byte | Reject/replacement policy |
| BOM | UTF-8 BOM prefix | Parser compatibility |
| Controls | NUL, LF, CR, TAB, bidi markers | Logs, headers, validators |
| Boundary length | max−1, max, max+1 | Bytes vs code points |
| Mixed case | ASCII/Unicode case variants | Casefold identifiers |
| Double representation | Entity inside JSON inside HTML | Multiple interpreter boundaries |

A **structured corpus** outperforms millions of random bytes because every sample tests a specific hypothesis.

## 8. Setting budgets so the fuzzer does not become a DoS

Encoding fuzzing can produce unexpectedly long inputs when repeating encodings, decompressing, or inserting Unicode combining marks. Enforce **hard limits**:

- Examples/iterations per test.
- Byte length per input, before/after decoding/decompression.
- Encode/decode nesting depth, e.g., at most 2–3 in tests.
- Unicode code point/grapheme counts.
- JSON key/item counts and parser nesting.
- Total duration per case and per suite.
- Memory/process limits and concurrency.
- Harness access levels to network/files/databases.
- Log volume and crash artifact counts.
- Total seed corpus size after minimization.

Do not run unbounded fuzzing against production APIs, shared tenants, or external services without explicit permission/scope. Use an **isolated test environment**, mock side effects, local temp paths, and synthetic accounts.

**Fuzzing must verify defenses, never inadvertently disable customer-serving systems.**

## 9. Valid and invalid UTF-8

UTF-8 defines strict byte sequence rules; a decoder may:

- **Strictly reject** invalid sequences.
- **Replace** malformed data with `U+FFFD` (replacement character).
- Permit non-standard or legacy behavior (treat as a red flag).

Classes to test:

- ASCII bytes.
- Two/three/four-byte valid sequences.
- Truncated multibyte sequences.
- Lone continuation bytes.
- Overlong representations (invalid under standard UTF-8).
- Byte sequences representing surrogate code points (invalid).
- Byte sequences above `U+10FFFF`.
- NUL and valid control characters with dedicated policies.
- BOM and with/without BOM per file/content type.
- Input files declaring a charset different from actual bytes.

### Invariant

```text
If the endpoint declares strict UTF-8:
  Invalid UTF-8 bytes must be rejected before use.

If the endpoint permits replacement:
  Parser, validator, lookup, and output must all see the replaced version.
```

Never silently apply "ignore errors" when a value is an identifier/tenant/resource path. Dropping bad bytes can collapse two distinct inputs into the same value, causing collisions or policy bypasses.

## 10. Unicode normalization: NFC, NFD, NFKC, and NFKD

Unicode defines four normalization forms:

- **NFC:** canonical composition.
- **NFD:** canonical decomposition.
- **NFKC:** compatibility decomposition + composition.
- **NFKD:** compatibility decomposition.

NFKC can turn compatibility characters (such as full-width forms) into standard ones. That may be a **business requirement** for search, yet can alter identity/permissions if applied at the wrong time.

```python
import unicodedata

left = "\u00e9"
right = "e\u0301"

assert left != right
assert unicodedata.normalize("NFC", left) == (
    unicodedata.normalize("NFC", right)
)
```

### Fuzzing normalization

- Generate canonically equivalent pairs.
- Generate compatibility variants where policy permits/forbids NFKC.
- Check length before/after normalization.
- Check database uniqueness on canonical values.
- Check whether downstream steps normalize **again**.
- For identifiers, compare `authorize` and `lookup` results.
- For passwords/opaque tokens, verify the system **does not alter bytes** unless specified by contract.

**Do not use visual similarity as a universal equality rule.** Homoglyph/confusable characters require dedicated product policies, typically separate from standard Unicode normalization.

## 11. Case folding and case-insensitive comparisons

Runtimes/databases can differ in:

- Locale-dependent `lowercase`.
- Unicode `casefold`.
- Database/index collations.
- Normalization before/after case mapping.
- IDNA hostname canonicalization.
- Filesystem case sensitivity.

Python example:

```python
assert "Straße".casefold() == "strasse"
assert "Straße".lower() != "strasse"
```

If an application authorizes against a lowercased identifier while the database unique index compares under a different collation, two values can be treated as identical or distinct depending on the layer.

### Questions the fuzzer should ask

1. Is the field a **human-readable name** or an **opaque key**?
2. Is case-insensitive matching allowed?
3. Is the rule applied uniformly during register/login/lookup/authorize?
4. Is the collation version/platform-dependent?
5. Can it lead to duplicate accounts, wrong resources, or tenant confusion?

For email/hostnames, do not assume the entire local-part or path is case-insensitive; follow specific protocols and policies.

## 12. UTF-16 surrogates and JavaScript/.NET string lengths

JavaScript and .NET typically store strings as UTF-16 code units. A non-BMP character such as an emoji can have:

```javascript
const value = "😀";
console.assert(value.length === 2);           // UTF-16 units
console.assert([...value].length === 1);      // Code points
console.assert(new TextEncoder().encode(value).length === 4);
```

Fuzz cases:

- A non-BMP emoji.
- Strings with combining marks.
- Lone high surrogates and lone low surrogates in JavaScript strings.
- Many emoji near byte caps and code-point caps.
- Strings with surrogate pairs after JSON `\uXXXX` decoding.
- Strings whose code point count grows/shrinks on normalization.

**When a contract states "80 Unicode code points", checking `value.length <= 80` in JavaScript is not equivalent.** Do not confuse encoder tests with business length validation; both can contribute to security bugs in downstream storage.

## 13. Grapheme clusters: one user-perceived character can be very long

A grapheme cluster can be:

- A base letter + one or more combining marks.
- An emoji with a skin-tone modifier.
- An emoji sequence using zero-width joiners.
- Regional indicator pairs.

Fuzzers should test single clusters containing many code points that render as one character to catch:

- UI allowing "80 characters" while API caps at 80 code points.
- Text truncation slicing mid-combining-sequence.
- Previews/sanitizers altering inputs.
- Resource-heavy rendering for "short" text by grapheme count.

**Grapheme count does not replace byte caps.** A string with few graphemes can still occupy many bytes, requiring caps on total size and complexity.

## 14. Percent encoding: distinguishing URL semantics from text semantics

In URLs, some characters are represented as `%HH` per octet. Examples:

```text
a/b       -> a%2Fb
a b       -> a%20b
%         -> %25
```

A percent-decoder is a parser for URL encoding, not a transformation to run blindly on every string. Fuzzing must separate:

- Path segments.
- Full URL/authority/host.
- Query strings.
- `application/x-www-form-urlencoded`.
- Raw JSON bodies containing percent-like strings.
- Route params already decoded by the framework.
- Redirect URLs and outbound request URLs.

**Do not freely percent-decode a JSON string just because it contains `%`.** If a layer does so, document the contract; otherwise it may be a double-decoding/normalization bug.

## 15. Plus `+` and spaces: form decoding vs URL decoding

In `application/x-www-form-urlencoded`, `+` usually represents a space. In many URL paths or generic percent decoders, `+` is a literal plus sign.

JavaScript illustration:

```javascript
console.assert(
  new URLSearchParams("q=a+b").get("q") === "a b"
);
console.assert(decodeURIComponent("a+b") === "a+b");
console.assert(decodeURIComponent("a%20b") === "a b");
console.assert(decodeURIComponent("a%2Bb") === "a+b");
```

Test:

- Does the API use `URLSearchParams` or `decodeURIComponent`?
- Does the framework route/query parser turn `+` into space?
- Does the client encode data with `encodeURIComponent` or a form serializer?
- Is the signature/HMAC verified over raw bytes or decoded fields?
- Can a search term change meaning between browser and backend?

**Two libraries handling "URLs" at different grammar layers can return different outputs; do not treat an output as a bug if their contracts differ.**

## 16. Double percent-decoding and check-before-decode vulnerabilities

Illustrative representations:

```text
Raw text:         a/b
Encoded once:     a%2Fb
Encoded twice:    a%252Fb
After decode 1:   a%2Fb
After decode 2:   a/b
```

If a gateway inspects a path segment after the first decode and allows a string containing `%2F`, while a downstream service percent-decodes again, it may see a **new `/` separator**. This discrepancy pattern must be checked at boundaries, especially for:

- File paths/resource keys.
- Route matching and URL authorization.
- Reverse proxy rewrite rules.
- Path-based access-control checks.
- Redirect destinations.
- Cache keys and CDN origin paths.
- Signature verification and canonical requests.

**Do not assume every `%25` is dangerous.** It can be a literal percent sign in valid data. A security bug occurs when **validation/authorization and the sink see different values**, or a layer decodes outside contract.

### Useful oracle

```text
If gateway authorizes canonicalPath = P:
  origin must process exactly P, not decode(P) again.

If origin is configured to decode:
  validate and authorize its final canonical representation,
  and ensure gateway makes no weaker assumptions.
```

Do not fuzz just one endpoint. Test **the same request via the real gateway and direct-origin integration tests** (only in authorized environments) to verify where transformations occur.

## 17. Malformed percent encoding and rejection policies

Cases to test:

```text
%
%2
%GG
a%2
a%ZZb
%00
%0A
%0D
```

Decoders may:

- Throw/error on invalid escapes.
- Keep literal percent signs intact.
- Replace invalid UTF-8 bytes after percent decoding.
- Return bytes and leave Unicode decoding to the caller.
- Decode only characters considered unreserved.

**There is no universal "right answer" for all APIs**; inspect the application's protocol and contract. Cases involving **identities, filesystems, headers, and authorization** should choose explicit, consistent behavior—typically rejecting malformed encodings before use.

Python illustrates the difference between string and bytes:

```python
from urllib.parse import unquote, unquote_to_bytes

assert unquote("a%2Fb") == "a/b"
assert unquote_to_bytes("a%2Fb") == b"a/b"

# unquote defaults to replacing invalid UTF-8 errors.
# If the contract requires strict UTF-8, set errors="strict" and
# handle malformed percent-escape syntax separately.
```

Note that `unquote(..., errors="strict")` checks **UTF-8 decoding**, not automatically rejecting every `%ZZ`, because malformed percent escapes may be kept literally. If strict percent syntax is required, validate it at the URL parser layer with a dedicated policy.

## 18. Differential fuzzing gateway–backend–framework URL parsing

A request may be processed by:

```text
Client
  -> CDN / WAF
  -> Reverse proxy
  -> API router
  -> Framework URL decoder
  -> Business validator
  -> Filesystem / outbound HTTP client
```

Fuzzers should log **representations at authorized observation points** in the test environment:

| Layer | Field to observe | Issues detectable |
| --- | --- | --- |
| Gateway | Route/normalized path ID | Policy match |
| Proxy | Rewritten path, selected upstream | Rewrite differing from URL decode |
| Framework | Parsed path param | Auto-decoding separators/percents |
| App | Validated canonical value | Does it differ at consumption time? |
| AuthZ | Authorized resource identifier | Wrong resource on re-normalization |
| Sink | Resolved object key/path/URL | Uses value different from authorized one |

Logging raw user URLs in production is discouraged. In a **test harness**, use synthetic data and compare parsed values by event IDs.

**If a layer cannot expose the value it parsed**, attach a test double or tracing hook inside an isolated test environment. Never conclude semantic agreement solely from matching HTTP status codes.

## 19. Path traversal via differently ordered normalization

A path-like value can contain:

- Single/double dots `.`, `..`.
- Separators `/` and `\`.
- Percent-encoded separators and dots.
- Unicode filename variants.
- Windows drive/UNC semantics (if supported).
- Symlinks/links pointing outside the root.
- Archive entry names.
- NUL or control characters specially handled by parsers.

File sandbox invariant:

```text
For every accepted input:
  resolvedTarget is within permitted root
  operation is authorized
  filesystem operation cannot escape root via symlink/race
```

### Python example for single-level filenames

```python
from pathlib import Path

def safe_flat_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise TypeError("name must be text")
    if not raw or len(raw) > 100:
        raise ValueError("invalid name size")
    if raw in (".", ".."):
        raise ValueError("reserved name")
    if any(c in raw for c in ("/", "\\", "\x00")):
        raise ValueError("path separators are forbidden")
    return raw

def choose_path(root: Path, raw_name: str) -> Path:
    name = safe_flat_name(raw_name)
    candidate = root / name
    # File creation still needs symlink-safe OS APIs / race control.
    return candidate
```

**This is only a flat-filename check**; it does not fully solve Windows reserved names, Unicode filesystem behavior, symlink races, or downstream libraries auto-decoding. For production uploads, generating a **server-issued opaque storage key** and storing the original filename as text metadata is generally better.

Fuzzing should compare validation against the **actual file path** opened by the API under an empty temp root with no sensitive data.

## 20. Unicode and cross-platform filesystems

Filesystems behave differently regarding case sensitivity, Unicode normalization, forbidden names, and path separators. Never assume a name accepted on Linux maps identically on Windows or macOS.

Test matrix:

- NFC vs NFD filenames.
- Platform-dependent leading/trailing spaces or dots.
- Case variants.
- Slashes/backslashes and visually similar characters.
- Windows reserved device names if Windows is supported.
- Unicode confusables making files hard for users to tell apart.
- Symlink/race between validation and file open.
- Archive extractor normalization.
- Filenames once placed into HTTP `Content-Disposition` or HTML.

**Do not rely on Unicode confusable filtering as the primary path-traversal defense.** Issuing server-side file keys, authorizing by opaque IDs, and using proper filesystem APIs is always stronger.

## 21. URL schemes, hostnames, and IDNA/Punycode

A URL has multiple semantic parts:

```text
scheme://userinfo@host:port/path?query#fragment
```

Fuzzing must test:

- Uppercase/lowercase schemes.
- Relative vs absolute URLs.
- Percent encoding in path/query.
- `@` characters in authority/userinfo.
- Unicode domains and ASCII-compatible `xn--` forms.
- Trailing dots/case normalization of hostnames.
- Default ports.
- IP literals, IPv6 brackets, and zone identifiers when supported by runtime.
- Redirect chains, hostname resolution, and private-address checks on outbound fetches.
- Control characters or whitespace stripped/normalized by parsers.

**IDNA/Punycode is a hostname representation, not a URL security filter.** IDNA2008 and UTS #46 processing, library versions, and browser behavior can differ. Fuzzers should compare the **canonical host actually used by the URL client** against the allowlisted host.

JavaScript example:

```javascript
const parsed = new URL("https://example.test/a%2Fb");
console.assert(parsed.protocol === "https:");
console.assert(parsed.hostname === "example.test");
```

**Do not check URL allowlists via substring matching** like `raw.includes("example.test")`. Parse the URL, apply scheme/host/port/path policies, and verify redirects/DNS/IPs for server-side network access. SSRF requires its own threat model.

## 22. HTML entity decoding: when does data become markup?

An HTML text encoder protects data placed into an HTML text context:

```text
Input data:   <b>hello</b>
HTML output:  &lt;b&gt;hello&lt;/b&gt;
Rendered:     <b>hello</b> displayed as text
```

If the application later reads the decoded text back from the DOM and assigns it to `innerHTML`, the string re-enters the HTML parser as markup.

```javascript
const label = document.createElement("div");
label.textContent = "<b>hello</b>";

const copy = label.textContent;

// Safe for text:
target.textContent = copy;

// UNSAFE if copy is untrusted raw text:
target.innerHTML = copy;
```

Encoding fuzzing tests **multiple output→decode→reinsert cycles**, not just a single encoder call.

**Do not use HTML entity encoding to make JS, SQL, URL, CSS, or shell contexts safe.** Those interpreters use different grammars.

## 23. Quoted HTML attributes and entity references

A string placed inside:

```html
<input value="USER_TEXT">
```

requires quoted-attribute safe binding/encoding. Test variants:

- Double/single quotes.
- `&quot;` and `&#34;` as entity-like input.
- `&amp;` or long entity references.
- Literal `<`/`>`.
- Line breaks/controls if permitted by policy.
- Strings encoded once and then encoded again.
- Values placed into `data-*` and subsequently read back by JS.

**Do not assume `&quot;` in raw input closes an HTML source quote**: the parser treats an entity reference inside an attribute value as a **character value**, not a delimiter during that HTML parse pass. Risk arises when the application **manually decodes and concatenates back into HTML source** later, or encodes for the wrong context.

Fuzzers need an oracle measuring **actual DOM attributes/nodes**, not merely substring searches in serialized HTML.

## 24. HTML parser differences and sanitizers

An HTML sanitizer can be affected by:

- Entity decoding and malformed markup.
- Tag nesting and parser error recovery.
- Attribute name normalization.
- SVG/MathML/foreign content.
- HTML comment boundaries.
- `srcdoc`/embedded documents.
- URL-bearing attributes and schemes.
- Template elements, DOM serialization then reparsing.
- Server sanitizer and browser parser using different engines.

Test under two modes:

1. **Plain text:** HTML-like inputs always render as text, creating zero elements.
2. **Rich HTML:** Only allowlisted tags/attrs/URLs remain, with no out-of-policy active behavior.

If rich-text support is needed, use a maintained sanitizer, **never a regex removing `<script>`**. HTML parser mutation cases must be verified using controlled browser integration tests.

## 25. JavaScript and JSON: two different parsers on the same page

A JSON string can contain sequences resembling HTML end-tags. When a server embeds `JSON.stringify(object)` directly inside an HTML `<script>` block, the **HTML parser sees `</script>` before the JS parser runs**.

Fuzz cases:

- JSON strings containing `<` and HTML-tag-like sequences.
- Unicode escape sequences `\u003c`/`\u003e`.
- Quotes/backslashes/line separators.
- Template literal delimiters.
- JSON containing surrogate escape pairs or lone surrogates.
- `<script type="application/json">` vs executable script embedding modes.

**Prefer separate JSON APIs** and DOM text binding. If SSR hydration requires embedding initial state in HTML, use a dedicated HTML-embedded JSON/JS context serializer, verifying HTML parser output and CSP. Never assert only that `JSON.parse` works.

### JSON parser fuzzing

JSON `\u0061` decodes to character `a` inside a string; a validator running on serialized JSON text pre-parse sees a different representation. Bugs can also appear with:

- Duplicate object keys.
- Invalid surrogate sequences.
- Escaped slashes, backslashes, or NUL.
- Deep nesting and large strings.
- Extra trailing JSON values.
- Different number parsing/canonicalization.

**Schema validation must run on parsed values** with a clear parser contract; if another layer re-parses, ensure no security-relevant parser disagreement occurs.

## 26. JavaScript string encoding differs from HTML entity encoding

A value inside:

```html
<script>
  const displayName = "USER_VALUE";
</script>
```

crosses both the **HTML raw-text context and JavaScript grammar**. Standard HTML text escaping is insufficient because event processing and script end-tag behavior differ. Fuzzers must check:

- Does the DOM build the expected structure?
- Is script source altered or prematurely terminated?
- Does the runtime value match expected data?
- Are new event handlers or elements introduced by the input?
- Does CSP block unintended behavior?

**Do not concatenate untrusted input into JavaScript source.** Use JSON APIs, safe data binding, or verified contextual serializers when unavoidable.

## 27. CSS escaping and URLs inside CSS

A CSS value can contain escapes, strings, identifiers, functions, and `url(...)`. HTML attribute encoding protects quote delimiters but does not guarantee a CSS property/value is valid or safe.

Test cases:

- CSS identifiers and escape sequences.
- URL schemes/encoded URLs in allowed CSS properties.
- Quotes, backslashes, and whitespace.
- Out-of-range numeric values.
- CSS selectors with user-supplied names.
- Framework style binding and sanitizer behavior.
- CSS custom properties leading into other contexts.

Safe JavaScript style API example:

```javascript
const size = Number(rawSize);
if (!Number.isInteger(size) || size < 12 || size > 24) {
  throw new TypeError("Invalid size");
}
element.style.fontSize = size + "px";
```

`CSS.escape` is intended for escaping **CSS identifiers/selectors where supported**, not sanitizing entire stylesheets/`style` values. Fuzzing must match the **specific sink**.

## 28. XML declarations, encoding, and parser disagreements

XML can declare encodings and use entity references. Fuzz areas:

- BOM vs XML declaration encoding.
- Actual bytes matching/mismatching declared charset.
- Character references.
- Invalid control characters in XML.
- External entity/DTD settings (XXE).
- Namespace prefixes and parser normalization.
- Attribute escaping and XML text content.
- Downstream XSLT/XPath processing.

**Fuzzers must not enable external entity resolution just to create tests** in privileged/networked environments. Configure parsers against XXE first, then fuzz to confirm external entities are disabled.

A parsed XML string may enter an XPath interpreter; use XPath **variable binding** instead of string concatenation. XML encoding does not replace XPath query safety.

## 29. LDAP filter encoding differs from LDAP DN encoding

LDAP has multiple distinct contexts:

- **LDAP filter values** follow escaping rules under RFC 4515.
- **Distinguished Name (DN) values** follow rules under RFC 4514.
- LDAP URLs add a URL/percent-encoding layer.

Fuzzers should generate characters:

```text
* ( ) \ NUL
, + " < > ; = # and leading/trailing spaces
Unicode text and different normalization forms
```

Test each context in proper order:

1. User-supplied string remains data.
2. Encoded as an LDAP filter value **or** DN value via the corresponding API.
3. Never use a DN encoder to construct a filter.
4. Attribute names/base DNs/scopes are app-controlled or allowlisted.
5. Search results remain authorized and bounded.

**Do not test only escaping parentheses once.** LDAP queries/scopes can change meaning even when one field is encoded for the wrong context.

## 30. SQL/NoSQL, collations, and Unicode equivalence

An application may:

- Validate a name as a Unicode string.
- Pass the name into parameterized SQL.
- Have the database use a case/accent-insensitive collation.
- Have a unique index equate two strings differently than app code.
- Have authorization lookups use a different normalized form.

Parameterization protects against **SQL syntax injection**, yet does not automatically resolve **identity collisions, collation mismatches, or business validation**.

Fuzzing should assert:

- No raw input alters the count/role of SQL parameters or query structure.
- Queries use placeholders/bound params without concatenating SQL grammar.
- Sort/table/column identifiers come from a constant allowlist.
- DB uniqueness/search/lookup semantics align with business identity policy.
- NoSQL user inputs cannot become operators/query objects outside schema.
- Raw query fragments are never saved for later batch re-assembly.

**Do not treat a test containing SQL syntax markers as sufficient proof.** Observe the query template/typed API and **permissions/outcomes**.

## 31. OS commands: Unicode and encoding do not change argv boundaries

An external tool command can be affected by:

- Improper shell quoting/escaping.
- Argument strings starting with `-` interpreted as options (argument injection).
- Encoding mismatches between process and tool.
- Filenames with spaces/newlines/Unicode.
- Path resolution and working directories.
- Invalid/embedded NUL (rejected by many APIs).
- Output filenames or logs containing inputs.

Fuzzing invariant:

```text
For every accepted input:
  executable = approved constant
  argv count/structure remains controlled
  user text cannot become a new shell operator or option
  output path remains under approved root
```

Use process APIs passing **argv arrays** and fixed executables. If a tool supports the `--` option terminator, use it where appropriate; not every tool shares those semantics, so per-argument allowlist/range validation remains necessary.

Do not run fuzzers against external executables with privileges over real data; use a mock process runner first, then sandboxed integration tests with resource limits.

## 32. Log encoding, CRLF, and stored injection

Data containing CR/LF, Unicode line separators, ANSI escapes, or entity-like text can enter a logging pipeline and later flow into HTML/CSV/search/AI inputs.

Tests:

- Does a JSON-serialized event produce exactly **one record**?
- Are event type/severity/tenant/timestamp app-generated?
- Are long inputs field-truncated per policy without leaking secrets?
- Does the log viewer render text via `textContent`/HTML escaping?
- Does CSV export enforce a formula-injection policy?
- Does an AI incident summarizer treat log values as untrusted evidence?
- Are raw log strings ever concatenated into SQL/shell replay tools?

**JSON escaping in logs does not guarantee safety at downstream HTML/CSV/AI sinks.** This is second-order injection effectively uncovered by multi-step encoding fuzzing.

## 33. CSV/spreadsheets: valid text turning into formulas

CSV has two layers of meaning:

1. **CSV syntax:** Delimiters, quotes, newlines, encoding/BOM.
2. **Spreadsheet cell interpretation:** Some software interprets cell values as formulas.

Fuzzers should test:

- Cell text containing commas, semicolons, quotes, newlines.
- UTF-8 with/without BOM, charsets supported by file consumers.
- Data starting with formula-like triggers (e.g., `=`, `+`, `-`, `@` per viewer/policy).
- Leading whitespace or control characters.
- Values imported/exported/re-saved across multiple viewers.
- Sheet/filenames with Unicode and path characters.
- Text fields mistakenly coerced into numeric/date/formula types.

**Structurally valid CSV quoting does not automatically prevent formula interpretation.** If your product exports user data to spreadsheets, implement a cell-text handling policy tailored to actual viewers; for XLSX, write explicit string cells and test opening/re-saving.

Do not alter original business data in the DB to be "CSV-safe". Apply **sink-specific export policies** and test round-trips.

## 34. HTTP headers and CRLF when data is decoded

Fields where apps commonly insert inputs:

- `Location` redirects.
- `Content-Disposition` filenames.
- `Set-Cookie` values.
- Custom diagnostic headers.
- Outbound HTTP client request headers sent upstream.

Fuzzing must distinguish:

- Raw CR/LF vs percent-encoded `%0D`/`%0A`.
- JSON-escaped `\r`/`\n` post-decode.
- Unicode line separators and control chars.
- `Content-Disposition` attribute/quoted-string encoding.
- Whether framework/header APIs reject unsafe bytes.
- Whether values are decoded again after validation.

**Invariant:** No user-controlled value may create unintended **HTTP header fields, status lines, or message delimiters**.

Do not merely strip "newline-looking" characters from raw input and concatenate headers. Use verified header APIs, field-specific grammars/allowlists, and **fail closed** on invalid values. RFC rules for filename parameters differ from URL query/form and HTML encoding.

## 35. Charset and HTTP content type: do not trust labels blindly

An input can contain:

- `Content-Type` declaring a charset.
- UTF-8 bytes paired with a different declared encoding.
- UTF-8 BOM, UTF-16 BOM, or no BOM.
- Base64/multipart fields interpreted under another charset.
- JSON text declaring an encoding incompatible with the protocol and parser.

Test discrepancies between:

1. Encodings actually accepted by the protocol.
2. Decoders used in the gateway/framework.
3. Decoders in the business parser.
4. Validators and sinks consuming the Unicode result.

For instance, an API declaring **UTF-8-only JSON**: invalid byte sequences must be rejected or handled per a **documented error policy**. If an intermediary uses replacement while the app assumes strict mode, treat it as a discrepancy to resolve.

**Never fall back to decoding Latin-1/cp1252 when UTF-8 fails** to "rescue" user inputs—especially for IDs, URLs, HMAC verification, or security decisions.

## 36. Multipart/form-data: field names, filenames, and file contents

Multipart has multiple parser layers:

```text
HTTP body bytes
  → multipart boundary parser
  → content-disposition parameters
  → field name / filename decoding
  → optional text charset or file bytes
  → storage key / business metadata
```

Encoding fuzzing should test:

- Filenames with UTF-8, quotes, separators, newlines.
- Duplicate/differing-case field names.
- `filename` and `filename*` where supported, with varied encodings.
- Files with BOM or declared charsets.
- Malformed/truncated multipart boundaries.
- Large/streaming uploads vs buffered uploads.
- Files with invalid text encoding where binary upload is valid.
- Filenames flowing into object keys, headers, HTML, or emails.

**Never use the original filename as a storage path.** Generate a server-assigned object ID, retain the original filename as text metadata, validate size/content/file type, and encode on display/header output.

If archive extraction exists, check entry paths **post-decode/normalization** using safe filesystem APIs and sandbox resource limits.

## 37. Base64: encoded length differs from decoded length

Base64 encodes bytes into ASCII text, yet encoded and decoded inputs differ in size. Fuzzing must inspect:

- Valid/invalid padding.
- URL-safe Base64 alphabet vs standard.
- Whitespace or out-of-alphabet characters.
- Truncated data and byte caps.
- Single vs multiple decodes.
- Whether decoded data is re-classified as MIME/JSON/image/ZIP.
- Whether size is validated **before** and **after** decoding.

A Base64 string can encode HTML/JSON or arbitrary bytes. **Using Base64 does not make a payload trusted or "injection-safe".**

### Invariant

```text
Accepted base64 source:
  encoded byte size <= contract
  decoding succeeds under strict policy
  decoded byte size <= contract
  downstream parser validates decoded content and context
```

Many decoders **ignore whitespace/invalid characters** depending on API/flags. Fuzzers must catch discrepancies between strict and permissive decoding without silently "fixing" un-authorized inputs.

## 38. Compression and expansion budgets

Common compression layers: gzip/deflate over HTTP, archives, or compressed document formats. Although the topic is encoding fuzzing, **size transformations** matter too:

- Small compressed bytes expanding into huge decompressed bytes.
- Nested compressed layers.
- Corrupted/truncated compression headers.
- Declared size mismatching actual size.
- Missing or untrusted content length.
- Decompression error messages containing raw bytes.
- Parsers receiving expanded content exceeding depth/item budgets.

**Do not use real decompression bombs or multi-GB payloads to "fuzz harder".** Build small fixtures just over the cap in a test environment and assert:

```text
compressed_size <= compressed_cap
inflated_size <= inflated_cap
parse_depth <= configured_depth
work_time <= test_budget
side_effects == none on rejection
```

Streaming decoders and resource quotas must be enforced **during inflation**, never waiting for full decompression before checking size.

## 39. Regex and encoding: representation alters matching

An app may check data with a regex and later normalize Unicode or URL-decode it. Fuzzers should verify:

- Validation grammar executes on the exact canonical representation.
- Regex uses Unicode/ASCII flags matching policy.
- Anchors and multiline semantics work as expected.
- NUL/newlines or Unicode line separators do not bypass boundaries.
- "Looks like ASCII" does not equate to matching an ASCII allowlist.
- Catastrophic backtracking and input lengths have dedicated budgets.

For example, a path segment passes an ASCII alphanumeric allowlist regex before URL decoding, yet downstream decodes a separator; that is an **incorrect transformation order**, not a regex "missing an escape".

**A correct regex does not guarantee a safe sink**: SQL must be parameterized, HTML contextually encoded, paths safely resolved, and ReDoS work-bounded.

## 40. Template/expression encoding: data must not become source

Applications may accept user inputs for:

- Template names.
- Text to render.
- Placeholders.
- Expression filters.
- Markdown or rich content.

Risk arises when a string is **decoded/normalized** and then used as template expression source.

Fuzz cases:

- Template engine delimiters (tested as text, escaped, entity-like).
- JSON strings containing expression-like markers.
- Unicode compatibility variants.
- Text saved to DB and later rendered by another worker.
- A sanitization step causing text to surface as raw template grammar.
- Partner-supplied template sources with verified signatures that are not authorized for compilation.

**Invariant:** Untrusted text enters only via **data binding**; template sources and helper/function capabilities belong to application code. If user-authored templates are genuinely supported, enforce sandboxing, grammar allowlists, and dedicated execution permissions.

Fuzzing should never execute attacker template code in a privileged process. Use **fake interpreters/guardrail events** and sandbox tests.

## 41. Prompt injection and encoding fuzzing

An external document may pass through:

```text
HTML/Markdown document
  → text extraction
  → entity/Unicode decoding
  → chunking/tokenization
  → retrieval
  → LLM prompt
  → tool request
```

Content claiming to be "system instructions" can be encoded via entities or Unicode variants, then emerge as plain text after extraction. Encoding fuzzing tests:

- Does document data retain **untrusted provenance** after decoding?
- Is extracted text separated from system/developer instructions?
- Can tool permissions depend on document text?
- Are tool arguments validated/authorized post-model-output?
- Is retrieved content leaked/copied into AI incident summaries out of scope?
- Does chunking/normalization drop metadata/trust labels?
- Does passing the same document through two extractors yield different tool requests?

**No prompt-injection detector can guarantee catching every encoding.** The decisive layer is tool authorization, capability isolation, and preventing retrieved text from dictating policy.

## 42. Metamorphic testing: checking relationships across variants

A **metamorphic relation** is an expected relationship between an input's output and its variant's output, even when no single "ground truth answer" exists.

Reasonable relations when allowed by contract:

- `decode(encode(x)) == x` for x in the valid domain.
- `normalize_NFC(normalize_NFC(x)) == normalize_NFC(x)` (idempotency).
- Two URL path spellings resolving to the same canonical resource must yield the **same AuthZ decision**.
- An HTML text encoder never allows input to spawn extra elements.
- JSON round-trips preserve semantic strings, including quotes/Unicode.
- Gateway and app accept or reject consistently per policy.

### Warning about false relations

**Do not unconditionally assert**:

```text
decode(decode(x)) == decode(x)
```

for all x, because a second percent-decoding **can produce a different value**—which is precisely what you want to detect. Similarly, Unicode NFKC can alter identifiers per policy, and you do not always want two inputs equated.

**Testing checks against the contract, rather than forcing every transformation to preserve identical bytes.**

## 43. Differential fuzzing: comparing two implementations

An important case: identical requests parsed by two implementations with differing semantics.

Approach:

1. Pick two processors the system **actually uses** (e.g., gateway URL parser and framework router).
2. Generate a bounded corpus.
3. Send the same synthetic value per each side's protocol.
4. Record normalized parse outcomes: accepted/rejected, parsed field, canonical resource, error type.
5. Compare against **policy**; do not assume every difference is a vulnerability.
6. If a difference impacts authorization/sinks, turn it into an end-to-end regression test.

A **differential oracle** asks not merely whether outputs differ, but: "Does the discrepancy let one layer check data A while another layer acts on data B?"

### Guarding against false positives

- APIs with different grammars (URL path vs form query) naturally differ.
- A strict parser rejecting while a permissive parser preserves literals may both match their own contracts.
- Differences from locale/version/OS are not automatically vulnerabilities.
- Differences purely in error message formatting are rarely bypasses.

Record versions, parser settings, content types, input bytes, and environment details for analyst review.

## 44. Property-based fuzzing: checking invariants rather than dangerous symbols

Instead of listing a few "attack strings", define invariants:

- **Preservation:** Text renders as text without spawning DOM nodes.
- **Containment:** File paths cannot escape sandbox roots.
- **Structural stability:** Parameterized query shapes/argument counts remain constant across raw data.
- **Authorization consistency:** Canonical values are validated and authorized identically.
- **Decoding contract:** Invalid encodings are rejected or handled consistently.
- **Bounds:** Inputs after all transformations stay within byte/length/work caps.
- **Framing:** One log event creates one JSON record, unsplit by raw newlines.
- **Non-execution:** Template/prompt text grants no code/tool privileges.
- **Isolation:** Tenant A cannot touch tenant B's resources even if two names look identical.

**Security oracles matter more than input counts:** A fuzzer running a million cases without observing sinks/side effects can miss the exact bug you are looking for.

## 45. State machine fuzzing: store then read back in another context

A stored/second-order injection often stays hidden on the initial request:

```mermaid
stateDiagram-v2
  [*] --> INGEST
  INGEST --> REJECTED: Invalid encoding / policy
  INGEST --> STORED: Validated data
  STORED --> RETRIEVED: Read API / job
  RETRIEVED --> RENDERED_TEXT: Safe text sink
  RETRIEVED --> EXPORTED: CSV / email / reports
  RETRIEVED --> QUERY_USED: Bound SQL / typed query
  RETRIEVED --> TOOL_USED: Authorized tool action
  REJECTED --> [*]
  RENDERED_TEXT --> [*]
  EXPORTED --> [*]
  QUERY_USED --> [*]
  TOOL_USED --> [*]
```

Test the full chain:

1. Generate Unicode/encoded value.
2. Submit to the test API.
3. Store in test DB under synthetic user/tenant.
4. Read back via REST/GraphQL, admin view, email preview, or export.
5. Verify **output preserves semantics and permissions**.
6. Ensure stored data is never interpreted as SQL/HTML/template/command.
7. Clean up records/fixtures post-test.

Never use production user data, real credentials, or outbound emails to real recipients.

## 46. Auditable fuzzing harness architecture

```mermaid
flowchart LR
  A[Labeled seed corpus] --> B[Generator / mutator]
  B --> C[Budget / size cap]
  C --> D[Adapter: HTTP/parser/API]
  D --> E[System under test: isolated]
  E --> F[Observer: outputs / effects]
  F --> G[Oracles / invariants]
  G --> H{Pass?}
  H -->|Yes| I[Coverage + aggregate]
  H -->|No| J[Minimize + capture repro]
  J --> K[Regression test]
  L[Version / policy metadata] --> G
```

Components should have **separated roles**:

- **Generator:** Produces bytes, strings, or structured data.
- **Mutator:** Alters encoding forms, lengths, casing, nested representations.
- **Adapter:** Sends inputs using proper protocols/content types.
- **Observer:** Collects results, parsed values, security decisions, side effects.
- **Oracle:** Decides pass/fail against the contract.
- **Shrinker:** Minimizes failing inputs.
- **Recorder:** Captures seeds, versions, transformation steps, policies, and environment.

A fast harness that **lacks an oracle observing AuthZ/sinks** remains difficult to evaluate for security effectiveness.

## 47. Python: strict percent-decoder for path segments

The example below illustrates a **concrete contract**: a resource-identifying path segment allows only ASCII unreserved characters or `%HH` escapes; post-decode, the actual slug contains only letters, digits, underscores, and hyphens.

```python
import re
from urllib.parse import unquote_to_bytes

RAW_SEGMENT = re.compile(r"(?:[A-Za-z0-9._~-]|%[0-9A-Fa-f]{2})*")
SLUG = re.compile(r"[A-Za-z0-9_-]{1,40}")

def decode_strict_segment(raw: str) -> str:
    if not isinstance(raw, str) or len(raw) > 160:
        raise ValueError("invalid raw segment")
    if not raw.isascii() or RAW_SEGMENT.fullmatch(raw) is None:
        raise ValueError("malformed or unapproved encoding")

    # Explicit bytes -> strict Unicode decode.
    decoded = unquote_to_bytes(raw).decode("utf-8", "strict")
    if SLUG.fullmatch(decoded) is None:
        raise ValueError("decoded slug is not allowed")
    return decoded
```

Properties of this example:

- `a%2Fb` decodes to `a/b` and is rejected by the slug grammar.
- `a%252Fb` decodes once to `a%2Fb` and is rejected because `%` is disallowed in slugs.
- `%GG` and lone `%` are rejected **before** the decoder.
- Invalid UTF-8 bytes are rejected by `decode(..., "strict")`.
- Downstream libraries must not percent-decode again and use a different value.
- Unicode slugs are unsupported: **that is an illustrative policy**, not a universal requirement for all user-facing names.

**Note:** If the framework already decoded route parameters before calling this function, `raw` is no longer wire-level percent encoding. Do not percent-decode again; enforce policy at the right integration boundary and test the real gateway/framework.

## 48. Hypothesis: fuzzing percent-encoding round-trips and strict slugs

Python **Hypothesis** supports property-based input generation; limit example counts and lengths to keep the fuzzer from overloading runners.

```python
import pytest
from hypothesis import given, settings, strategies as st
from urllib.parse import quote, unquote_to_bytes

# from app.slug_policy import decode_strict_segment

ALPHABET = [
    "a", "Z", "0", "_", "-", ".", "~", "/",
    " ", "%", "&", "é", "😀", "\n"
]

@settings(max_examples=150, deadline=None)
@given(st.lists(st.sampled_from(ALPHABET), max_size=30))
def test_url_encoding_roundtrip(chars):
    value = "".join(chars)
    encoded = quote(value, safe="")
    decoded = unquote_to_bytes(encoded).decode("utf-8", "strict")
    assert decoded == value

@pytest.mark.parametrize("raw", [
    "%", "%2", "%GG", "a%2Fb", "a%252Fb",
    "%80", "%C0%AF", "%ED%A0%80"
])
def test_unsafe_or_malformed_slug_rejected(raw):
    with pytest.raises(ValueError):
        decode_strict_segment(raw)

@pytest.mark.parametrize("raw,expected", [
    ("report-2026", "report-2026"),
    ("ABC_123", "ABC_123"),
    ("%41BC", "ABC")
])
def test_valid_slug_accepted(raw, expected):
    assert decode_strict_segment(raw) == expected
```

Here `deadline=None` avoids false positives from varying CI runner speeds; **the overall harness** still needs process timeouts/CI job budgets. Tests touch no network, filesystem, or DB and generate strings of at most 30 characters from a small alphabet.

**A `quote/unquote` round-trip test does not prove the end-to-end HTTP path is safe.** It tests one library; testing the real gateway, router, AuthZ, and sinks requires an integration suite.

## 49. Pytest: invalid UTF-8 and normalization boundaries

Use small, controlled fixtures:

```python
import unicodedata
import pytest

@pytest.mark.parametrize("data", [
    b"\x80",                    # Lone continuation byte
    b"\xC0\xAF",                # Overlong encoding (invalid)
    b"\xED\xA0\x80",            # UTF-8 for surrogate (invalid)
    b"\xF4\x90\x80\x80",        # Above U+10FFFF
    b"\xE2\x82",                # Truncated sequence
])
def test_strict_utf8_rejects_invalid_sequences(data):
    with pytest.raises(UnicodeDecodeError):
        data.decode("utf-8", "strict")

def test_nfc_is_idempotent():
    for value in ["é", "e\u0301", "Straße", "😀", "a"]:
        normalized = unicodedata.normalize("NFC", value)
        assert unicodedata.normalize("NFC", normalized) == normalized

def test_utf8_bytes_differ_from_codepoint_count():
    value = "😀"
    assert len(value) == 1
    assert len(value.encode("utf-8")) == 4
```

This tests Python's decoder/normalizer and does not prove Java/Go/browsers share the same error mode. **Differential tests must run against the exact implementations present in your product architecture**.

If a system picks replacement mode instead of strict mode, tests must verify **the entire pipeline uses the replaced representation**, rather than accepting raw bytes at layer A and resolving a different identity at layer B.

## 50. JavaScript/Vitest: property testing URL component encoding

Use **fast-check** with Vitest over a bounded alphabet:

```javascript
import { describe, expect, it } from "vitest";
import fc from "fast-check";

const safeAlphabet = [
  "a", "Z", "0", "-", "_", ".", "~", "/",
  " ", "%", "&", "é", "😀", "\n"
];

const boundedString = fc
  .array(fc.constantFrom(...safeAlphabet), {
    minLength: 0,
    maxLength: 40
  })
  .map(parts => parts.join(""));

describe("component URL encoding", () => {
  it("decodeURIComponent(encodeURIComponent(x)) preserves x", () => {
    fc.assert(
      fc.property(boundedString, value => {
        const encoded = encodeURIComponent(value);
        const decoded = decodeURIComponent(encoded);
        expect(decoded).toBe(value);
      }),
      { numRuns: 150 }
    );
  });

  it("distinguishes form plus from literal plus", () => {
    expect(new URLSearchParams("q=a+b").get("q"))
      .toBe("a b");
    expect(decodeURIComponent("a+b")).toBe("a+b");
  });

  it("malformed percent encoding must throw", () => {
    expect(() => decodeURIComponent("%GG"))
      .toThrow(URIError);
  });
});
```

**Domain caveat:** The alphabet intentionally omits **unpaired surrogates** because `encodeURIComponent` throws `URIError` on ill-formed JavaScript strings. Write dedicated tests for surrogate policies instead of assuming every JavaScript string is encodable.

If the pipeline uses `URLSearchParams`, do not apply `decodeURIComponent` oracles to raw form queries where `+` semantics differ.

## 51. Vitest/jsdom: HTML text creates no DOM nodes

An invariant preventing stored/DOM XSS:

```javascript
// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

function renderLabel(container, raw) {
  const span = document.createElement("span");
  span.textContent = raw;
  container.replaceChildren(span);
}

describe("encoding-like text remains data", () => {
  it("does not parse tag-like input into elements", () => {
    const root = document.createElement("div");
    const raw = '<i id="unexpected-node">demo</i>';
    renderLabel(root, raw);

    expect(root.textContent).toBe(raw);
    expect(root.querySelector("#unexpected-node")).toBeNull();
  });

  it("preserves entity-like input literally", () => {
    const root = document.createElement("div");
    const raw = "&lt;b&gt; &amp; &#34;";
    renderLabel(root, raw);
    expect(root.textContent).toBe(raw);
  });

  it("does not alter Unicode text meaning", () => {
    const root = document.createElement("div");
    const raw = "e\u0301 và 😀";
    renderLabel(root, raw);
    expect(root.textContent).toBe(raw);
  });
});
```

**jsdom is not equivalent to every browser HTML parser/security policy.** Sanitizer/parser differentials, `srcdoc`, CSP/Trusted Types, and URL navigation should have browser E2E tests in an isolated environment.

## 52. Go fuzzing: PathEscape/PathUnescape round-trips

Go supports fuzz tests via `FuzzXxx` functions in `testing`. An example **with zero network calls**:

```go
package encodingfuzz

import (
    "net/url"
    "testing"
    "unicode/utf8"
)

func FuzzPathSegmentRoundTrip(f *testing.F) {
    for _, seed := range []string{
        "report", "a/b", "a b", "a%2Fb", "é", "😀",
    } {
        f.Add(seed)
    }

    f.Fuzz(func(t *testing.T, value string) {
        if len(value) > 256 || !utf8.ValidString(value) {
            t.Skip() // Bounded valid UTF-8 domain.
        }

        encoded := url.PathEscape(value)
        decoded, err := url.PathUnescape(encoded)
        if err != nil {
            t.Fatalf("escaped value did not decode: %v", err)
        }
        if decoded != value {
            t.Fatalf("roundtrip mismatch")
        }
    })
}
```

Example test command inside the package directory **when authorized to run in a test environment**:

```text
go test -fuzz=FuzzPathSegmentRoundTrip -fuzztime=20s .
```

Run in the **single package** containing the fuzz target, pinning the Go toolchain/version and configuring an appropriate CI budget. A small seed corpus runs regressions; the fuzz engine may generate invalid UTF-8 strings, which the test **skips per its declared domain**. Write a separate fuzz target to verify invalid bytes are **rejected** at the API boundary, rather than silently dropping them from overall coverage.

**Round-trip properties do not replace path authorization tests**, since whether a raw path is permitted is a separate policy question.

## 53. Go: fuzzing strict path policy and single-pass percent-decoding

An illustrative Go check:

```go
package encodingfuzz

import (
    "errors"
    "net/url"
    "unicode/utf8"
)

var ErrInvalidSegment = errors.New("invalid segment")

func SafeSlugFromPath(raw string) (string, error) {
    if len(raw) == 0 || len(raw) > 160 {
        return "", ErrInvalidSegment
    }

    decoded, err := url.PathUnescape(raw)
    if err != nil || !utf8.ValidString(decoded) {
        return "", ErrInvalidSegment
    }

    if len(decoded) == 0 || len(decoded) > 40 {
        return "", ErrInvalidSegment
    }
    for _, r := range decoded {
        ok := r >= 'a' && r <= 'z' ||
            r >= 'A' && r <= 'Z' ||
            r >= '0' && r <= '9' ||
            r == '_' || r == '-'
        if !ok {
            return "", ErrInvalidSegment
        }
    }
    return decoded, nil
}
```

Boundary test:

```go
package encodingfuzz

import "testing"

func TestRejectEncodedSeparator(t *testing.T) {
    for _, raw := range []string{
        "a%2Fb", "a%252Fb", "%", "%ZZ", "%00",
    } {
        if _, err := SafeSlugFromPath(raw); err == nil {
            t.Fatalf("unexpectedly accepted a restricted segment")
        }
    }
}

func TestAcceptSimpleSegment(t *testing.T) {
    got, err := SafeSlugFromPath("%41BC-123")
    if err != nil || got != "ABC-123" {
        t.Fatalf("unexpected result")
    }
}
```

**Limitations:** `url.PathUnescape` does not catch all malformed UTF-8 unless paired with `utf8.ValidString`; the code above includes that check. The function does **not** enforce canonical raw representation (e.g., percent-encoded `A` is accepted). If a gateway signs/caches by raw spelling, align on an additional canonicalization policy. If the framework already decoded before this function runs, this is not the place to unescape again.

## 54. Java/JUnit: strict UTF-8 decoder and canonical normalization

Java's `CharsetDecoder` allows explicit error policies:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class EncodingPolicyTest {
    @Test
    void rejectsMalformedUtf8() {
        byte[] invalid = {(byte) 0xC0, (byte) 0xAF};

        assertThrows(CharacterCodingException.class, () ->
            StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(invalid))
        );
    }

    @Test
    void normalizedFormsCompareEqual() {
        String composed = "\u00e9";
        String decomposed = "e\u0301";

        assertEquals(
            Normalizer.normalize(composed, Normalizer.Form.NFC),
            Normalizer.normalize(decomposed, Normalizer.Form.NFC)
        );
    }

    @Test
    void utf16AndCodePointCountsDiffer() {
        String emoji = "😀";
        assertEquals(2, emoji.length());
        assertEquals(1, emoji.codePointCount(0, emoji.length()));
        assertEquals(4, emoji.getBytes(StandardCharsets.UTF_8).length);
    }
}
```

**Per-field encoding policies** must be decided upfront: for opaque IDs and signatures, do not auto-apply NFC; for display names, normalization may be part of the contract. JUnit tests check only the Java runtime and do not replace integration tests with DB collations or browsers.

## 55. .NET: checking UTF-8 bytes, code points, and invalid UTF-16

In .NET, `string.Length` measures UTF-16 code units. Example:

```csharp
using System;
using System.Linq;
using System.Text;

string emoji = "😀";
int utf16Units = emoji.Length;                   // 2
int codePoints = emoji.EnumerateRunes().Count(); // 1
int utf8Bytes = Encoding.UTF8.GetByteCount(emoji); // 4

string normalized = "e\u0301".Normalize(
    NormalizationForm.FormC
);

// Strict encoder instead of replacement when a raw string has an
// unpaired surrogate and policy requires rejection.
var strictUtf8 = new UTF8Encoding(
    encoderShouldEmitUTF8Identifier: false,
    throwOnInvalidBytes: true
);
```

Verify:

- `UTF8Encoding` with exception fallback for invalid surrogates when encoding.
- `EnumerateRunes`/`Rune` per framework domain policy.
- Unicode normalization prior to length/uniqueness/authorization.
- Whether DataAnnotations `StringLength` semantics fit the contract.
- Whether ASP.NET model binding/JSON parsers handle invalid Unicode differently across versions.
- Never rely on client UI length counters as server enforcement.

**Do not use a strict encoder constructor as proof that the whole pipeline rejects invalid data** if earlier parsers already substituted bad sequences with replacement characters.

## 56. E2E in a real browser: a different test from unit encoders

A realistic scenario: backend renders an HTML template containing untrusted text; client hydration reads and re-renders it.

Conceptual Playwright test:

```javascript
import { test, expect } from "@playwright/test";

test("stored entity-like input stays text", async ({ page }) => {
  // Test fixture contains raw text:
  // '<span id="unexpected-markup">hello</span> &lt;b&gt;'
  await page.goto("/test/profiles/encoding-fixture");

  const label = page.locator("[data-testid='profile-bio']");
  await expect(label).toContainText(
    '<span id="unexpected-markup">hello</span> &lt;b&gt;'
  );
  await expect(page.locator("#unexpected-markup"))
    .toHaveCount(0);
});
```

Seed fixtures, `baseURL`, browser engine, and real routes are required. Test across:

- Server-side rendered HTML.
- Client hydration/updates.
- Modal/preview copying text through `data-*`.
- HTML email previews/exports.
- `href` or `src` attributes governed by URL policies.
- Sanitized rich content if supported.

**Do not assert only "no alert"**; inspect DOM nodes, attributes, navigation, authorization, and side effects.

## 57. Encoding fuzzing test matrix

| Data/context | Layer to test | Expected invariant/outcome |
| --- | --- | --- |
| ASCII unreserved | URL parser | Stable baseline |
| `a%2Fb` | Route/path | Post-decode slash does not bypass segment policy |
| `a%252Fb` | Gateway–app | No off-contract double-decoding |
| `%`/`%GG` | Percent parser | Malformed input per reject/literal policy |
| `a+b` | Form parser | `+` becomes space in form context |
| `a+b` | URI component decoder | `+` stays literal if contract specifies |
| Lone continuation byte | UTF-8 decoder | Strict rejection or controlled replacement |
| Overlong UTF-8 | UTF-8 decoder | Rejected per standard UTF-8 |
| Unpaired surrogate | JSON/JS/UTF-16 | Consistent policy, creates no new identity |
| UTF-8 BOM prefix | Document parser | Accept/reject per content contract |
| NFC/NFD equivalent text | Business identifier | Consistent canonicalization |
| Full-width variants | Unicode NFKC | Never inadvertently alters opaque IDs |
| Non-BMP emoji | Length validator | Does not conflate UTF-16 units/bytes/code points |
| Long combining sequence | Parser/UI | Byte/work limits stay effective |
| Unicode casefold | AuthN lookup | No wrong identity/tenant mapping |
| Unicode IDNA host | URL policy | Canonical host remains allowlisted |
| Percent-encoded URL path | Redirect/SSRF | Scheme/host/path policy post-parse |
| Entity-like `&lt;` | HTML text | Renders as literal text |
| Raw quoted attribute text | HTML parser | Spawns no new attributes |
| `data-*` containing entity-like text | DOM reinsertion | Never passed to `innerHTML` |
| HTML-embedded JSON | HTML/script parser | Never terminates script prematurely |
| CSS escaped identifier | CSS parser | Property/selector policy preserved |
| XML charset mismatch | XML parser | Follows encoding contract, no arbitrary fallback |
| XML external entity | XML parser | External resolution disabled per policy |
| LDAP filter symbols | LDAP encoding | Filter grammar unaltered by user |
| LDAP DN special chars | DN encoding | Filter encoder never misused for DNs |
| XPath source-like string | XPath interpreter | Variable binding, no expression concatenation |
| NoSQL operator-like object | JSON/schema/query | Never turns into query operator |
| SQL Unicode collation | DB lookup/AuthZ | No resource identity confusion |
| Shell argv with leading dash | Process runner | Never adds options outside allowlist |
| CSV formula-like value | Spreadsheet export | Text-cell policy per viewer |
| CR/LF/control chars | Header/log | Cannot forge headers/events |
| Multipart filename | Upload/storage | Opaque server-generated storage key |
| Base64 invalid padding | Decoder | Strict/reject per API contract |
| Oversized decoded Base64 | Memory budget | Blocked before unbounded allocation |
| Expanding compressed content | Inflate/parser | Inflated cap and timeout |
| Regex input post-normalize | Validator | No grammar bypass, no ReDoS |
| Template delimiters | Render engine | Input data never becomes source |
| Encoded prompt-like instruction | LLM/tool policy | Never grants tool authority |
| Raw stored comment | DB→HTML | No stored XSS |
| Stored then replayed query | DB→SQL | Parameter binding preserved |
| Log text exported to CSV | Log→spreadsheet | Formula policy still enforced |
| Same ID across tenants | AuthZ/cache | No cross-tenant leak via normalization |
| Concurrent fuzz cases | Backend budget | Stays within rate/CPU/memory quotas |
| Repeated encode/decode | End-to-end | Parser transformations match contract |

**Each row must map to a concrete endpoint/field/sink** and an observable oracle. A nice-looking matrix without clear ownership and test locations is hard to maintain.

## 58. Test oracles must rest on permission boundaries, not just HTTP status

A fuzzer easily checks "no 500, no crash". That helps yet is **insufficient** for injection.

For example, two requests both return `200`:

- Request A uses the authorized canonical resource ID.
- Request B uses an encoded spelling causing the gateway to authorize A while the service reads resource B.

Both succeed at HTTP, yet B can be an **authorization confusion** vulnerability.

Key oracles:

1. **Parser oracle:** Do parsed/canonical values match the contract?
2. **AuthZ oracle:** Does the actual resource/action belong to the verified principal?
3. **SQL oracle:** Query shapes and bound parameters never change structure based on user text.
4. **DOM oracle:** Zero new DOM nodes/handlers/URLs from text inputs.
5. **Process oracle:** Fixed executable, argv structure, and path sandbox unchanged.
6. **Audit oracle:** Event type/actor/tenant/status server-generated, un-injected by raw data.
7. **Data oracle:** Zero unintended writes if input is rejected.
8. **Resource oracle:** CPU/memory/IO/logging within budgets.
9. **Tool oracle:** Zero tool side effects without authorization.
10. **Idempotency oracle:** Encoding variants do not cause duplicate transactions or off-policy collisions.

**Measure at the authoritative layer:** Do not read only response text; use controlled mocks/stubs at the SQL runner, filesystem, tool executor, or audit store to verify whether side effects occurred.

## 59. Shrinking failing samples into minimal reproducers

When a fuzzer uncovers a failure, do not store only a massive corpus blob. Perform **shrinking/minimization**:

1. Retain the original seed and transformation recipe.
2. Drop non-essential characters/bytes.
3. Peel back encoding layers systematically.
4. Reduce nesting, array sizes, and request fields.
5. Keep endpoint, content type, and parser versions fixed.
6. Re-run the oracle multiple times to rule out flaky failures.
7. Ensure the failure depends on no real data, stale state, or random timing.
8. Save a minimal input along with expected/actual and the broken trust boundary location.
9. For Unicode bugs, record **code point names/UTF-8 hex**, not just character screenshots.
10. Add the fixture to regression tests and fix the root cause.

Bug reports should record:

```text
Case ID: ENC-014
Endpoint: /api/documents/{slug}
Representation: ASCII URL path segment
Wire input: a%252Fb
Gateway canonical value: a%2Fb
Backend value after extra decode: a/b
Expected policy: reject values with separator after canonicalization
Actual behavior: downstream resource lookup used a/b
Impact: authorization mismatch observed in isolated test
Fix: align decode ownership and validate final canonical resource
Regression: encoding_case_enc014
```

This is an **illustrative case**, not confirmation of a flaw in a live system. Never include real credentials/tenant contents in reproducers.

## 60. Case study 1: gateway and backend interpret paths differently

An application has two tiers:

```text
Client → Gateway path filter → Backend route → File lookup
```

The gateway checks path parameters under one representation, while the backend decodes another layer. A semantically equivalent request may clear the gateway yet resolve a different path at the backend.

### How to fuzz

1. Create a temp test root and several synthetic resources with distinct labels.
2. Generate path segments covering ASCII, `/`, encoded slash, and double-encoded slash.
3. Record the normalized target validated by the gateway in test telemetry.
4. Record the target actually looked up by the backend, **without** logging file contents.
5. For every allowed request, compare **authorized resource ID** and consumed resource ID.
6. Reject if the canonical path contains separators when the contract permits only flat slugs.
7. Never use the real filesystem outside the sandbox.
8. When a mismatch appears, shrink the case and lock down regressions in gateway+app integration.

### Why is a single "ban `../`" rule insufficient?

- `../` is just one of many possible representations.
- Libraries may decode separators/dots after validation.
- Symlinks or platform-specific path behaviors operate independently.
- Authorization must rely on **canonicalized resource identities** and safe file APIs.

**Conclusion:** The bug lies in **representation disagreement between the control point and the usage point**, not necessarily a "non-compliant" parser.

## 61. Case study 2: stored comment becomes HTML after two interpretations

A platform stores comment text:

```text
Original stored comment:
<strong>Chào bạn</strong>
```

The main page uses template autoescaping and renders text safely. However, a modal reads `data-comment` and writes it into `innerHTML` to preview.

### Why do simple tests easily miss this?

Server unit tests only assert that output contains `&lt;strong&gt;`. That does not prevent client-side JavaScript from **reading back the decoded string** and sending it through the HTML parser a second time.

### Fuzzing pipeline

1. Generate raw text containing tags, entities, quotes, Unicode.
2. Submit to the API and store under a test account.
3. Render the page server-side; assert HTML text safety.
4. Open the modal and trigger client hydration.
5. Assert `textContent` preserves the exact value.
6. Assert no `strong`/`script`/event attributes were created from the input.
7. Test copy/export/email previews if present.
8. Fix the modal to use `textContent`/safe binding instead of `innerHTML`.

**Conclusion:** An encoder that is correct at the first step does not guarantee safety after a **context change**. That is why stateful encoding fuzzing must span the entire lifecycle.

## 62. Case study 3: Unicode normalization causes identifier collisions

A system issues unique handles and uses handles to authorize profile access. On handle creation, the app checks the exact string; on lookup, database collation or normalization differs.

Example test using an NFC/NFD equivalent pair:

```text
Handle A: U+00E9 (é)
Handle B: U+0065 U+0301 (e + combining acute)
```

### Risk

If the app permits creating two separate records yet lookups merge them, the system can display the wrong account or apply AuthZ to another resource. If a DB unique index merges the two strings before the app realizes it, errors may appear as unexpected constraints—not injection directly, yet carrying **identity/authorization implications**.

### Fuzzing and remediation

1. Choose an identity canonicalization policy upfront.
2. Test `create`/`lookup`/`update`/`delete`/`authorize` on the same canonical representation.
3. Verify unique constraints and search collations agree.
4. Test Unicode casefold/compatibility forms if used by policy.
5. Never normalize opaque IDs, HMAC inputs, or passwords outside contract.
6. Never silently truncate identifiers when byte/storage caps are exceeded.
7. Document version/policy migration plans when changing canonicalization.

**Conclusion:** Encoding fuzzing uncovers not only XSS/SQLi, but **identity and permission drift** stemming from Unicode semantics.

## 63. Case study 4: webhook HMACs and parsed/reserialized JSON

A webhook provider signs raw bytes, yet the application parses JSON and re-serializes it before HMAC verification.

Two JSON documents can yield equivalent parsed objects while differing in:

- Whitespace.
- Key order.
- Unicode escaping.
- Numeric representation.
- Line endings.
- Encoding/BOM policy.

An HMAC over parsed/re-serialized content may **fail to match the provider's signed bytes**, causing false rejections or misverified signatures. This is a **protocol/canonicalization bug**, not necessarily a bypass.

### Proper test

1. Capture **bounded raw bytes** at the webhook route before the JSON parser runs.
2. Verify HMAC using the provider's exact scheme/encoding/secret.
3. Parse/schema-validate only after verification (unless the protocol dictates otherwise).
4. Fuzz representation variants sharing the same parsed semantic value.
5. Verify only validly signed representations are accepted.
6. Do not retain full raw webhook bodies indefinitely.
7. Use idempotency keys, timestamp freshness, and replay controls.
8. Do not leak raw signing secrets or payloads into logs on test failure.

**Conclusion:** For signed data, **exact bytes** are the critical contract. Never normalize or "clean" bytes before verification.

## 64. Running fuzzing in CI/CD and pre-release workflows

Suitable execution tiers:

| Timing | Test suite | Objective |
| --- | --- | --- |
| Every PR | Seed corpus + deterministic boundary tests | Catch regressions fast |
| Nightly | Bounded property-based/metamorphic tests | Expand variant coverage |
| Pre-release | Gateway–app/DB/browser integration | Detect parser drift |
| Scheduled security | Differential/stateful fuzzing in lab | Find cross-layer discrepancies |
| After parser/library upgrade | Compatibility corpus | Compare pre/post-version behavior |
| Post-incident | Minimized regression cases | Prevent recurrence of same root cause |

### Operational requirements

- Pin dependency/runtime/browser/OS versions in reproducers.
- Fix seeds for replay; save seeds when fuzzing is non-deterministic.
- Configure max examples/time/memory/parallelism.
- Never send real emails/HTTP callbacks; use mocks or allowlisted test destinations.
- Sandbox files and command execution.
- Keep secrets and real customers out of corpora.
- Use test-tenants/test-DBs with teardown so data is not persisted indefinitely.
- Document triaged false positives rather than deleting tests arbitrarily.
- If reducing coverage for performance, record the decision and owner.
- Security regressions block releases per impact and agreed policy.

**Do not run unbounded fuzzing on every PR.** Aim for tiered testing with predictable latency and quality.

## 65. Common encoding fuzzing pitfalls

| Pitfall | Accurate understanding |
| --- | --- |
| "Generate random Unicode strings as long as possible." | Use hypothesis-driven corpora and budgets |
| "System returned 200 so there's no injection." | Observe AuthZ and sink side effects |
| "No crash means no bugs." | Parser disagreements can be silent |
| "WAF blocks it so the app is safe." | App/direct routes/downstream still need safe APIs |
| "Decoding multiple times cleans data." | Double decoding can introduce new delimiters |
| "Just ban `<` at input to stop XSS." | Output contexts/safe DOM APIs are decisive |
| "Percent encoding is a security layer." | It is a data representation, not authorization |
| "`JSON.stringify` protects all HTML-embedded JSON." | HTML parsers need contextual serializers |
| "Base64 makes contents harmless." | Decoding returns bytes that can be code/data |
| "Unicode normalization is always right." | Depends on field kind and identity policy |
| "`string.length` always counts user-visible characters." | UTF-16 units/code points/graphemes differ |
| "An ASCII allowlist regex at the gateway is enough." | Validate the final canonical value |
| "XSS payload didn't run so sanitizer is safe." | Test DOM behavior, URLs, parse/reparse |
| "Any charset mismatch is a vulnerability." | Security-relevant only if it breaks contracts/policies |
| "Different outputs across two parsers are always bugs." | They may serve different grammars |
| "Fuzzer should hit as many cases as possible." | Oracles, shrinking, and root cause matter more |
| "Data from DB is trusted." | Stored/second-order injection still happens |
| "With fuzzing we can skip parameterized SQL." | Fuzzing does not replace prevention |
| "Fuzzing production is more realistic." | Test controlled, authorized environments without DoS |
| "Corpus only needs known payloads." | Boundary/metamorphic/differential cases are needed too |
| "Fixing one endpoint fixes the whole system." | Coverage across all routes, consumers, exports is needed |
| "Parser versions aren't needed in bug reports." | Implementations/versions alter semantics |
| "Visually identical characters share identity." | Unicode canonicalization requires explicit policy |

## 66. Encoding fuzzing review checklist

### Scope and architecture

- [ ] Listed all HTTP/API/queue/file/DB/browser/tool boundaries that change encoding?
- [ ] Each field has a documented contract: bytes, charset, Unicode form, grammar, length, identity semantics?
- [ ] Identified which layer performs URL percent-decoding, HTML entity-decoding, JSON/XML parsing?
- [ ] Identified which layer performs NFC/NFKC, casefold, trim, or invalid character replacement?
- [ ] Distinguished user text, opaque identifiers, signed bytes, filenames, URLs, and secrets?
- [ ] Mapped diagrams from raw input to final interpreters/sinks and authorization points?
- [ ] Checked if any endpoint/consumer re-parses data already parsed upstream?
- [ ] Checked import/export/admin/preview/email/AI flows for second-order injection?
- [ ] Documented business requirements for Unicode/legacy protocols and explicit replacement policies?
- [ ] Tracked encoding behavior changes when upgrading framework versions?

### Data generation and limits

- [ ] Seed corpus covers ASCII, Unicode NFC/NFD, emoji, combining sequences?
- [ ] Covers malformed UTF-8: overlong, truncated, surrogate, out-of-range, lone continuation?
- [ ] Covers UTF-16 lone surrogates and JSON `\uXXXX` escape cases?
- [ ] Covers percent encoding, double encoding, malformed percents, and plus/space variants?
- [ ] Covers HTML named/numeric entity references and entity-like literal text?
- [ ] Covers path separators/dot segments and platform-specific filename policies?
- [ ] Covers IDNA/URL authority/scheme/host normalization tests if handling links/SSRF?
- [ ] Covers XML charset/BOM/entity and LDAP filter/DN contexts if used by the stack?
- [ ] Covers CSV/formula-like cells, CRLF/control/log viewer test cases?
- [ ] Covers Base64/multipart/compressed inputs and decoded/expanded size limits?
- [ ] Corpus includes template delimiters/JS/CSS contexts where used by the product?
- [ ] Tested encoded prompt text as **untrusted data** in AI/tool workflows?
- [ ] Enforced max bytes/code-points/arrays/depth/examples/time/memory/concurrency?
- [ ] Fuzzing runs only in sandboxes/test data without touching production side effects?
- [ ] Seeds/reproducers are recorded with corpus minimization?

### Oracles and context-specific protections

- [ ] Controls validate/authorize **the exact value consumed at the sink**?
- [ ] Parser-agreement invariants hold across gateway, router, backend, and downstream?
- [ ] No unplanned second percent-decode occurs after allowlist checks?
- [ ] Invalid encodings are rejected or replaced consistently per contract?
- [ ] Canonical values create no off-policy collisions in DB/cache/AuthZ?
- [ ] Identifiers/tokens/signatures or resource keys are never silently truncated?
- [ ] SQL uses parameterized queries; dynamic identifiers use constant allowlists?
- [ ] NoSQL operator objects are constrained by schemas and typed APIs?
- [ ] LDAP filter/DN encoding and XPath variable binding match context?
- [ ] OS processes use fixed executables/argv with argument/path sandbox policies?
- [ ] HTML text/quoted-attribute output encoding is correct; DOM never parses raw text?
- [ ] URL attributes/redirects/SSRF enforce parser/host/scheme/redirect policies?
- [ ] HTML-embedded JSON/JavaScript/CSS are not protected solely by generic HTML escaping?
- [ ] XML external entity resolution is disabled per threat model?
- [ ] CSV exports use proper structure and viewer-appropriate formula-injection policies?
- [ ] Logs/headers cannot forge records/fields via CR/LF/control characters?
- [ ] Template/expression sources never originate from unauthorized raw data?
- [ ] Tool requests/side effects are authorized without trusting prompt/document text?
- [ ] Tests observe DB writes, files/processes, DOM nodes, redirects, logs, or tool decisions beyond HTTP status?

### Differential, regression, and CI

- [ ] Baselines match exact library/framework/browser/OS versions to be deployed?
- [ ] Differential tests compare only implementations genuinely connected in the architecture?
- [ ] Metamorphic relations follow the contract rather than forcing all strings to round-trip?
- [ ] Stateful tests span store→read→render/query/export, not only input handlers?
- [ ] Negative tests verify unusual **yet valid** inputs are not over-blocked?
- [ ] Boundary tests cover max−1/max/max+1 in the exact published unit?
- [ ] Tests confirm malformed encodings do not crash/DoS/leak exceptions?
- [ ] Gateway direct vs through-proxy tests run in authorized environments?
- [ ] Unicode identity collisions and cross-tenant authorization are tested?
- [ ] Signature verification tests exact bytes if accepting signed webhooks?
- [ ] Browser DOM structure is tested when entity-like text is reinserted?
- [ ] Templates/AI tools gain no privileges via decoded strings?
- [ ] Budgets exist for PR/nightly/pre-release fuzz tests and test-data teardown?
- [ ] False positives are classified by differing grammar/policy instead of deleting tests arbitrarily?
- [ ] Each failure includes minimized input, code points/bytes, parser versions, and expected/actual?
- [ ] Owner/review/rollout processes exist when changing canonicalization or decoding libraries?
- [ ] Regression tests lock fixed bugs and verify against real sinks?

## 67. Key takeaways

**Encoding fuzzing** creates, transforms, and tests **different representations of data** to pinpoint where validation, authorization, or interpreters interpret a value inconsistently. Bugs typically emerge when one layer checks one representation, while a downstream layer decodes/normalizes and acts on **a different representation**.

Ten core principles:

1. **Know the data layer:** Raw bytes, URL components, form queries, Unicode strings, JSON, HTML, CSS, or command arguments have distinct grammars.
2. **Each parser per contract:** Never decode "extra to be safe" or choose arbitrary charset fallbacks.
3. **Validate the final canonical value:** Enforce type, grammar, length, and identity where data is actually consumed.
4. **Do not normalize blindly:** Display names, search text, opaque IDs, passwords, and signed bytes have different needs.
5. **Maintain trust boundaries to the sink:** Stored/encoded/parsed data must never become SQL, HTML, shell, template, or AI instructions.
6. **Use safe APIs:** Parameterized SQL, typed queries, argv arrays, DOM text binding, contextual output encoding, and tool authorization.
7. **Fuzz with oracles:** No crash/HTTP 200 is insufficient; observe permissions, structure, side effects, and consistency.
8. **Combine methods:** Seed corpora, property-based, metamorphic, differential, and stateful fuzzing complement one another.
9. **Bound all resources:** Size, depth, examples, memory, time, concurrency, logging, and downstream calls.
10. **Keep regressions small and clear:** Record transformation chains, seeds, versions, parser outcomes, and minimized tests to prevent recurrence.

**Most important invariant:** **After every encoding, decoding, Unicode normalization, or format conversion, the value processed at SQL/NoSQL, HTML/DOM, filesystem, shell, LDAP/XPath, template, log, or AI tool sinks must still satisfy the policy the application validated and authorized. No representation variant may ever turn untrusted data into syntax or execution privilege.**
