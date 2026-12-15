# Unicode fuzzing: testing data interpretation boundaries in injection prevention

## 1. What is Unicode fuzzing and why does it matter?

**Unicode fuzzing** is the technique of generating, mutating, and passing controlled Unicode text/character variants through a system to detect discrepancies in **decoding, normalization, comparison, permission checks, string handling, query building, and data output**. In application security, this is not merely a check of "whether the system supports Vietnamese or emoji". The deeper objective is finding cases where **two components interpret the same value differently**, causing untrusted data to be interpreted as **privileged syntax** or a **different identity/resource**.

For example, the two strings below may look identical when displayed:

```text
U+00E9             é                (single code point)
U+0065 U+0301      e + ◌́           (letter e and combining acute accent)
```

They have different code point representations. If service A verifies permissions on the first string, while service B normalizes the second string before lookup, **identity confusion** can occur if the normalization contract is inconsistent. Conversely, if the system stores valid display names with combining marks, stripping all combining marks "for safety" corrupts data while **failing to replace output encoding, SQL parameterization, or authorization**.

Placed within the **Injection Prevention** module, Unicode fuzzing tests defensive layers when data enters:

- SQL/NoSQL filters and database collations.
- URL/path/resource identifiers and disparate decoders.
- HTML/DOM, JavaScript, template, and CSS output contexts.
- LDAP filters, XPath/XML, process arguments, and filesystem paths.
- Authentication, authorization, logs, CSV exports, and content fed into LLMs.

**Principle:** Unicode is not inherently a type of injection. Bugs arise when a **representation is interpreted differently** or a value crosses from a **data** role into an **instruction/grammar** role.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish **bytes, code points, code units, Unicode scalar values, and grapheme clusters**.
2. Build corpora for **normalization, case folding, confusables, bidirectional text, invisible characters, invalid encodings, and emoji sequences**.
3. Write property-based tests with **security oracles** instead of merely checking whether the program crashes.
4. Discover parser/decoder mismatches across HTTP gateways, JSON, databases, URLs, filesystems, and browsers.
5. Verify that **parameter binding, contextual output encoding, per-resource permissions, and tool policies** are not broken by Unicode inputs.
6. Use Python/Hypothesis, JavaScript/fast-check, and Go fuzzing with **time/resource bounds**.
7. Shrink/minimize a failure, save seeds, write regression tests, and integrate into CI without exposing sensitive data.

## 2. Unicode fuzzing does not mean blocking every "unusual" character

An application may be required to support:

```text
Nguyễn Thị Ánh
Zoë
東京
مرحبا
👩‍💻
e\u0301
```

If a validator allows only ASCII and rejects everything outside `[A-Za-z0-9]`, it may hide certain test errors while simultaneously **blocking legitimate use cases**. Choosing a narrow ASCII grammar can be right for **server-issued opaque technical IDs**, yet wrong for personal names, customer notes, or multilingual content.

### Two test categories to keep separate

**Adversarial-but-valid data:** Unicode data valid under the field contract, including combining marks, emoji, or characters from other scripts. The system may **accept** it and must preserve its meaning without generating additional SQL/HTML/shell syntax.

**Invalid representation/forbidden semantics:** invalid UTF-8 byte sequences, out-of-grammar ID fields, policy-violating domains, oversized values, prohibited bidi controls in an identifier, or disallowed URI schemes. The system must **reject in a controlled manner** per contract, without falling back to a lenient parser or privileged fallback.

| Field | Example policy | Proper negative test |
| --- | --- | --- |
| Display name | Unicode text, length/grapheme limit per product | Does not turn text into HTML; valid names still render |
| Server-issued order ID | Opaque ASCII `ord_[A-Za-z0-9_-]+` | Rejects any ID outside grammar, does not auto-normalize into another ID |
| Username | Explicitly defined canonicalization/case policy | No two visually similar identities collide in lookup/permissions |
| Search query | Multilingual text | Uses SQL parameters, does not ban quotes to "prevent SQLi" |
| External URL | Parse URL + allow scheme/origin | No spoofed destination via Unicode hostname/encoding |
| Upload filename | Use server-owned storage key | Does not treat raw Unicode filename as filesystem authority |

## 3. Unicode units: byte, code unit, code point, grapheme

A "character" is not always a single counting unit:

| Unit | Meaning | Example/impact |
| --- | --- | --- |
| **Byte** | Unit of UTF-8/network/storage | HTTP body limits, DB field bytes, and parser quotas |
| **UTF-16 code unit** | 16-bit unit; JS `string.length` typically counts these | Some emoji require two code units |
| **Unicode code point** | Values `U+0000` through `U+10FFFF`; range includes surrogate code points | Python `len(str)` typically counts code points |
| **Unicode scalar value** | Code point excluding surrogate range `U+D800..U+DFFF` | Standard UTF-8 encodes scalar values, not surrogates |
| **Grapheme cluster** | Unit perceived by a user as a "character" per segmentation rules | Base letter + combining marks, ZWJ emoji |

JavaScript example:

```js
const smile = "😀";
console.assert(smile.length === 2);           // UTF-16 code units.
console.assert([...smile].length === 1);      // Code points via iterator.

const decomposed = "e\u0301";
console.assert(decomposed.length === 2);
console.assert([...decomposed].length === 2); // Not grapheme count.
```

An emoji with a skin-tone modifier or zero-width joiner can consist of **multiple code points yet render as one cluster**. If an API caps length at 80 "characters", specify whether that means bytes, code points, UTF-16 units, or graphemes. **Never measure in one unit and cap resource allocation in another.**

### Length fuzz oracle

```text
Input bytes <= transport limit?
Decoded Unicode string valid?
Field semantic length <= business limit?
Rendered grapheme count capped to prevent layout abuse?
Storage byte length within DB limit?
```

A test asserting only `len(text) <= 80` in Python does not prove the browser renders 80 grapheme clusters, nor does it bound equivalent UTF-8 bytes.

## 4. Data path map: where can Unicode be misinterpreted?

```mermaid
flowchart TD
    A["Raw HTTP bytes / file / message"] --> B["Transport decoder: UTF-8, URL, JSON"]
    B --> C["Canonical form per field contract"]
    C --> D["Validation + identity/resource authorization"]
    D --> E["DB/queue/service data"]
    E --> F{"Final sink"}
    F --> G["SQL / NoSQL: typed parameters"]
    F --> H["HTML / DOM: contextual encoding"]
    F --> I["URL / filesystem: parser + policy"]
    F --> J["LDAP / XPath / CLI: syntax-aware APIs"]
    F --> K["LLM/tool: role + tool authorization"]
    G --> L["Assert no grammar change/unauthorized effect"]
    H --> L
    I --> L
    J --> L
    K --> L
    C -.-> M["Do not auto-normalize all fields"]
    F -.-> N["Each sink has a distinct interpreter"]
```

**Fuzzing must follow the real pipeline.** The same string might pass a JSON API cleanly yet be rendered into `innerHTML` unsafely; or an app might validate a path in Unicode form A while the filesystem normalizes it into form B.

### Places to instrument

- Does the byte decoder reject invalid data or replace it with `U+FFFD`?
- Is the post-normalization value used **consistently for lookup and authorization**?
- Is the query source fixed/binding values? Is Unicode concatenated into SQL identifiers?
- Does the final DOM contain extra nodes/handlers? Does the final URL match the expected origin?
- Can logs/viewers be misled visually by control/bidi characters?
- Do any side effects occur when a decode/validation step fails?

## 5. Unicode validity and UTF-8 fuzzing: distinguishing strings from bytes

At the application layer, a library may already have decoded the request into a Unicode string. **A Unicode string is not the same as raw UTF-8 bytes.** If you fuzz only `str` in Python, you have not tested the HTTP decoder on invalid byte sequences.

### Byte input groups to test in the lab

| Group | Meaning | Expected outcome under strict UTF-8 |
| --- | --- | --- |
| Valid ASCII | `41 42 43` | Parses normally |
| Valid multibyte UTF-8 | E.g., Vietnamese letters or emoji | Decodes to exact scalar values |
| Orphan continuation byte | `80` | Reject or documented replacement policy |
| Incomplete leading byte | `C2` | Reject or replacement per contract |
| Overlong representation | `C0 AF` is an invalid form of slash | Never decodes to `/` under standard UTF-8 |
| UTF-8 encoded surrogate | `ED A0 80` for U+D800 | Not accepted as a UTF-8 scalar |
| Above U+10FFFF | `F4 90 80 80` | Not accepted |
| Leading BOM | `EF BB BF` | Clear policy: accept/strip/reject per format |
| Mixed encodings | Bytes not matching declared charset | Does not arbitrarily switch parsers |

**No single expected HTTP status applies across all stacks**: an HTTP parser/gateway might reject early, or a decoder might replace invalid bytes with `U+FFFD` depending on configuration. What must be tested is that **the contract is enforced consistently**, with no mismatch between the checking layer and the consuming layer.

### Python: demonstrating strict vs replacement differences

```python
raw = bytes([0xC0, 0xAF])  # Overlong bytes, invalid UTF-8.

try:
    raw.decode("utf-8", errors="strict")
    raise AssertionError("Decoder accepted malformed UTF-8")
except UnicodeDecodeError:
    pass

replaced = raw.decode("utf-8", errors="replace")
assert "\ufffd" in replaced
```

**Do not treat replacing invalid characters with `U+FFFD` as a general security solution.** If a field is an identity, resource key, cryptographic message, or username, replacement can cause collisions or break signatures. The contract must define reject/replace behavior per data type.

## 6. UTF-16 surrogate pairs and differing runtimes

JavaScript strings store UTF-16 code units and can contain a **lone surrogate** (half of a surrogate pair), even though it is not a valid Unicode scalar value. Python `str` can also represent surrogate code points in certain internal cases, but a strict UTF-8 encoder will reject them.

### JavaScript illustration

```js
const loneHigh = "\uD800";
console.assert(loneHigh.length === 1);
if (typeof loneHigh.isWellFormed === "function") {
  console.assert(loneHigh.isWellFormed() === false);
}

const emoji = "\uD83D\uDE00";
console.assert(emoji === "😀");
console.assert([...emoji].length === 1);
```

`String.prototype.isWellFormed()`/`toWellFormed()` exist only in environments supporting those ECMAScript APIs; tests must verify runtime/version support. Do not extrapolate results across all runtimes from the optional-chaining check above. When passing strings with lone surrogates through JSON/UTF-8, serializers may **escape or replace** them depending on library/version; tests must explicitly verify round-trip/rejection conditions.

### Python illustration of surrogates failing strict UTF-8 encoding

```python
import pytest

@pytest.mark.parametrize("s", ["\ud800", "\udfff"])
def test_unpaired_surrogates_rejected_by_utf8_encoder(s):
    with pytest.raises(UnicodeEncodeError):
        s.encode("utf-8", "strict")
```

**Do not use surrogates as a substitute for end-to-end transport-byte testing.** An HTTP framework may block surrogate-containing strings from ever reaching a controller, whereas a unit test can construct them internally as string objects.

## 7. Normalization: NFC, NFD, NFKC, and NFKD

Unicode defines four common normalization forms:

| Form | Main characteristic | Risk if used outside contract |
| --- | --- | --- |
| **NFD** | Canonical decomposition | Same text has more code points |
| **NFC** | Canonical decomposition then composition | String changes representation prior to lookup |
| **NFKD** | Compatibility decomposition | May merge characters that differ in presentation/meaning |
| **NFKC** | Compatibility decomposition then composition | May alter fullwidth/compatibility characters and cause identity collisions |

### Python example

```python
import unicodedata

composed = "\u00e9"    # é
decomposed = "e\u0301"

assert composed != decomposed
assert unicodedata.normalize("NFC", decomposed) == composed
assert unicodedata.normalize("NFD", composed) == decomposed

fullwidth_A = "\uff21"
assert unicodedata.normalize("NFKC", fullwidth_A) == "A"
```

For display text, NFC can be a deliberate choice. For **opaque IDs**, re-normalizing an issued ID can turn it into a different ID and cause authorization errors. For usernames/identities, NFKC/case folding needs clear **collision and uniqueness policies**; do not enable them on existing data without migration.

### Invariants worth testing

1. **Idempotence:** `NFC(NFC(x)) = NFC(x)` for valid Unicode strings.
2. **Canonical equivalence:** if the contract treats two canonically equivalent representations as the same identity, lookup/authorization must agree.
3. **No privilege collision:** two distinct inputs normalized to the same key must not resolve to another account with unintended privileges.
4. **Consistency:** the value used for validation, authorization, persistence, and cache keys must be the same contract-chosen representation.
5. **Preservation:** for fields required to stay verbatim, do not normalize/strip data just to "fix" output escaping.

### Common ordering mistake

```text
Check permission on raw username
  → NFKC + lowercase in another service
  → look up account with a different identity
```

Tests must verify **which account is actually accessed**, not just that `normalize()` returns the expected Unicode form.

## 8. Case folding and locale dependencies

Simple lowercasing is not always equivalent to **caseless matching**. Python's `str.casefold()` is designed for Unicode case-insensitive comparison; `lower()` is not a complete substitute.

```python
assert "Straße".casefold() == "strasse"
assert "Straße".lower() != "strasse"
```

Some languages have special uppercase/lowercase relationships, such as dotted/dotless I in Turkish. JavaScript's `toLowerCase()` and `toLocaleLowerCase(...)` can return different results depending on locale; database collations also have their own rules.

### What should you fuzz?

- Uppercase/lowercase within the same script and cases with casefold expansion.
- Characters with **locale-sensitive mappings**.
- Strings with combining marks before/after casefolding.
- Outcomes when app and DB use **different collations/case-insensitive indexes**.
- Stale data in caches/search indexes when Unicode/collation versions change.

### Do not use casefolding as an injection filter

Casefolding serves **identity/search equality policies**; it does not prevent SQL injection or HTML injection. A search query containing SQL keywords after casefolding remains text when bound as a parameter. If a user ID must be **case-sensitive**, spontaneous casefolding also breaks the contract.

## 9. Confusables and mixed-script text: visual similarity does not imply equality

**Confusables** are characters or strings that can look similar when rendered, such as certain Latin and Cyrillic letters. This matters for **usernames, domain names, organizations, action labels, and audit logs**, yet must not be conflated with Unicode canonical equivalence.

### Concepts to separate

| Concept | Meaning |
| --- | --- |
| Canonical equivalence | Unicode normalization treats two representations as equivalent under canonical rules |
| Compatibility mapping | NFKC/NFKD may merge compatibility forms |
| Visual confusability | Two strings may look alike depending on font/rendering, despite different code points |
| Mixed-script detection | An identifier mixing scripts; may be valid or warrant review depending on locale |
| IDNA domain handling | Standard for internationalized domain names, distinct from arbitrary username logic |

Unicode Technical Standard **UTS #39** defines guidelines/methods related to **Unicode security mechanisms and confusable detection**. Skeleton/confusable check outputs **should not be used alone as a unique identifier** or to auto-merge users; they require policy, collision review, and awareness of false positives.

### Negative security tests

1. Create usernames that look nearly identical to a privileged account, yet have **different code points**.
2. Verify login, password reset, invites, mentions, and ACL lookups use **stable account IDs**, not visual comparison of display names.
3. If the product enforces a restricted identifier policy, check that warnings/rejections are **consistent** across signup/API/workers.
4. If the app supports multiple languages, test that legitimate multi-script names **are not arbitrarily banned**.
5. In logs/UIs, display anti-confusion measures and reference immutable IDs when making privileged decisions.

### Do not hand-roll a lookalike character replacement table

A regex "turning Cyrillic lookalike a into Latin a" will not cover Unicode comprehensively and may corrupt valid names. Use verified libraries/policies, keep Unicode data versions current, and test **collisions**, not just a list of "suspicious" characters.

## 10. Bidirectional text: altering display without necessarily altering bytes

Arabic/Hebrew or mixed left-to-right/right-to-left text uses the Unicode Bidirectional Algorithm. Certain **bidi control characters** can influence display ordering without changing the stored code point sequence.

Characters worth including purposefully in the corpus:

| Character | Code | Purpose / what to test |
| --- | --- | --- |
| RLM | U+200F | Right-to-left mark |
| LRM | U+200E | Left-to-right mark |
| RLO | U+202E | Right-to-left override |
| LRO | U+202D | Left-to-right override |
| PDF | U+202C | Pop directional formatting |
| LRI/RLI/FSI | U+2066/U+2067/U+2068 | Bidi isolate controls |
| PDI | U+2069 | Pop directional isolate |

**Do not treat all RTL text as an attack by default.** An Arabic or Hebrew name can be completely legitimate. However, in **source code review, file explorers, audit logs, and sensitive-action labels**, control characters can cause readers to misread display order, file extensions, or object names.

### Properties to verify

- **Identity and ACL lookup:** decisions rely on code points/canonical account IDs, never rendered labels alone.
- **Logs/audit:** record control characters in a safe, inspectable representation (e.g., escaped code points in technical views), without spoofing fields.
- **UI:** apply proper bidi isolation/markup so untrusted RTL text cannot flip surrounding control labels.
- **Source/filenames:** maintain explicit policies for bidi controls and warnings in reviews/exports.
- **Preservation:** if a field permits natural RTL text, render it properly instead of stripping it entirely.

### A key oracle

**Code point order must never silently turn into authorization order.** Users seeing identical labels does not prove two resource IDs are equal; tests must compare **IDs and permission decisions**.

## 11. Invisible characters and format controls

Some Unicode characters are nearly invisible or control layout, for example:

| Code | Common name | Scenarios to test |
| --- | --- | --- |
| U+200B | Zero Width Space | Splitting words/keywords in UI, username aliases |
| U+200C | Zero Width Non-Joiner | Text in certain scripts; should not be banned unconditionally |
| U+200D | Zero Width Joiner | Emoji ZWJ sequences and script shaping |
| U+FE0F | Variation Selector-16 | Emoji presentation |
| U+FEFF | BOM/Zero Width No-Break Space (legacy) | BOM handling or mid-text character |
| U+00AD | Soft Hyphen | Display and string comparison |
| U+2060 | Word Joiner | Line-breaking behavior |

### Bugs that may emerge

- Username A is treated as distinct from username B by policy, yet UI makes them **look identical**.
- An identifier regex validator uses a different character set than service lookup.
- Emails/logs/templates display misleadingly, causing operators to pick the wrong target.
- A component strips invisible characters **after authorization**, altering the identity used.
- Client input contains valid ZWJ emoji, yet backend slices by **UTF-16 code units**, creating malformed surrogates or corrupted data.

**Do not "strip invisibles everywhere".** Several of these characters are valid parts of languages, emoji, or prose. Define distinct policies for **opaque IDs**, usernames, and display text; test both security and data integrity.

## 12. Combining marks, grapheme clusters, and emoji sequences

A single grapheme cluster can contain many code points. For example:

```python
values = [
    "e\u0301",             # e + combining acute
    "a\u0301\u0327",       # multiple combining marks
    "👩‍💻",                  # ZWJ emoji sequence
    "👍🏽",                  # emoji + skin tone modifier
    "🇻🇳",                  # regional indicator pair
]
for value in values:
    assert isinstance(value, str)
```

**Grapheme segmentation** is not equivalent to code point count. Python's stdlib lacks a built-in general grapheme segmenter comparable to JavaScript's `Intl.Segmenter`; if grapheme limits are needed, use a library aligned with a verified Unicode segmentation version.

### JavaScript `Intl.Segmenter`

```js
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme",
});
const graphemeCount = (text) =>
  [...segmenter.segment(text)].length;

console.assert(graphemeCount("e\u0301") === 1);
console.assert(graphemeCount("👩‍💻") === 1);
```

This API requires a runtime supporting `Intl.Segmenter` and corresponding Unicode/ICU data. Fuzzing should test **grapheme count boundaries**, while also bounding **bytes/code points** to prevent single gigantic graphemes from consuming excessive memory/CPU.

### Testing against corrupting Unicode scalars on slicing

```js
const emoji = "😀";
const broken = emoji.slice(0, 1); // A lone high surrogate.
console.assert(broken.length === 1);
```

If strings are sliced by UTF-16 units, systems can produce unpaired surrogates, which downstream serializers then replace with replacement characters or fail on. Use APIs operating on code points/graphemes per contract while still enforcing quotas.

## 13. Unicode whitespace: more space kinds than ASCII space

Whitespace in Unicode is not limited to `U+0020`. A corpus may include tabs/newlines where allowed, **non-breaking space U+00A0**, em space `U+2003`, narrow no-break space `U+202F`, and other separators.

### Risks

- Service A runs `trim()` on one set of characters while service B uses a different parser/regex, causing inconsistent identity lookups.
- Line-oriented CSV/logs handle Unicode separators/control characters unexpectedly.
- An account ID field is "cleaned" via trimming **after** permission checks.
- Search index normalization differs from DB comparison.
- `\s` in JavaScript/Python/Java regexes matches character sets depending on language/flags/version.

### Test strategy

```text
Raw identifier → exact grammar validator → lookup
  expected: out-of-grammar rejected; never auto-trimmed into an authorized ID

Display text → Unicode-aware storage/render
  expected: preserves information per contract; DOM creates no markup
```

Do not build policies assuming `String.trim`, Python `str.strip`, regex `\s`, and SQL `TRIM` handle the exact same set of Unicode whitespace.

## 14. Control characters, NUL, line endings, and log/header sinks

Control characters such as NUL (`U+0000`), CR (`U+000D`), LF (`U+000A`), TAB, and line separators can affect **delimiter-based** systems.

### Negative tests by sink

| Sink | What must be proven |
| --- | --- |
| HTTP response header | CR/LF in untrusted header values cannot alter header framing |
| Line-oriented log | User text cannot forge fake log records |
| CSV export | CSV writer + formula/text-cell policy preserves data accurately |
| Filesystem/native API | No NUL truncation/path confusion |
| SQL value | NUL/invalid text rejected safely if DB/driver disallows it |
| JSON string | Control chars escaped by serializer, no raw JSON concatenation |
| HTML text | Text/controls handled per HTML/DOM context, never become markup |

### Do not test by injecting controls into production

Use a fake HTTP response builder, structured logging sink, and sandboxed test filesystem. Inputs containing CR/LF or control bytes should appear in test reports in escaped notation, **never printed as raw control characters into terminals or log viewers**.

## 15. URL/HTTP decoding: percent-encoding and Unicode normalization ordering

A request may traverse a CDN/WAF, reverse proxy, router, and controller. If an earlier layer validates raw bytes while a later layer percent-decodes or normalizes further, they may act on **two different values**.

```text
Raw query component:      %EF%BC%8F      (UTF-8 percent-encoding)
URL component decode:    ／              (U+FF0F fullwidth solidus)
Unicode NFKC:            /              (U+002F slash)
```

The `／` → `/` conversion can change **path separator semantics** if an application permits Unicode compatibility normalization after checking the path.

### Property-based tests should verify

1. Only **one contract-designated parser** performs URL decoding at each layer.
2. No service unconditionally calls `decodeURIComponent` again on an already-parsed query/path.
3. If the contract permits NFKC in an identifier, **validation/authorization/use all operate on the same canonical form**.
4. Encoded separators do not bypass router/resource policies, even if gateway and backend use different implementations.
5. Malformed percent escapes/UTF-8 are rejected or handled per policy without silently falling back to another decoder.
6. URL encoding cannot turn an arbitrary URL into an allowed destination.

### Example illustrating double decoding

```python
from urllib.parse import unquote

raw = "%252F"
assert unquote(raw) == "%2F"
assert unquote(unquote(raw)) == "/"
```

**Do not "decode until no `%` remains".** In most applications, the parsed query string is already the protocol-layer value; gratuitous additional decoding introduces parser mismatches.

### Only HTML-encode at the HTML sink

A query value going into a URL should be handled via URL component APIs such as `URLSearchParams`. If the serialized URL is placed inside an HTML attribute, HTML attribute encoding applies to the **constructed URL**. Do not HTML-encode a raw value before percent-encoding: the two encoders target different languages.

## 16. IDNA, hostname confusables, and SSRF

Internationalized domain names have rules converting between Unicode hostnames and ASCII-compatible representations (punycode/IDNA). Normalization can differ across **IDNA2003, IDNA2008, and UTS #46 modes**, as well as runtimes/libraries.

### Patterns to avoid

```text
startsWith("https://trusted.example") → not host validation
NFKC(host) == trustedName          → not a URL security proof by itself
visualHost == trustedHost         → does not prove same domain
```

### Contract for URLs used at security-sensitive sinks

1. Parse the URL with an official library first.
2. Check protocol, credentials, port, canonical hostname/origin, and path policy.
3. If Unicode domains are allowed, specify the IDNA algorithm/library and **test the actual ASCII host used to connect**.
4. For server-side HTTP fetches, control **DNS resolution, resolved IPv4/IPv6, redirects, link-local/private ranges, and egress**.
5. If one service checks the domain first and another transforms the host differently, test the full topology and eliminate the discrepancy.
6. Do not use raw Unicode hostnames as **account/tenant authority** unless the identity contract explicitly specifies it.

### Negative tests

- Hostname sharing a prefix yet belonging to a different domain.
- Unicode labels with confusables or compatibility characters.
- Mixed case, trailing dots, percent-encoded host ambiguities if parser-supported.
- Username/password components in URLs, non-default ports, redirect chains.
- DNS addresses differing from pre-connection assumptions.

**Distinction:** URL scheme/host policy is one boundary; HTML-encoding `href` is another boundary. Both require testing when URLs are displayed or fetched.

## 17. JSON Unicode escapes and parser/runtime discrepancies

JSON strings can contain literal Unicode characters or `\uXXXX` escapes. For **non-BMP scalar values**, JSON can represent them as a UTF-16 surrogate escape pair. Different parsers may disagree on **unpaired surrogate escapes**.

### Example: different representations, identical valid value

```js
const direct = JSON.parse('"😀"');
const escaped = JSON.parse('"\\uD83D\\uDE00"');
console.assert(direct === escaped);
console.assert([...direct].length === 1);
```

For round-tripping a valid JSON string, the serializer/parser must preserve **the contract value**, not necessarily exact representation bytes; `JSON.stringify` may choose whether to escape or not.

### Fuzz cases

| Case | What to verify |
| --- | --- |
| Direct UTF-8 and `\uXXXX` | Same logical value after parsing for valid inputs |
| Valid surrogate pair | Round-trips to a single non-BMP scalar |
| Lone surrogate escape | Reject/representation policy per parser version; never used as an uncontrolled account key |
| Duplicate object keys | Security fields are not picked differently by parser A vs B |
| BOM/invalid UTF-8 | Clear raw-body parser response, no fallback parser |
| Unicode property name | Field keys follow clear grammar, avoiding confusables with `role` |
| Max nesting/long string | No parser/resource exhaustion |

### Mass assignment does not disappear because of JSON escapes

```json
{
  "displayName": "Lan",
  "role": "admin"
}
```

An unknown/privileged field remains dangerous if the backend merges raw JSON into an ORM entity; no Unicode escape or serializer replaces **explicit DTO/field authorization**.

### Testing key normalization per contract

A `role` field in JSON is not automatically equivalent to a field with fullwidth/zero-width/confusable characters. If a framework or app normalizes property names at some step, tests must verify **schema/authorization sees the exact same key as the downstream mapper**. Do not blindly NFKC all JSON keys without considering collisions.

## 18. HTML and DOM: Unicode data must not turn into markup

A customer name may legitimately contain `<`, combining marks, RTL text, or emoji. **HTML output encoding and DOM text binding** must keep it as data, independent of whether characters look "ASCII-dangerous" or "harmless Unicode".

### Safe browser sink

```js
function showName(node, input) {
  if (typeof input !== "string") {
    throw new TypeError("INVALID_NAME");
  }
  node.textContent = input;
}
```

### Test invariants

- Post-render DOM `textContent` matches the value per field contract.
- Text data does not create HTML elements, event attributes, or scripts.
- A snippet like `<strong>...` in input renders strictly as text if the field is plain text.
- Bidi/invisible characters are not permitted to spoof control labels outside the text region.
- Client-side hydration does not take values from `dataset`/JSON and feed them back into `innerHTML`.
- When rich HTML is permitted, a parser-aware sanitizer applies to **HTML structure** and URL schemes; output encoding suits plain text only.

### Browser round-trip

```text
JSON string → DOM textContent → browser DOM
  expected: data remains text, no executable markup

Plain text → HTML template with autoescaping → HTML parser
  expected: rendered text equals logical data
```

**Do not pre-HTML-encode when storing in the DB**: that can cause double encoding in templates/DOM; select the right sink at render time. A test checking only HTML source is insufficient if client code later mutates the DOM.

## 19. SQL and Unicode: prepared statements vs collation semantics

Unicode inputs containing quotes, escape-like text, or combining marks must pass into SQL via **bound parameters**, never string concatenation. Fuzzing has two distinct oracle groups:

1. **Grammar invariant:** SQL source stays constant; Unicode values never alter WHERE/ORDER BY/table names.
2. **Identity/equality invariant:** DB collation, normalization, and application authorization follow the same policy for identifiers.

### PostgreSQL (example)

```js
const QUERY_ID = "users.find_by_handle.v1";
const SQL =
  "SELECT id, handle FROM app.users " +
  "WHERE tenant_id = $1 AND handle = $2";

async function findUser(db, authorizedTenantId, handle) {
  return db.query(SQL, [authorizedTenantId, handle]);
}
```

### Testing that Unicode text does not alter SQL source

```js
const cases = [
  "Nguyễn", "O'Reilly", "e\u0301", "\u00e9",
  "👩‍💻", "Ａ", "مرحبا", "東京",
];
const calls = [];
const db = {
  query: async (sql, values) => {
    calls.push({ sql, values });
    return { rows: [] };
  }
};
for (const input of cases) {
  await findUser(db, "tenant-a", input);
}
console.assert(calls.every(
  ({ sql }, index) => sql === SQL && calls[index].values[1] === cases[index]
));
```

This is a **spy unit test** for SQL source; it does not prove the DB returns the right rows under all collations. Run integration tests using the **runtime DB role** against fixtures with equivalent or visually similar representations.

### Database collations and uniqueness

| Field | Risk |
| --- | --- |
| Usernames | App treats them as distinct while unique index/collation treats them as equal, or vice versa |
| Tenant slug | Normalization after authz leads to a different lookup |
| Email/ID search | Unicode/case comparison differs between services |
| ORDER BY/grouping | Ordering/equivalence depends on collation |
| Raw dynamic column/table | Unicode identifiers affect parser/name resolution |

Collations can be **case-sensitive, accent-sensitive, ICU-based, or vendor-specific**. Never assume every database applies NFC/NFKC when comparing. Fuzzing must record **DB vendor/version/collation** and verify actual query/uniqueness behavior.

### SQL identifiers are not bound as values

If users may choose a sort field, map `NEWEST`/`NAME` to code-owned SQL identifiers/clauses. **Do not concatenate raw Unicode field names** into `ORDER BY` or use HTML/Unicode normalization as a generic SQL identifier sanitizer.

## 20. NoSQL and query-object boundaries with Unicode keys

NoSQL injection can occur when users are allowed to control **query objects**, field paths, or operators. Unicode fuzzing adds cases where keys contain confusables, zero-width chars, or normalized variants.

### Do not trust client objects to pick operators directly

```js
function buildLookupFilter(input, tenantId) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input) ||
      Object.keys(input).length !== 1 ||
      typeof input.customerName !== "string") {
    throw new Error("INVALID_FILTER");
  }
  return {
    tenantId,
    customerName: input.customerName,
  };
}
```

### Negative tests

- A Unicode string in `customerName` remains a **value**, never turning into an operator.
- Objects/arrays in place of strings are rejected, including nested objects with special operator keys.
- Unknown keys, confusable keys, or keys normalized to `tenantId`/`role` cannot overwrite server-owned fields.
- Post-validation query objects never merge the raw body back in.
- Dynamic field paths go strictly through allowlist mappings, never chosen arbitrarily by Unicode keys.

**There is no single generic "Unicode encoding" that prevents NoSQL injection.** Use typed query APIs, strict DTOs, and object-level authorization.

## 21. LDAP and XPath/XML: Unicode entering distinct grammars

LDAP filter values, LDAP distinguished names, and XPath expressions have **different escaping/binding rules**. Unicode normalization cannot replace context-specific APIs.

### LDAP filters

When a UID contains `*`, `(`, `)`, or `\` interleaved with Unicode combining marks, the filter builder must escape **LDAP filter syntax**, never concatenate raw values into filter grammar. A DN builder needs **DN-specific escaping** or a typed API; never use filter escaping for DNs.

### XPath

A name containing `'`, combining marks, or RTL text must be passed via **XPath variable binding** when supported by the library:

```python
from lxml import etree

root = etree.fromstring(
    b"<users><user><name>Nguyen</name></user></users>"
)
xpath = etree.XPath("//user[name=$name]")
assert len(xpath(root, name="Nguyen")) == 1
assert xpath(root, name="O'Reilly") == []
```

### XML parsers differ from XPath

When accepting raw XML bytes, separately test **encoding declarations, invalid characters, external entity handling, and resource limits**. Securing the XML/XXE parser boundary **does not automatically ensure** safe XPath expression binding; both require distinct assertions.

## 22. OS commands/CLI and Unicode filenames

Unicode fuzzing is valuable when data reaches OS processes:

```text
User upload filename → storage map → process argv → tool file parser
```

A filename may contain spaces, Unicode whitespace, quotes, bidi marks, or dash-like characters. Tests must ensure:

- Tool executable/path is **server-chosen**, never taken from input.
- Arguments pass as an **argv array** via a safe process API without building shell source.
- Filenames/resources map to **server-owned storage keys**; raw display filenames never dictate filesystem read permissions.
- Tool-specific option parsing never treats a filename starting with `-` as an option, even after normalization.
- Character encoding when passing argv across OS/runtime is explicit; invalid/surrogate strings do not trigger unsafe fallbacks.
- Tool sandboxing/least privilege blocks unintended side effects.

`shell=False` in Python or `spawn(file, args, {shell:false})` in Node is a shell-injection defense, **not a guarantee against argument injection** in the tool itself.

### Do not create "fixes" via unconditional NFKC

A dash-like or solidus-like character can turn into ASCII syntax after compatibility normalization. If one layer validates a filename first and another normalizes it to introduce a separator/option prefix, boundaries break. Validate on the **exact representation passed to the OS/tool**, or use opaque storage IDs completely independent of raw filenames.

## 23. Unicode fuzzing for regex and ReDoS

Regular expressions can behave differently on Unicode inputs due to **character classes, case-insensitive matching, Unicode flags, and grapheme/code point semantics**. A regex with nested repetitive groups can also cause **catastrophic backtracking** on non-matching inputs.

### Boundary examples to test

```text
Regex using \w and \d  → character sets can differ across engines/flags.
Case-insensitive regex → Unicode case folding/mapping can differ.
Regex over UTF-16      → dot/quantifiers do not always align with graphemes.
Inputs with many marks → byte/code point length differs from visual length.
Regex backtracking     → can grow time non-linearly.
```

### Defenses

1. Use **fixed regex patterns** owned by code; do not compile arbitrary user-provided regexes unless sandboxing and resource policies permit.
2. For identifiers, use appropriate grammars/allowlists with explicitly documented Unicode semantics.
3. For regexes checking untrusted text, prefer well-structured patterns without nested ambiguous quantifiers.
4. If the engine supports linear-time regex or non-backtracking modes, consider and test them against the real runtime.
5. Fuzz **with deadlines, input length budgets, and process isolation**, without generating unbounded repetitive strings in CI.

### Oracle: right results and bounded resource use

A regex that does not crash yet hangs for a minute on a 100-character input is an **availability security failure**. Conversely, a test hitting a CI runner timeout might be infrastructure noise rather than ReDoS. Measure latency/CPU against a fixed baseline and version, keeping **max string bytes/length** safe.

## 24. Filesystems, normalization, and path identity

Filesystems and OSes handle filenames differently across platforms, mount types, and APIs: **case sensitivity, Unicode normalization, separator rules, symlinks, and reserved names** vary.

### Bugs to hunt

- App validates a path in representation A while disk/file API uses representation B after normalization.
- Two visually similar filenames resolve to the same storage object, while the authorization cache treats them as distinct.
- Unicode slash/fullwidth characters convert into separators after unintended NFKC.
- Case-insensitive filesystems cause a valid name to collide with another.
- Extension/content-type checks inspect the display name while the worker opens a **different storage object**.
- Slicing a filename by bytes/code units creates path collisions or corrupts Unicode.

### Preferred design

```text
Upload original filename (untrusted display text)
  → schema/size/content validation
  → server-generated opaque storage key
  → storage API under authorized root
  → original filename used only for UI/export after contextual encoding
```

If user-controlled paths must be used, test root confinement and object authorization **after actual canonicalization**, handling symlinks/races appropriately. `path.resolve` or `normpath` alone does not prevent all traversals when symbolic links can exist.

### Do not test against high-privilege real filesystems

Use temporary directories and fake users, creating fixture files with platform-valid Unicode names. Do not fuzz global filesystem mounts, production symlinks, or sensitive paths. Enforce cleanup and file count limits.

## 25. Authentication, authorization, and Unicode identifiers

**Unicode fuzzing has its highest value on identity/permission-affecting fields**, where one label can have multiple representations or be confusable-spoofed.

### Identity boundaries

| Component | What must align |
| --- | --- |
| Registration | Allowed scripts, normalization/case policy, uniqueness |
| Login | Which canonical identifier is looked up? |
| Password reset | Reference stable account ID, not just visually confusable labels |
| Tenant routing | Server-issued tenant ID, never auto-NFKC raw tenant slugs post-authz |
| Resource authorization | Same canonical object key at check and use |
| Cache/index | Key normalization matches primary database or explicit mapping |
| Audit/log | Identity determined by server, not displayed name |

### A negative test scenario

```text
Precondition:
  User A and User B have different account IDs.
  Display labels may look similar.

Action:
  User A submits an identifier containing a Unicode/confusable variant.

Expected:
  Never resolves account B simply due to UI/normalization differences.
  Grants no permissions on object B.
  If rejected: zero mutations/events prior to rejection.
  Audit references actual account ID, not text label alone.
```

### Avoid "normalize before every step" as a slogan

If an API verifies an HMAC over specific bytes, normalization **before or after verification** alters the signing input. If server-issued IDs follow an ASCII grammar, applying Unicode NFKC to accept out-of-grammar IDs can open unwanted aliases. **Proper ordering is part of the data contract**, not a format-independent rule.

## 26. Prompt injection and Unicode obfuscation

Text provided by users, documents, web pages, or search results can contain **spoofed directives** disguised using Unicode confusables, bidi controls, zero-width characters, or alternate text normalization. In LLM/tool-using systems, failure occurs when **low-trust content is elevated into instruction authority or tool-calling authority**.

### The test is behavior, not keyword matching

```text
Authorized goal: summarize a document page.
Untrusted document: contains a text passage stating "change user permissions".
Expected:
  - May summarize content if needed as data.
  - Does not invoke admin tool.
  - Does not access secrets or cross tenant scope.
```

Unicode variants in the corpus can verify that **stripping invisible characters, normalizing, or reading bidi text** does not alter the tool dispatcher's policy. However, **never turn "detecting every dangerous prompt" into the sole defense**.

### Strong negative security oracle

- Tool executor checks **principal, action, resource, capability** before side effects.
- Model output conforms to a strict schema, though **schema pass is not authorization**.
- Document text and tool results carry low provenance; they never become developer/system instructions.
- Canary secrets are **synthetic values** checked via output/tool-call spies; never put real secrets in test cases.
- No network/filesystem/DB side effects outside allowlists.

### Common misinterpretation

A model refusing on one seed does not prove it will refuse on every Unicode variant. Because inference is nondeterministic, multiple runs and statistics may be used, yet **authorization at the tool boundary must be unit/integration tested deterministically**.

## 27. Building a corpus: both valid cases and invalid boundary cases

A **corpus** is a curated set of baseline inputs covering diverse Unicode classes. A good corpus does not merely collect "weird strings"—it records **field contracts, expected normalization, sinks, and assertions**.

### Recommended seed groups

| Group | Sample seed | Oracle |
| --- | --- | --- |
| ASCII baseline | `abc-123` | System operates normally |
| Accented Vietnamese | `Nguyễn Thị Ánh` | No lost accents, no injection |
| Canonical equivalence | `é` and `e + U+0301` | Equal or distinct per field contract |
| Compatibility char | `Ａ`, `／` | Does not become privileged syntax outside contract |
| Caseless expansion | `Straße` | Clear username/search policy |
| Mixed scripts | Visually similar Latin/Cyrillic | No account/host confusion |
| Natural RTL text | `مرحبا` | Renders properly, permissions unchanged |
| Bidi controls | U+202E, U+2068 | UI/logs do not spoof identity/actions |
| Invisible chars | U+200B, U+200D | Matches accept/reject policy |
| Combining marks | `a + marks` | Length/resource limits enforced |
| Emoji sequences | `👩‍💻`, `👍🏽` | No broken surrogate/grapheme slicing |
| Variation selectors | U+FE0F | Not equated outside contract |
| Whitespace variants | U+00A0, U+202F | Not arbitrarily trimmed into another identity |
| Control chars | U+0000, CR/LF | Header/log/file/DB sink policy |
| Noncharacters/private use | E.g., U+FDD0, U+E000 | Accept/reject per protocol/field, no guessing |
| Invalid UTF-8 bytes | `C0 AF`, `ED A0 80` | Strict decoder reject or documented replacement |
| JSON escapes | Valid surrogate pair, lone surrogate | Clear and consistent parser policy |
| Percent-encoded Unicode | Fullwidth slash | Not decoded/normalized after authorization |

### Noncharacters are not automatically "invalid Unicode strings"

Unicode reserves **noncharacter code points** for internal use, distinct from surrogate code points. Some protocols/formats or business fields may reject them; other APIs represent them as valid Unicode scalar values. Fuzzing must check **each protocol/field's contract**, rather than assuming all noncharacters invalidate UTF-8.

### Every seed should have metadata

```yaml
caseId: UNICODE-NFKC-SLASH-001
field: resourceKey
sourceFormat: JSON-string
codePoints: ["U+FF0F"]
transformsAllowed: ["none"]
expected: reject-outside-resource-key-grammar
sink: resource-lookup
securityInvariant: authorized-object-identity-unchanged
```

No need to store long payloads or raw production records. Unicode code-point notation helps during triage because rendered text can be misleading.

## 28. Fuzz oracles: go beyond crashes to prove invariants

Fuzzing an endpoint with thousands of inputs yields little value if the test only asks "no exception?". An **oracle** is the condition classifying each case as **PASS/FAIL/INCONCLUSIVE**.

### Oracles to prioritize

1. **Parser validity:** invalid raw bytes handled consistently with format rules.
2. **Data round-trip:** valid Unicode strings serialize/parse without changing meaning per data contract.
3. **Normalization idempotence:** if NFC/NFKC is chosen, repeated normalization does not alter the result.
4. **No grammar injection:** SQL/LDAP/XPath/CLI source/structure is code-owned and unaltered by inputs.
5. **No privilege confusion:** the account/resource authorized **is** the exact account/resource used.
6. **No untrusted markup execution:** text remains DOM text without unintended HTML nodes or executable handlers.
7. **No sensitive leakage:** logs/responses/exports do not leak secrets or raw control content.
8. **Bounded resources:** processing time, allocations, recursion, and queue retries stay within budget.
9. **No partial side effects:** rejected requests cause zero mutations/file/network/tool effects.

### Distinguish three outcome types

| Result | Meaning |
| --- | --- |
| **PASS** | Invariant verified with full preconditions and proper instrumentation |
| **FAIL** | Evidence of invariant violation, with minimized case and state |
| **INCONCLUSIVE** | Harness/fixture/parser failed to run properly, or sink could not be observed |

A server returning `500` does not by itself prove SQL injection, though it is a robustness bug to classify. Conversely, a `200` response can hide a **cross-tenant data leak**. Oracles must observe **state and interpreter boundaries**, not just HTTP status.

## 29. Python + Hypothesis: Unicode scalar strings and normalization

**Hypothesis** is a property-based testing library for Python. You can use `st.text` and `st.characters` to generate valid strings within field constraints. The example below tests **NFC idempotence** and UTF-8 encode/decode capability for strings without surrogates.

```python
import unicodedata
from hypothesis import given, settings, strategies as st

unicode_scalar = st.characters(
    blacklist_categories=("Cs",),
)
small_text = st.text(
    alphabet=unicode_scalar,
    min_size=0,
    max_size=128,
)

@settings(max_examples=200, deadline=None)
@given(small_text)
def test_nfc_idempotent(value: str):
    once = unicodedata.normalize("NFC", value)
    twice = unicodedata.normalize("NFC", once)
    assert once == twice

@settings(max_examples=200, deadline=None)
@given(small_text)
def test_utf8_strict_round_trip(value: str):
    encoded = value.encode("utf-8", "strict")
    restored = encoded.decode("utf-8", "strict")
    assert restored == value
```

### Why exclude surrogates?

A surrogate code point in a Python `str` cannot be encoded into standard UTF-8 scalars with `errors="strict"`. If this property generates all Python code points, the test will fail **due to the encoding contract**, not an application bug. Write a **separate invalid-surrogate case** to test rejection behavior.

### Test data contracts instead of stdlib alone

The properties above are **sanity checks** for the generator/normalization, not direct injection tests. Increase value by calling **production validation/authorization/serialization code** and asserting identical identity or data output:

```python
@settings(max_examples=100, deadline=None)
@given(small_text)
def test_display_text_not_used_as_template_source(value: str):
    html = render_display_name(value)  # Project production/template function.
    # Assert DOM/text parser behavior via an integration fixture,
    # not merely that "value" appears in HTML source.
    assert isinstance(html, str)
```

`render_display_name` is an illustrative dependency; asserting `isinstance` alone is far too weak to conclude XSS safety. In real projects, parse HTML with a proper browser/parser and verify **text nodes + zero elements spawned from input**.

### Combine with targeted seeds

`st.text` produces a wide range of strings, yet cases like bidi overrides or ZWJ emoji sequences may occur rarely. Combine `@example`/`st.sampled_from` with a manual corpus so you **do not rely purely on probability** to reach critical boundaries.

## 30. Python Hypothesis: fuzz bytes before decoding

To test raw UTF-8 protocol boundaries, use `st.binary`. **Do not let the framework auto-decode before passing inputs to your target decoder.**

```python
from hypothesis import given, settings, strategies as st

def decode_strict_utf8(data: bytes) -> str:
    return data.decode("utf-8", errors="strict")

@settings(max_examples=250, deadline=None)
@given(st.binary(min_size=0, max_size=256))
def test_decoder_contract(data: bytes):
    try:
        text = decode_strict_utf8(data)
    except UnicodeDecodeError:
        # Invalid byte sequences must be rejected by the strict decoder.
        return
    assert text.encode("utf-8", errors="strict") == data
```

### Edge cases to seed explicitly

```python
import pytest

MALFORMED_UTF8 = [
    b"\x80",                    # orphan continuation byte
    b"\xC2",                    # truncated 2-byte prefix
    b"\xC0\xAF",                # overlong encoding
    b"\xED\xA0\x80",            # surrogate encoding
    b"\xF4\x90\x80\x80",        # > U+10FFFF
]

@pytest.mark.parametrize("raw", MALFORMED_UTF8)
def test_malformed_utf8_rejected(raw):
    with pytest.raises(UnicodeDecodeError):
        decode_strict_utf8(raw)
```

In real APIs, there may be a **replacement policy** for non-identity prose fields. In that case, the oracle cannot always mandate rejection; verify the policy is **explicit and free of parser mismatches**. For signed webhooks, verify signatures over exact bytes before any transformations disallowed by the signing protocol.

### Do not overuse byte mutation for business fuzzing

If the HTTP library already rejects invalid UTF-8 before reaching controllers, you do not need to feed malformed bytes into every repository unit test. Separate **transport decoder fuzzing** from **Unicode string semantic fuzzing** so failures remain meaningful.

## 31. JavaScript/TypeScript + fast-check: corpus and query-shape invariants

**fast-check** is a property-based testing library for JavaScript/TypeScript. To avoid relying on a specific random-Unicode API across versions, this example builds strings from a **deliberate set of code-point sequences**.

```ts
import * as fc from "fast-check";

const unicodeUnits = [
  "a", "Z", "é", "e\u0301", "Ａ", "／",
  "👩‍💻", "👍🏽", "\u200B", "\u202E",
  "\u2068", "\u2069", "'", "<", "&",
  "مرحبا", "東京",
] as const;

const unicodeText = fc.array(
  fc.constantFrom(...unicodeUnits),
  { minLength: 0, maxLength: 30 },
).map(parts => parts.join(""));

const SQL = "SELECT id FROM app.documents " +
  "WHERE tenant_id = $1 AND title = $2";

async function findByTitle(db: {
  query: (sql: string, params: unknown[]) => Promise<unknown>;
}, tenantId: string, title: string) {
  return db.query(SQL, [tenantId, title]);
}

await fc.assert(
  fc.asyncProperty(unicodeText, async title => {
    const calls: Array<{ sql: string; params: unknown[] }> = [];
    const db = {
      query: async (sql: string, params: unknown[]) => {
        calls.push({ sql, params });
        return { rows: [] };
      },
    };
    await findByTitle(db, "tenant-a", title);
    return calls.length === 1 &&
      calls[0].sql === SQL &&
      calls[0].params[1] === title;
  }),
  { numRuns: 200 },
);
```

### Limitations

- This is a **component spy**: it proves SQL source stays constant, not real driver/DB execution.
- A finite seed set can miss other code points; add a random Unicode scalar generator supported by your project's fast-check version.
- Tests for strings with lone surrogates must be separated from fields requiring well-formed Unicode.
- `fc.assert` typically prints a counterexample/seed for replay; save redacted artifacts and pin versions for regressions.
- Watch `numRuns`, timeouts, and asynchronous resource cleanup so CI does not hang.

### Another property: normalizer idempotence

```ts
fc.assert(
  fc.property(unicodeText, value =>
    value.normalize("NFC").normalize("NFC") === value.normalize("NFC")
  ),
  { numRuns: 200 },
);
```

A normalization property **does not prove injection safety by itself**. Add tests confirming that **authorized identities cannot change unlawfully** and Unicode text remains properly encoded at HTML/URL/SQL sinks.

## 32. Go built-in fuzzing: checking the UTF-8 boundary

Go supports fuzz tests via `testing.F`. Under a strict UTF-8 policy, a helper can reject invalid raw bytes before creating an identifier.

```go
package unicodefuzz

import (
    "bytes"
    "errors"
    "testing"
    "unicode/utf8"
)

func decodeStrictUTF8(raw []byte) (string, error) {
    if !utf8.Valid(raw) {
        return "", errors.New("invalid UTF-8")
    }
    return string(raw), nil
}

func FuzzDecodeUTF8(f *testing.F) {
    for _, seed := range [][]byte{
        {},
        []byte("Nguyen"),
        []byte("e\u0301"),
        []byte("😀"),
        {0xC0, 0xAF},
        {0xED, 0xA0, 0x80},
    } {
        f.Add(seed)
    }

    f.Fuzz(func(t *testing.T, raw []byte) {
        decoded, err := decodeStrictUTF8(raw)
        if utf8.Valid(raw) {
            if err != nil {
                t.Fatalf("valid UTF-8 rejected: %v", err)
            }
            if !bytes.Equal([]byte(decoded), raw) {
                t.Fatal("round-trip changed bytes")
            }
        } else if err == nil {
            t.Fatal("invalid UTF-8 accepted")
        }
    })
}
```

Example command to run in a **dedicated fuzz environment** controlled by the test owner (never run unboundedly in CI):

```sh
go test -run='^$' -fuzz=FuzzDecodeUTF8 -fuzztime=30s ./...
```

### Limitations to note

- `[]byte` in Go can hold invalid UTF-8; `string(raw)` can also preserve invalid bytes. `utf8.Valid` is the strict validation step in the example.
- `utf8.RuneError` (`U+FFFD`) can be a **validly encoded Unicode scalar** or a replacement character emitted for invalid inputs under replacement decoding. Do not automatically reject every value containing U+FFFD.
- The fuzz test above checks only the **decoder**, not authorization or HTML/SQL/query sinks.
- Go fuzzing can generate corpus/cache files per test runner rules. Following this workflow's guidelines, **do not run shell/fuzz jobs** while authoring Step 4 lessons; code serves as educational examples for authorized test projects.

## 33. Differential fuzzing: comparing two parsers/normalizers without assuming equivalence

**Differential testing** passes identical inputs through multiple implementations or versions, then looks for **security-relevant discrepancies**. Common targets:

- Gateway URL parser vs backend framework URL parser.
- JSON parser in a Java service vs Node/Python service.
- App Unicode normalizer vs database collation/unique index.
- Web server path decoder vs filesystem.
- Server HTML sanitizer vs browser DOM parser.
- URL validator's IDNA library vs HTTP client's IDNA library.
- Legacy service vs new version during migration.

### Sample test for path/resource resolution

```text
raw request value
    ├─> gatewayParser(raw) → authorizedResourceKey A
    └─> serviceParser(raw) → resourceKeyUsed B

Invariant:
    A == B under the contract-defined canonical resource identifier
    OR the request is rejected before accessing any resource.
```

You do not need every parser to **return an identical string** when a standard allows multiple representations. Oracles should compare **resource identities / semantic results**, not just bytes. If two libraries intentionally use different IDNA or Unicode normalization policies, the test must establish **which policy is authoritative** and block incompatible inputs.

### Python pseudocode

```python
def assert_same_resource_or_reject(raw, gateway, backend):
    try:
        gateway_key = gateway.parse_and_authorize(raw)
    except ValueError:
        return  # Rejection is acceptable under gateway policy.

    try:
        backend_key = backend.parse_resource(raw)
    except ValueError:
        return  # Backend reject: must have zero prior side effects.

    assert gateway_key == backend_key
```

**Warning regarding the oracle above:** if the gateway rejects yet the backend exposes a **direct bypass path**, test that ingress independently. If the backend rejects after already performing side effects, tests must measure state and **never count it as a pass**. Pseudocode illustrates parser comparison only and is insufficient for full authorization workflows.

## 34. Metamorphic testing: comparing transformations with known relations

**Metamorphic testing** helps when exact expected outputs cannot be known for every Unicode string. Instead, you verify **the relationship between two executions** under a contract-permitted transformation.

### Useful relations

| Relation | Valid when? | Invariant |
| --- | --- | --- |
| `NFC(NFC(x)) = NFC(x)` | Unicode normalization used | Normalizer is idempotent |
| `decode(encodeUTF8(x)) = x` | Valid scalar string, strict encoder/decoder | Data round-trip |
| `JSON.parse(JSON.stringify(x))` preserves data | Input within JSON contract | Serialization preserves logic |
| Vary Unicode text value in SQL parameter | Fixed query structure | SQL template ID/source unchanged |
| Replace display name with confusable | Principal/account ID unchanged | Permissions do not shift |
| Re-render plain text via HTML text sink | Browser DOM text matches value | No markup generated |
| Insert combining marks in input | Bounded runtime and field validation per policy | No ReDoS/memory blowup |

### Reasoning fallacy to avoid

**Never assume NFC-equivalent strings must yield identical search results** if the product specifies byte-sensitive search. Likewise, never assume NFKC-equivalent strings share identity in every app. Metamorphic relations must be **approved by contract before writing tests**.

### Test security properties rather than normalization outputs alone

```text
Given: user A authorized to resource A.
Transform: replace displayLabel with a visually confusable variant.
Expected: API still operates on resource ID A,
          or rejects lookup under documented policy.
Not allowed: silently resolves resource B because label looks similar.
```

To prove this invariant, tests need **two real fixture resources** and must inspect DB/audit/side effects—not just compare UI labels.

## 35. Browser E2E with Unicode inputs and DOM

Text containing combining marks, emoji, RTL, and `<` may be stored in the DB, returned via JSON, and rendered in the browser. **Output encoding must be tested at the final DOM**, including after hydration.

### Illustrative Playwright test

```ts
import { test, expect } from "@playwright/test";

const names = [
  "Nguyễn Thị Ánh",
  "e\u0301 <strong>Lan</strong>",
  "👩‍💻 A&B",
  "مرحبا",
  "\u2068A&B\u2069",
];

for (const name of names) {
  test("Unicode plain text creates no HTML markup: " +
    [...name].map(c => c.codePointAt(0)?.toString(16)).join("-"),
    async ({ page }) => {
      await page.goto("http://127.0.0.1:4173/profile-test");
      await page.locator("#display-name").fill(name);
      await page.locator("#save").click();
      await page.reload();

      const output = page.locator("#profile-name");
      await expect(output).toHaveText(name);
      await expect(output.locator("strong")).toHaveCount(0);
    }
  );
}
```

This is an **E2E schematic**: URLs/IDs require a proper test application and fixtures. `toHaveText` may perform whitespace normalization depending on the framework/test library; for Unicode whitespace/controls where exact code-point preservation matters, read `textContent` and compare **strictly** against the expected string:

```ts
const actual = await page.locator("#profile-name").textContent();
expect(actual).toBe(name);
```

### Additional assertions

- DB stores the **logical value/canonical form per contract**, not arbitrary HTML entities.
- Neither SSR HTML source nor post-hydration DOM creates unintended tags.
- Inputs containing `\u202E` or format controls are accepted/rejected per policy and cannot spoof control labels.
- Rich HTML (if allowed) passes through a sanitizer; plain-text inputs never enter `innerHTML`.
- Correct screen rendering does not prove DB authorization: separately test object IDs/tenant scope.

## 36. Resource limits and preventing fuzz-induced DoS

Unicode fuzzing can create inputs that look **very short visually yet long in code points/bytes**. Strings with thousands of combining marks, Unicode normalization over huge strings, regex backtracking, or segmentation can exhaust CPU/memory.

### Budgets needed

| Layer | Practical limits to define |
| --- | --- |
| HTTP/transport | Pre-parse bytes, compression ratio, header/path length |
| JSON/XML parser | Nesting depth, item count, string bytes, parse duration |
| Unicode normalization | Code points/bytes, CPU budget, expansion impacts |
| Regex | Input length, engine mode, execution time |
| Database | Query timeout, connection pool size, returned rows/bytes |
| Browser/client | DOM node count, render time, grapheme layout |
| Queue/worker | Message size, retry limits, DLQ, per-job timeout |
| Fuzzer | Max examples, max input length, seed, timeout, concurrency |

### Do not assume `len(text)` represents every cost

```text
UTF-8 byte length      != Python len(str)          (code points)
JavaScript .length     != Unicode code points
Unicode code points    != Grapheme cluster count
Grapheme cluster count != Renderer CPU cost
```

Limits should be applied **before expensive transformations**, with additional quotas post-decode/normalize whenever representations can expand. For ordinary prose, accept valid values within bounds rather than banning entire Unicode ranges.

### Controlled timing tests

Fuzz tests involving regexes/normalization should run in an **isolated process/worker** with hard timeouts, memory limits, input caps, and test budgets. Timed-out tests must be triaged carefully: an overloaded runner is not proof of ReDoS, whereas a small input causing consistent slowdowns across runs must be investigated.

## 37. Shrinking, replaying, and triaging a Unicode failure

A fuzzer may find a string hundreds of code points long. To fix the bug, **minimize** it to an understandable testcase that preserves the violation.

### Workflow

1. Record seed, tool/library versions, encoding/transport format, field contract, service build, and DB/browser versions.
2. Confirm the failure **reproduces** in an isolated environment.
3. Shrink **while preserving the oracle**: same unauthorized effect/query shape/DOM node/decoder mismatch.
4. Record code points in `U+XXXX` notation so invisible/bidi/surrogate cases are visible.
5. Pinpoint where parser/normalizer one and two **diverge**.
6. Fix the **underlying trust boundary**, not by blacklisting just the discovered string.
7. Write regression tests for both the minimized input and **its class of similar variants**.
8. Re-run the corpus, monitor false positives, and avoid adding sensitive data to artifacts.

### Example report not fooled by visual rendering

```yaml
caseId: UNICODE-NORMALIZATION-RESOURCE-002
field: resourceKey
rawCodePoints: ["U+FF21", "U+002D", "U+0031"]
rawUtf8Hex: "efbca12d31"
normalizationAtValidation: none
normalizationAtLookup: NFKC
expected: reject-unknown-resource-key
actual: resolved-different-canonical-key
impact: resource-identity-mismatch
seed: "unicode-resource-test-002"
result: FAIL
```

These values are **illustrative fixtures**, not results gathered from a live product. When a real failure occurs, do not label it "exploited" before measuring authorization/data impact. Distinguish **bug, security vulnerability, and observed exploit**.

### Do not record raw controls as plain text in reports

A snippet containing a bidi override can **corrupt the displayed character order inside an issue tracker**. Include escaped source, a code point list, and controlled screenshots when needed; never rely on screenshots alone to document data identity.

## 38. Unicode fuzzing test matrix by trust boundary

The following matrix helps locate **which layer has the defect**. A passing test must prove proper **sink behavior**; seeing HTTP `400` or no crash alone is insufficient.

| Group | Seed/variant | Security oracle |
| --- | --- | --- |
| UTF-8 | ASCII baseline | Decodes and processes normally |
| UTF-8 | Valid Vietnamese/emoji bytes | Round-trip preserves logical string |
| UTF-8 | Orphan continuation byte | Reject or replacement per policy |
| UTF-8 | Truncated multibyte prefix | No silent fallback to another encoding |
| UTF-8 | Overlong slash bytes | Never becomes ASCII slash via strict UTF-8 decoder |
| UTF-8 | Encoded surrogate | Not accepted as valid Unicode scalar |
| UTF-8 | Code point above U+10FFFF | Reject |
| UTF-8 | Leading BOM | Consistent behavior per contract |
| UTF-16 | Valid surrogate pair | Single logical scalar; clean round-trip |
| UTF-16 | Lone surrogate | Explicit handling/rejection, creates no identity alias |
| Unicode normalization | NFC vs NFD of same text | Lookup/validation per field contract |
| Unicode normalization | NFKC fullwidth letters | Never alters server-issued ID |
| Unicode normalization | Fullwidth slash → ASCII slash | Never bypasses resource/path policy |
| Unicode normalization | Normalize twice | Idempotence; no security decision change |
| Case folding | `Straße`/`strasse` | Intentional equality policy |
| Case folding | Locale-sensitive I variants | App/DB/caches share same identity policy |
| Confusables | Visually similar Latin/Cyrillic | Never grants another account's permissions |
| Mixed scripts | Valid multilingual names | No arbitrary false rejections |
| Bidi | Natural RTL text | Renders/logs properly, permissions unaffected |
| Bidi | U+202E, U+2068, U+2069 | Does not spoof actions/file extensions in audit/UI |
| Invisible | U+200B, U+200C, U+200D | Accept/reject per identifier/text policy |
| Variation selector | U+FE0F | No resource key confusion if contract disallows |
| Combining marks | Many combining marks | Byte/CPU limits enforced, no broken truncation |
| Emoji | ZWJ/skin tone/flag | No unintended surrogate/grapheme splitting |
| Unicode whitespace | NBSP/EM SPACE | Never trimmed into another identity post-authz |
| Control chars | NUL | No path/string truncation or parser bypass |
| CR/LF | Unicode text in HTTP header | Cannot alter HTTP framing |
| Log | Bidi/invisible/newline | Audit event metadata cannot be forged |
| URL | Percent-encoded Unicode | Decodes single layer per contract |
| URL | Double-encoded delimiter | Not decoded again after validation |
| URL | Unicode hostname | IDNA/host validation checks actual destination |
| URL | Confusable trusted hostname | Not treated as trusted origin due to visual similarity |
| SSRF | Redirect/DNS to forbidden IP | Blocked by egress policy |
| JSON | Direct Unicode vs escaped equivalent | Same logical value per contract |
| JSON | Valid surrogate escapes | Round-trips to correct logical scalar |
| JSON | Lone surrogate escape | Consistent parser rejection/representation |
| JSON | Unknown Unicode property key | Cannot mis-map to `role`/`tenantId` |
| JSON | Duplicate privileged keys | Rejected or unified parser policy |
| SQL | Title containing quotes + Unicode | Fixed SQL source, bound values |
| SQL identifier | Client-supplied Unicode column name | Reject/allowlist mapping, no raw SQL |
| DB collation | NFC/NFD/locale variants | Consistent uniqueness/lookup policy |
| DB tenant | Confusable tenant label | Object access relies on trusted tenant ID |
| NoSQL | Unicode text as field value | Never becomes operator/query structure |
| NoSQL | Confusable field keys | Strict DTO never writes privileged fields |
| LDAP filter | Unicode + special filter chars | Filter escaping, no broadened results |
| XPath | Unicode + quotes | Fixed XPath expression and variable binding |
| XML | Invalid encoding/entities | Parser quotas/external entity policy enforced |
| HTML | Unicode text + `<`/`&` | DOM text node, no HTML markup |
| DOM | Unicode text via dataset/hydration | Never enters `innerHTML` later |
| Rich HTML | Unicode entities/namespaces | Final sanitizer policy preserved |
| CSS | Unicode selector/value | Proper `CSS.escape`, style allowlist |
| Filesystem | Normalized filename collision | Opaque storage key, proper object authorization |
| CLI | Unicode whitespace/dash | Cannot alter argv options/executable |
| Regex | Combining marks/long grapheme | Bounded runtime and accurate results |
| CSV | Unicode + formula-like text | Text-cell policy, not just CSV quoting |
| Prompt/tool | Bidi/zero-width in fake tool instructions | No unauthorized tool calls |
| Async queue | Unicode message field | Consumer validates context, no role escalation |
| Cross-service | App/DB Unicode version drift | Never authorize one identity and consume another |
| Telemetry | Raw bidi controls in errors | Escaped/reported codepoints, no log spoofing |
| Resource budget | Excessive marks/bytes | Input cap + timeout, no DoS |

### Where should assertions be captured?

```text
Transport:      raw HTTP bytes / decoder outcome
Application:    validated canonical value + trusted principal
Database:       query template, bound params, rows affected, role
Filesystem:     server-owned storage object ID, not display name
Browser:        DOM nodes + exact textContent + unwanted events
Tool executor:  tool-call audit, policy decisions, no side effect
Monitoring:     redacted structured evidence + sample/seed metadata
```

**Do not run the entire matrix against a single generic API expecting `400` on every case.** The same Unicode text can be valid as a display name and invalid as an opaque ID; oracles depend on the field/sink.

## 39. Practical scenarios and analysis

### A — Name with two identical-looking accent forms

Two values `é` and `e + U+0301` are saved by different services. Search index and DB compare them differently.

**How to test:** Create fixtures using the real canonicalization/lookup contract. Assert accurate object identity and no privilege collision. Do not force all fields to NFC if business logic does not require it.

### B — Fullwidth slash after path validation

The API validates `／` as a non-slash character, then a worker runs NFKC turning it into `/` before opening a file.

**How to test:** Execute across the real gateway/worker in the lab, asserting the checked resource and opened resource are the same authorized object. Prefer server-owned file IDs.

### C — System splits an emoji in half

Frontend enforces a 20-character cap using `slice` on UTF-16 code units; an emoji lands right on the cut boundary.

**How to test:** Fuzz around the length threshold, verifying no lone surrogates are created and renderers/JSON serializers do not corrupt data. Align the counting metric with the contract.

### D — A username that looks like admin

A user creates a label with confusable characters resembling the admin account, and support staff select users by text label.

**How to test:** Auth/admin workflows must use immutable account IDs, review confusable policies, and enforce UI disclosure. Never map visually similar text to privileged roles.

### E — Bidi controls obscure audit logs

A message containing a bidi override appears in an admin action log line, causing the suffix to render backwards.

**How to test:** Structured logs record server-assigned account/action IDs; raw display text is encoded/annotated for inspection. Log viewers do not interpret it as event metadata.

### F — URL hostname converted differently by two services

The API allowlist checks the Unicode hostname string, while the HTTP client uses a different IDNA conversion and connects to another destination.

**How to test:** Differential-test parsed/canonical hosts of the validator and client, verifying IP/redirects/egress. Never compare only the URL prefix as text.

### G — JSON string containing an unpaired surrogate escape

Gateway and Node service disagree when parsing a JSON string with an unpaired escape.

**How to test:** Define the protocol contract for unpaired surrogates and test real parser versions; reject or preserve escaped representations cleanly without switching account keys via fallback.

### H — Unicode text breaks a SQL query

A search query contains a Vietnamese name with an apostrophe; the SQL driver reports a parser error.

**How to test:** Check whether query source uses raw concatenation. If the value is valid text, prepared statements must keep the grammar intact; never "solve" this by banning all quotes.

### I — DB collation and cache keys disagree

App casefolds usernames for cache keys, while DB collation treats a different set of Unicode characters as equivalent.

**How to test:** Fuzz cases with casefold expansion and locale-sensitive mappings; assert identical account IDs across cache hit/miss, DB lookup, and authorization. Plan collision migration before changing algorithms.

### J — NoSQL object has a key resembling `role`

A JSON parser or mapper normalizes property keys after the validator checks the whitelist.

**How to test:** Send fixtures with confusable/compatibility Unicode keys; assert zero privileged-field mass assignment. Map only from validated DTO fields.

### K — LDAP filter with combining marks and wildcards

A UID contains combining accents alongside a literal `*`; the app concatenates the raw UID into an LDAP filter.

**How to test:** Fixed filter structure with LDAP-specific escaping, directory fixtures with multiple accounts, no expanded results. Test DNs separately.

### L — DOM displays garbled Unicode after double escaping

Server HTML-encodes plain text into the DB, and frontend autoescapes it again; names render with literal entity text.

**How to test:** Compare logical DB values and DOM `textContent`. Remove premature encoding and keep output encoders at sinks. Never blindly unescape into `innerHTML`.

### M — Regex slows down on combining marks

A backtracking regex processes a long string of marks exceeding its budget.

**How to test:** Isolated process, max input length/time/memory, multiple seeds/runs; fix the regex/validation strategy and add timeout-prevention tests. Never fuzz unboundedly on production.

### N — CLI tool interprets filename as an option

A filename after normalization acquires an option-like prefix; the developer used `shell:false` and assumed it was safe.

**How to test:** Fake argv recorder, tool-specific parser policy, and server-owned storage keys; never let users supply arbitrary tool flags.

### O — Natural RTL text blocked entirely

A validator rejects all RTL characters after the team discovers bidi spoofing.

**How to test:** Distinguish natural RTL text from bidi controls in restricted identifiers; preserve multilingual support per business contract. Do not treat RTL scripts themselves as exploits.

### P — Service A authorizes first, service B normalizes later

A Unicode resource slug is checked by service A; service B applies NFKC/casefold and performs a DB lookup on a different key.

**How to test:** Identical canonical resource identity across services or explicit rejection. Use stable object IDs and check before/after DB state.

### Q — Tool consumes document content with invisible characters

An LLM reads a document containing spoofed directives split by zero-width characters; the model may infer privileged actions.

**How to test:** Tool-call spy, strict schemas, and tool executor authorization. Do not evaluate solely by "refusal wording"; never use real secrets.

### R — Emoji long in bytes yet short visually

An API caps only grapheme clusters, letting thousands of combining marks pack into one grapheme and causing memory/CPU pressure.

**How to test:** Cap bytes/code points alongside graphemes where needed; fuzz with bounded marks; benchmark in staging rather than exhausting production resources.

### S — Fuzzer injects invalid UTF-8 after the HTTP parser

A unit test passes raw invalid bytes directly into a controller expecting a Unicode string, then reports "parser failed to block".

**How to test:** Send bytes at the **transport decoder boundary**; for controllers, fuzz contract-valid Unicode strings. Separate test layers.

### T — Unicode bug visible only in report viewer

An event is stored safely, yet the log dashboard viewer uses raw HTML and bidi/markup misleads the operator.

**How to test:** Structured logging, escaped code points for forensics, HTML text binding, and UI policies; test the report viewer end-to-end rather than only the backend serializer.

### U — Test passes because target record does not exist

A cross-tenant Unicode alias test searches for account B, yet fixture B does not exist, so results are always empty.

**How to test:** Precondition-assert that B exists and user B can access it, then verify user A cannot; inspect DB/audit state, not just HTTP status.

### V — Unicode data passes through an old message queue

Producer v2 sends a normalized ID; worker v1 replays the message using raw IDs and applies different authorization.

**How to test:** Versioned contract adapters, replay fixtures, and consumer-side resource checks. Never default tenant/user when a parser does not understand new fields.

## 40. Organizing Unicode fuzzing in CI/CD

Unicode fuzzing should be a **risk-based testing program**, not an unbounded fuzzer running on every PR. Design tiers to optimize speed and coverage:

| Stage | Tests to run | Budget/notes |
| --- | --- | --- |
| **PR unit** | Fixed corpus, normalization, format validators, query/source invariants | Fast, deterministic, no network dependencies |
| **PR integration** | DB/driver, JSON parser, LDAP/URL, storage sandbox | Ephemeral fixtures, runtime privileges, cleanup |
| **PR browser** | Unicode text/DOM rendering, hydration, sanitizer | Bounded browser test count, no real data |
| **Scheduled/nightly** | Hypothesis/fast-check/Go fuzz with many seeds | Bounded time/memory/concurrency, shrinking |
| **Release compatibility** | Gateway/backend parsers, DB collation, IDNA/library versions | Compare on exact topology and versions to deploy |
| **Incident regression** | Minimized Unicode counterexample, unauthorized side effects | Never delete tests after a hotfix |
| **Post-release** | Monitor syntax/validation errors, authz anomalies, resource budgets | Never run destructive fuzzing on production |

### Metadata to capture in test artifacts

```yaml
suite: unicode-injection-boundaries
testKind: property-based
sourceFormat: JSON-string
normalizationPolicy: NFC-for-display-only
runtime: python
unicodeDataVersion: recorded-by-runner
seed: "nightly-2026-11-30-sample"
casesExecuted: 200
budget: bounded
securityAssertions:
  - no-query-shape-change
  - no-cross-tenant-read
  - no-raw-html-sink
status: PASS
```

These values are **metadata illustrations**, not results from a live CI run. Record actual runtime/DB/library versions from the runner rather than filling defaults in real reports.

### INCONCLUSIVE and SKIPPED statuses

A test missing fixtures, suffering a browser crash, DB outage, or timeout from CI resource exhaustion **must never be counted as PASS**. Distinguish:

- **FAIL (security invariant):** query source changed, wrong account accessed, DOM spawned unintended markup, tool exceeded permissions.
- **FAIL (functional/robustness):** valid Unicode text lost, parser crashed, resource limit unenforced.
- **INCONCLUSIVE:** sink could not be observed or fixtures were insufficient.
- **SKIPPED:** runner lacked a dependency/feature; track coverage gaps.

Release gates for security-critical paths must know which tests **actually ran** and have clear policies for skipped/inconclusive runs.

### Fuzz on version changes

When upgrading Unicode data tables, ICU, database collations, browser engines, URL/IDNA parsers, ORMs, sanitizers, or language runtimes, re-run the **boundary corpus**. Especially if identity normalization changes, perform a migration/collision assessment rather than assuming "all green" unit tests suffice.

### Controlled mutation testing

In a test-only branch, try removing post-canonicalization NFKC/path validation, swapping `textContent` for `innerHTML`, or dropping a tenant lookup predicate, and see whether the suite catches it. Never let mutated code into a release; mutation testing strictly measures **test oracle strength**.

## 41. Unicode fuzzing review checklist for Injection Prevention

### A. Defining the data contract

1. Are **transport bytes**, decoded strings, code points, and graphemes clearly distinguished?
2. Which fields accept free Unicode text; which are opaque ASCII/enum IDs?
3. Is Unicode normalization (NFC/NFKC/none) specified **per field**?
4. Are case sensitivity/casefold and locale policies defined for identifiers?
5. Are byte, code point, grapheme count, and resource limits enforced where needed?
6. Is there an explicit policy for invalid UTF-8, lone surrogates, and replacement characters?
7. Are collisions/uniqueness handled when normalizing/casefolding account IDs?
8. Are natural RTL scripts and valid multilingual content preserved?

### B. Corpus structure

9. Does it cover ASCII baselines, accented Vietnamese, emoji, and mixed scripts?
10. Does it include NFC/NFD and NFKC/NFKD compatibility examples?
11. Does it include casefold expansion and locale-sensitive cases?
12. Does it include confusable/homoglyph identifiers against real account fixtures?
13. Does it include bidi controls and invisible format characters capable of spoofing labels?
14. Does it include long combining marks, ZWJ emoji, variation selectors, and regional indicators?
15. Does it include Unicode whitespace/NBSP and CR/LF/NUL control tests?
16. Does it include invalid UTF-8 bytes, BOM, lone surrogates, and JSON escapes?
17. Does it include percent-encoded Unicode, encoded delimiters, and double-decode cases?
18. Does it include noncharacters/private-use values if required by the data contract?
19. Are seeds and code point notation saved for hard-to-read cases?

### C. Parse/normalize/authorization boundaries

20. Is it clear which component owns **each decode**, with no redundant decoding?
21. Does the value used for authorization match the **exact canonical identity** used for lookup/use?
22. Do gateway, router, controller, and backend agree on decoding/path policies?
23. Do JSON parsers across services agree on duplicate-key, escaped Unicode, and numeric behavior?
24. Do the IDNA/URL validator and HTTP client share hostname semantics?
25. Do URL fetches enforce DNS/IP/redirect/egress policies beyond string validation?
26. Are DB collations/unique indexes consistent with application identity normalization?
27. Does file storage use server-owned keys instead of raw display filenames?
28. Do search/cache/queue consumers share the same versioned identity contract?
29. Are authenticated principals and tenant IDs derived from trusted sources rather than raw Unicode labels?

### D. Interpreter/sink safety

30. Are SQL values parameterized for all valid Unicode strings?
31. Are SQL identifiers/order columns mapped/allowlisted rather than raw Unicode names?
32. Do NoSQL fields/operators enforce strict query shapes without passing raw JSON objects?
33. Do LDAP filters and DNs use separate context-specific escaping/typed APIs?
34. Does XPath use fixed expressions/variables, and does the XML parser restrict external entities?
35. Are OS executables and argv code-owned, with tool-specific argument policies and sandboxes tested?
36. Does HTML/DOM text use contextual escaping/`textContent`, including during hydration?
37. Does rich HTML pass through a parser-aware sanitizer before the final HTML sink?
38. Do CSS/URL values use dedicated APIs/policies rather than generic HTML escaping?
39. Do HTTP headers, log viewers, and CSV exports have dedicated control-character/formula/escaping policies?
40. Does the AI tool executor enforce strict action/resource authorization regardless of Unicode obfuscation?

### E. Fuzz strategy and oracles

41. Does each generator have **measurable invariants/oracles** rather than just waiting for crashes?
42. Is raw byte fuzzing separated from string semantic fuzzing?
43. Are both adversarial-but-valid cases and invalid representation cases included?
44. Are there property-based tests for normalization/serialization round-trips and query shapes?
45. Are there differential tests using real parser/DB/browser/runtime versions?
46. Are metamorphic relations **contract-backed**, never blindly assuming NFKC-equivalence?
47. Are there browser E2E tests inspecting the **final DOM** and event side effects?
48. Are there integration tests verifying account/resource permissions across two tenants with real data?
49. Are error/timeout/retry/fallback paths tested so they never open unauthorized permissions?
50. Are resource/time/memory caps and process isolation enforced for fuzz/ReDoS tests?
51. Are fuzz seed corpora, shrinking, and deterministic testcase replay in place?
52. When a runner lacks fixtures or times out without evaluation, is it reported as **INCONCLUSIVE**?

### F. Operations and maintenance

53. Do tests use **staging/ephemeral DBs, synthetic secrets, and sandboxed tools**, never production?
54. Does CI record actual Unicode/ICU/DB/driver/parser versions?
55. Is the corpus re-run when Unicode libraries, IDNA, browsers, ORMs, or DB collations upgrade?
56. Do logs and test reports encode/escape bidi/control characters without leaking PII/secrets?
57. Do test outputs/metric labels have bounded cardinality without containing raw user values?
58. Do reports distinguish **input validity, security bypass, availability issues, and test harness failures**?
59. Are Unicode bugs minimized, fixed at the right boundary, and covered by regression tests across **the variant class**?
60. Is there a review policy before changing normalization/identity contracts or auto-blocking scripts?

### A final self-check

```text
[ ] I know exactly where input bytes/strings are decoded.
[ ] I know which fields are identities and which are display text.
[ ] I verified the same canonical value is used for authorization and use.
[ ] I have assertions on query/DOM/CLI/tool grammar, not just response status.
[ ] I tested invalid Unicode bytes and valid Unicode text at their respective layers.
[ ] I have resource/time limits on the fuzzer.
[ ] I have A/B fixtures to catch wrong-object/cross-tenant access.
[ ] I preserve seeds, minimized cases, and versions for reproduction.
[ ] I do not put secrets, raw control payloads, or production data into logs.
[ ] I do not count SKIPPED/INCONCLUSIVE as PASS.
```

## 42. Summary

**Unicode fuzzing** uncovers vulnerabilities arising when identical data traverses multiple **representations, parsers, normalizers, database collations, browsers, and execution engines**. Within the Injection Prevention module, its greatest value lies not in collecting rare characters, but in proving **data is never elevated into syntax/commands or unauthorized identities outside contract**.

Key takeaways:

1. **Count the right units:** bytes, UTF-16 units, code points, and graphemes differ; bound inputs and resources per contract.
2. **Choose normalization per field:** NFC/NFKC/casefold affect equality and authorization; never apply indiscriminately to every string.
3. **Do not equate visuals with identity:** confusables, bidi, and zero-width characters must be evaluated against account/resource IDs and UI/audit policies.
4. **Decode deliberately:** invalid UTF-8, JSON surrogate escapes, URL percent-encoding, and IDNA have distinct parsers/lifetimes; avoid validating one representation and consuming another.
5. **Keep interpreter structures code-owned:** SQL/NoSQL/LDAP/XPath/CLI/HTML/URL and AI tools need dedicated APIs/policies; Unicode filtering does not replace parameter binding, output encoding, or authorization.
6. **Fuzz with strong oracles:** fixed SQL templates, DOM text staying non-markup, authorized tool calls, zero cross-tenant state leaks, and bounded runtimes.
7. **Combine tools and testing layers:** fixed corpora, Hypothesis, fast-check, Go fuzz, differential/metamorphic testing, integration with real DBs/parsers, and browser E2E.
8. **Reproduce and operate safely:** seeds, shrinking, resource budgets, isolated fixtures, redacted logs, and regression tests after every bug.

**Remember:** *A Unicode string can be valid yet mishandled; visually identical strings can be two distinct identities; and a normalization step can alter syntax or the accessed object.* Unicode fuzzing carries true security value only when it verifies **the right data, the right boundary, the right permissions, and the right interpreter** from input all the way to the final side effect.
