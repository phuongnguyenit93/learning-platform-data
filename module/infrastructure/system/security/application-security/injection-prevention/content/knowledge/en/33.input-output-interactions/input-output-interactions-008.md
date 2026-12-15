# Preserve Legitimate Unicode: Preserving Valid Unicode Across Input, Processing, and Output

> **Chapter:** Input and output relationship  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Direct topic:** Preserve legitimate Unicode — accepting and preserving valid Unicode text data as it passes through HTTP, parsers, validation, normalization, storage, queries, and output encoding; while preventing untrusted data from turning into executable syntax. **Do not equate "injection prevention" with "stripping Vietnamese diacritics/emojis/non-ASCII characters."**

## Learning Objectives

After completing this lesson, you can:

1. Distinguish byte, UTF-8, Unicode scalar value/code point, code unit, and grapheme cluster; understand why "string length" differs from the characters a reader visually perceives.
2. Explain Unicode normalization (`NFC`, `NFD`, `NFKC`, `NFKD`) and when to normalize **according to each field's policy** rather than blindly transforming every string.
3. Distinguish **preserving legitimate content**, **domain-based validation**, **canonicalization**, and **contextual output encoding**.
4. Handle invalid UTF-8, lone surrogates, combining marks, emoji/ZWJ, Vietnamese text, special spaces, and control characters without unintended loss of legitimate data.
5. Recognize Unicode confusables, mixed scripts, bidirectional controls, and identifier/log spoofing risks without banning all Unicode indiscriminately.
6. Design a pipeline: bytes → strict decoder → schema/field policy → canonical key if needed → UTF-8 storage → SQL binding → output encoding for HTML/JSON/URL/logs.
7. Illustrate techniques using Python, JavaScript/TypeScript, Java, and suitable database/UI examples.
8. Build a test matrix covering Unicode round-trips, authorization, normalization collisions, queries/search, and injection at downstream sinks.

## 1. What Does Preserve Legitimate Unicode Mean?

**Preserve legitimate Unicode** is the principle of keeping intact or transforming **intentionally, explicitly, and testably** the valid Unicode characters an application needs to support. Dual objective:

- **Correctness:** names like "Nguyễn Thị Ánh", addresses like "Đà Nẵng", labels like "café", Japanese/Arabic text, emojis, and text with combining marks retain their exact content after storage and display.
- **Security:** those characters are never permitted to break syntax boundaries in SQL, HTML, URLs, shells, LDAP, templates, or identity policies.

An incorrect approach:

```js
// DO NOT: corrupt valid names into different data.
function sanitizeName(input) {
  return input.replace(/[^A-Za-z0-9 ]/g, "");
}

sanitizeName("Nguyễn Thị Ánh");
// Nguyn Th nh — diacritics stripped, characters lost.
```

That regex neither prevents SQL injection if output is still concatenated into SQL, nor avoids **data corruption**, linguistic discrimination, and increased name collisions.

### 1.1. The most important principle

> **Do not make data "safe" by stripping valid Unicode characters.** Define **field semantics** first; keep data as data and use **sink-appropriate APIs/encoders** on output.

For instance, a display name containing `'`, `&`, `<`, or accented characters can still be valid. When passing to SQL, use **prepared statements**. When outputting to HTML text, use text-node/HTML escaping. When putting into a URL query, use a URL query serializer. There is no need to destroy the original name to prevent injection.

### 1.2. "Legitimate" depends on the field

There is no single Unicode allowlist for every field.

| Field | Common valid Unicode | Additional policies to consider |
|---|---|---|
| Display name | Vietnamese with diacritics, multilingual text, spaces, punctuation | Length by grapheme/code point, control/Bidi policy, HTML escaping |
| Review/comment | Multilingual, emojis, line breaks | Size quotas, formatting policy, HTML sanitization if HTML allowed |
| Username | May be Unicode or ASCII per product | Normalization, casefold, confusable/mixed-script rules, unique index |
| Email address | IDNA domains; local-part per real mail ecosystem | Contract supporting SMTPUTF8, IDNA, and case policy |
| Password/passphrase | May contain Unicode | **Invariant** exact-match/canonicalization protocol, hashing, never mutate input |
| Slug/resource ID | May intentionally be ASCII-only | Pattern/opaque ID, do not infer "ASCII-only" for all text fields |
| Filename | May contain Unicode | Path separators, reserved names, storage mapping, authorization |
| Log/audit display | Unicode data without forging log structure | Structured logging, control-char escaping/Bidi visualization |
| Search query | Free-form language, combining marks | Search normalization/index policy, query parameterization |

**"Preserve" does not mean letting every code point into every field.** It requires explicit policies per data kind and preserving **whatever the contract declares permitted**.

### 1.3. Injection prevention is not a "foreign characters" problem

An ASCII string like `' OR 1=1 --` can be dangerous if concatenated into SQL. A heavily accented Unicode string does not cause SQL injection merely because it has non-ASCII characters.

The core of injection is: **untrusted data is interpreted as syntax/commands/expressions at a sink**. The primary solution is separating structure from data and applying context-safe encoding, not offloading all responsibility onto character allowlists.

## 2. Byte, Code Point, Code Unit, and Grapheme Cluster

### 2.1. UTF-8 is an encoding, not a character

In Unicode, characters are represented by **code points**. UTF-8 encodes Unicode scalar values into byte sequences, where one code point typically takes **1 to 4 bytes**.

Examples:

| Text | Notes |
|---|---|
| `A` | 1 UTF-8 byte |
| `é` (U+00E9) | 2 UTF-8 bytes |
| `ệ` (U+1EC7) | 3 UTF-8 bytes |
| `😀` (U+1F600) | 4 UTF-8 bytes |

These counts assume the **stated code-point forms**; visually identical text may use multiple code points via combining marks.

### 2.2. A code point is not necessarily "one visible character"

"é" can be represented as:

```text
Precomposed: U+00E9  LATIN SMALL LETTER E WITH ACUTE
Decomposed:  U+0065  LATIN SMALL LETTER E
             U+0301  COMBINING ACUTE ACCENT
```

Two strings can render nearly identically while having **different code point counts, bytes, and binary comparisons**.

Python example:

```python
a = "\u00E9"
b = "e\u0301"

assert a != b
assert len(a) == 1
assert len(b) == 2
```

This is not a "malicious" string; it demonstrates why **comparison, normalization, and storage** must be explicitly defined.

### 2.3. Grapheme clusters are the unit users typically perceive

An **extended grapheme cluster** can comprise multiple code points rendered as one character/symbol, such as:

- `e` + combining acute accent.
- Emoji with skin-tone modifier.
- Emoji sequence joined by **zero-width joiner** (ZWJ).
- Country flags made of regional indicator symbols.

This affects length limits, cursor movement, substring/truncation, UI inputs, and SMS/push notifications. Never slice strings by byte mid-UTF-8-sequence, or by code unit mid-surrogate-pair/emoji-sequence.

### 2.4. JavaScript `length` counts UTF-16 code units

```js
console.log("A".length);       // 1
console.log("😀".length);      // 2
console.log([... "😀"].length); // 1 code point
```

`[...string]` iterates over Unicode code points (not necessarily grapheme clusters). A ZWJ-joined family emoji can still be **multiple code points yet one grapheme**.

### 2.5. Which unit should limits measure?

| Purpose | Suitable unit to consider |
|---|---|
| HTTP payload/memory | Bytes in the proper encoding |
| JSON parser / DB max bytes | Bytes, depth, node count |
| UI "max 40 visible characters" | Grapheme clusters (with defined segmentation) |
| Search token length | Code points/tokens per search engine |
| Fixed protocol identifier | Grammar + code points/bytes per spec |
| Database `VARCHAR` field | Depends on DB engine/collation and specific length unit |
| Security processing quotas | Combination of bytes, code points, graphemes, and runtime cost |

Never assume one runtime's `length` equals **user-perceived characters** or byte counts in the network/database.

## 3. Examples of Vietnamese and Valid Unicode That Must Be Preserved

Common valid strings:

```text
Nguyễn Thị Ánh
Đặng Quốc Bảo
Đà Nẵng
cà phê & trà
Xin chào 👩‍💻
“Dữ liệu” — phiên bản 2
東京
مرحبًا
café
é  (e + combining acute accent)
```

A system that deliberately strips every character outside `[A-Za-z0-9]` will:

1. Corrupt names, lose diacritics, and break many languages.
2. Break text formatting or emojis.
3. Potentially create **collisions** between previously distinct strings.
4. Violate integrity between input and output.
5. **Fail** to replace prepared statements or HTML-safe rendering.

### 3.1. Common lossy transformations

```python
import re
import unicodedata

name = "Nguyễn Thị Ánh"

# Do not treat this as a general security control.
ascii_only = name.encode("ascii", errors="ignore").decode("ascii")

# Do not apply to human names without an explicit policy.
without_marks = "".join(
    c for c in unicodedata.normalize("NFD", name)
    if unicodedata.category(c) != "Mn"
)

# These are one-way/lossy transformations,
# not injection prevention.
```

Some business use cases need an **accent-insensitive search key** or transliteration to generate slugs; store the **original** and build a separate **derived key**, rather than overwriting the display name.

### 3.2. Do not treat every combining mark as suspicious

Combining marks are legitimate components of many scripts. Banning all characters in Unicode general category `Mn` can break decomposed Vietnamese, Arabic, and many other languages.

For an **identifier with security semantics**, you can define strict grammar and normalization. Yet for **free text/display names**, such a policy can break legitimate content.

## 4. Unicode Is Data; Syntax Belongs to the Sink

A system often processes the same string across multiple destinations:

```mermaid
flowchart TD
    A["Original name: Nguyễn Thị Ánh & Co."] --> B["JSON serializer"]
    A --> C["SQL bound parameter"]
    A --> D["HTML text/attribute encoding"]
    A --> E["URL query serializer"]
    A --> F["Structured log field"]
    B --> G["UTF-8 JSON response"]
    C --> H["Database stores exact value"]
    D --> I["UI displays text, spawns no HTML code"]
    E --> J["Query parameter, spawns no new keys"]
    F --> K["Audit with control chars handled"]
```

### 4.1. Do not store a "string escaped for everywhere"

`&lt;`, `%26`, `\u0026`, `&#38;` can appear as different representations of the same `&`/`<` characters across contexts. Yet **no single encoded form fits every sink**.

For instance, storing an HTML-escaped display name as canonical data in the DB leads to double escaping or displaying literal `&amp;`, while inserting raw text directly into HTML source causes XSS.

### 4.2. Valid Unicode can contain syntax characters

A business name may contain `&` or an apostrophe `'`; a comment may contain `<` and `>`. In HTML text, these characters need **HTML escaping or text-node insertion**; in SQL they must use **bound parameters**, never stripping them from the original data.

```ts
// Do not use output transformations to defend SQL.
const unsafe = "SELECT * FROM people WHERE name='" + name + "'";

// Use placeholders appropriate to the database driver.
const rows = await db.query(
  "SELECT * FROM people WHERE name = $1 AND tenant_id = $2",
  [name, identity.tenantId]
);
```

`$1`, `$2` here follow the syntax of a specific SQL driver (e.g., PostgreSQL); use the actual dialect/API. **Prepared statements separate SQL structure from Unicode text**, including quotes, emojis, and combining marks.

### 4.3. Output encoding happens when touching the sink

```js
// DOM-safe text:
nameElement.textContent = userDisplayName;

// Avoid concatenating raw text into HTML source.
nameElement.innerHTML = "<span>" + userDisplayName + "</span>";
```

`textContent` keeps Vietnamese diacritics/emojis as **text**, without compiling content as HTML. If the application intentionally supports rich HTML, use a policy-based sanitizer instead of stripping Unicode.

## 5. Unicode Normalization: NFC, NFD, NFKC, and NFKD

**Unicode normalization** transforms code point sequences to a standard form per Unicode rules. It is useful for comparing equivalent representations, not a "malicious character filter."

### 5.1. Canonical equivalence: NFC and NFD

Two ways to write `é`:

```text
NFC-like input: U+00E9          → é
NFD-like input: U+0065 U+0301  → e + combining acute
```

Under **canonical equivalence**, both strings are equivalent. The forms:

- **NFC:** canonical decomposition, then canonical composition.
- **NFD:** canonical decomposition, without composition.

Python example:

```python
import unicodedata

precomposed = "\u00e9"
decomposed = "e\u0301"

assert precomposed != decomposed
assert unicodedata.normalize("NFC", precomposed) == \
       unicodedata.normalize("NFC", decomposed)
assert unicodedata.normalize("NFD", precomposed) == \
       unicodedata.normalize("NFD", decomposed)
```

**NFC does not always preserve the byte sequence**, even though it preserves canonical equivalence. If byte-for-byte auditing or signatures over raw input are required, state explicitly where normalization is allowed and which representation the signature covers.

### 5.2. Compatibility equivalence: NFKC/NFKD can lose distinctions

**NFKC** and **NFKD** add **compatibility decomposition**. They can collapse characters with presentational/semantic differences into the same string.

Example:

```python
import unicodedata

assert unicodedata.normalize("NFKC", "①") == "1"
assert unicodedata.normalize("NFKC", "ﬁ") == "fi"
```

This is not a bug—it is the semantics of compatibility normalization—yet it can **erase distinctions a product needs to keep**.

For product codes, legal documents, artist names, mathematical symbols, or free-form text, do not automatically pick NFKC without an explicit specification.

### 5.3. Preliminary decision table

| Form | General purpose | Considerations |
|---|---|---|
| `NFC` | Canonical equivalence + composition | Often suited for text processing/search per policy, though **alters bytes** |
| `NFD` | Canonical decomposition | Useful for analysis/transform pipelines, not default storage format |
| `NFKC` | Compatibility folding + composition | Can alter symbols and typography; check for collisions |
| `NFKD` | Compatibility decomposition | Usable for derived search/transliteration keys; do not overwrite original data when preservation is needed |

**There is no rule "every input must be NFKC before storage."** The right rule depends on domain, comparison needs, and product approval.

### 5.4. Normalize once at a defined boundary

A pipeline must establish **from where to where** NFC applies:

```text
User text (Unicode)
  → UTF-8 strict decoding
  → Unicode scalar validation
  → normalize NFC if required by field policy
  → validate field schema/quota
  → storage + comparison per contract
```

If the backend checks a username after NFC while the database unique index uses a different collation or normalization, two strings may fail to match as the same identifier. Conversely, if the backend distinguishes them while the database merges them, users can hit uniqueness errors or select the wrong account.

**Invariant:** checking, storing, looking up, and comparing identities must agree on **the exact same canonical key and policy**.

### 5.5. Normalization does not make input safe for HTML/SQL

A string after `NFC` or `NFKC` can still contain `<`, apostrophes, `&`, or SQL keywords. Normalization does not replace:

- HTML contextual escaping.
- SQL parameterization.
- Shell argv separation.
- URL query/path component encoding.
- Template named variable binding.
- LDAP/XPath safe APIs.
- Authorization and resource limits.

## 6. Preserve the Original and Create Derived Keys When Comparison Is Needed

Many systems have two simultaneous needs:

1. **Display value:** keep the user's spelling, diacritics, emojis, and permitted representational choices.
2. **Comparison/index value:** normalize for searching, deduplication, or matching an identifier by convention.

Instead of forcing both into one column/string, **store separately by purpose**.

### 6.1. Data design example

```text
display_name_original   = "Café & Trà"
display_name_nfc        = NFC(display_name_original)  // if needed
search_key              = domain_search_transform(display_name_original)
account_username_key    = identifier_profile(username) // if product has one
```

You do not necessarily need all four fields; this is an illustrative model. Define clearly which field is the **source of truth** and which are regenerable derived indexes.

### 6.2. Accent-insensitive search differs from original data

A product may let users search `Da Nang` and match `Đà Nẵng`, yet that is a **search feature**. It does not mean the system should change the stored display name `Đà Nẵng` to `Da Nang`.

Search transformations may include:

- Locale-aware NFC/case folding.
- Accent-insensitive indexing/collation.
- Language-specific tokenization.
- Controlled transliteration.
- Synonyms/phonetic matching when needed.

These conversions can lose information or create collisions; never use a search key as an authorization identity unless explicitly designed for it.

### 6.3. Derived keys must be versioned

Unicode tables, normalization/case-folding implementations, and search libraries can evolve across versions. For sensitive **identifier keys/unique indexes**, record the rule and library/runtime version, with a migration plan when algorithms change.

Test that the same username cannot be registered in two equivalent forms resulting in two separate accounts against policy. Also never "merge accounts" solely by normalized key without verifying ownership/authorization.

### 6.4. Two people do not necessarily need canonical uniqueness on names

Two people can easily share the same name or visually similar display names. Do not apply excessive username uniqueness, mixed-script, or anti-confusable rules to display names just to "be safe."

**Protecting identity fields differs from protecting display fields.**

## 7. Case Folding and Case Changes

### 7.1. `lower()` is not complete Unicode casefolding

Many runtimes support case conversion and Unicode case folding. They differ in purpose and can yield different outputs on special characters.

Python:

```python
assert "Straße".lower() == "straße"
assert "Straße".casefold() == "strasse"
```

If username comparison must be case-insensitive, define the **algorithm/protocol**. Do not scatter `lower()` across paths and expect every language to behave like ASCII.

### 7.2. Case conversion is locale-dependent in certain cases

Casing rules in some languages such as Turkish have special behavior around `I` and `i`. JavaScript `toLowerCase()` and `toLocaleLowerCase()` can differ by locale.

Example:

```js
const text = "I";
console.log(text.toLowerCase());          // "i"
console.log(text.toLocaleLowerCase("tr")); // may return "ı"
```

For **display text**, keep the original. For **security identifiers**, use a defined consistent profile rather than depending on a host-dependent default locale.

### 7.3. Do not arbitrarily casefold secrets

For passwords, recovery codes, API keys, or tokens, automatically applying `trim`, `lower`, `casefold`, or NFKC before hashing/verification can collapse distinct secrets into the same credential, breaking logins and correctness.

A password protocol may **explicitly specify** a normalization profile; if designed that way, client and server must agree and migrations must be evaluated. **Never silently introduce new normalization into a live password system**.

### 7.4. Same string, multiple comparison modes

Example:

```text
Display:           preserve valid input
Search match:      locale-aware / accent-insensitive per product
Username key:      documented casefold + normalization profile
Password:          exact canonicalization protocol, if any
Digital signature: canonical bytes per signing spec
```

Do not use one generic `normalizeForSecurity()` everywhere.

## 8. Strict UTF-8 Decoding and Invalid Unicode Data

### 8.1. Network bytes need explicit decoding rules

An HTTP request can carry malformed UTF-8 bytes. If the parser silently substitutes U+FFFD while security checks inspect raw bytes or use another decoder, layers can **see different content**.

A sound policy for JSON/UTF-8 APIs requires:

1. Cap request body bytes before holding all data.
2. Check Content-Type/charset per contract.
3. Decode UTF-8 with explicitly defined behavior on malformed bytes.
4. Parse JSON per standard and validate schema.
5. Never fall back to Latin-1/UTF-16/YAML simply because the UTF-8 parser failed.

### 8.2. Python: `errors="strict"`

```python
def decode_utf8_payload(raw: bytes) -> str:
    if len(raw) > 64 * 1024:
        raise ValueError("Body too large")

    return raw.decode("utf-8", errors="strict")

assert decode_utf8_payload("Đà Nẵng".encode("utf-8")) == "Đà Nẵng"

try:
    decode_utf8_payload(b"\xff")
except UnicodeDecodeError:
    pass  # Map to 400 input error per API contract.
```

`errors="replace"` can be reasonable for **best-effort display of corrupted sources** if crashing must be avoided, yet it **loses information** and is unsuitable for usernames, signatures, object IDs, or exact-match data.

### 8.3. JavaScript: `TextDecoder` with `fatal` mode

```js
const decoder = new TextDecoder("utf-8", { fatal: true });

const raw = new Uint8Array([0xC4, 0x90]); // Đ
console.log(decoder.decode(raw)); // "Đ"

// Malformed UTF-8 -> TypeError with fatal: true.
const bad = new Uint8Array([0xFF]);
try {
  decoder.decode(bad);
} catch (error) {
  // Return safe input error; do not log raw secrets.
}
```

`TextDecoder` defaults to replacement mode; `fatal: true` is appropriate when the contract requires rejecting invalid UTF-8. In Node.js, `Buffer.toString("utf8")` can replace invalid bytes with U+FFFD; do not treat it as a strict decoder when data integrity matters.

### 8.4. JSON escape sequences and lone surrogates

JSON has escapes like `"\\u00E9"` (text showing raw JSON escape), yet some JSON parsers can emit code units or strings containing **unpaired surrogates** when encountering unmatched escapes.

```json
{"name":"\uD800"}
```

JSON parsers can behave differently on this pattern: reject, accept a string containing a lone surrogate, or replace with a replacement character upon re-encoding. Do not assume that because `JSON.parse` succeeded, all Unicode scalar values are valid.

If the API requires **valid Unicode scalar text**, validate strings post-parse per runtime, especially before storage/signatures/serializers and strict UTF-8 systems.

### 8.5. UTF-8 BOM and charset

A JSON generator should not emit a UTF-8 BOM. Some JSON parsers ignore BOMs while others do not. Define and test policy on **the exact library/version**; do not treat BOM as an injection risk by itself.

Do not force valid data to ASCII just to dodge charset bugs. Use UTF-8 end-to-end (or a documented encoding protocol), controlling conversions deliberately.

### 8.6. Noncharacters differ from invalid UTF-8

Unicode assigns special-purpose or reserved code points (such as certain noncharacters). **Do not equate every character disallowed in a field with malformed UTF-8**. A string can be a valid Unicode scalar sequence by encoding yet be rejected by **business schema** because that field has a tight grammar.

Separate errors into:

- **Encoding error:** bytes cannot decode under the declared charset.
- **Syntax error:** malformed JSON/XML/...
- **Unicode/text policy error:** data contains a scalar/code point outside the field's profile.
- **Business validation error:** invalid length, format, ID ownership, permission.

Layering errors avoids decoder fallbacks, avoids mutating bad data into new data, and returns proper error codes.

## 9. Unicode Confusables: Looking Identical Does Not Mean Same Character

**Confusables** are Unicode strings that can look identical in certain fonts/rendering contexts while using different code points. This is particularly relevant for **usernames, domains, package names, repository names, mentions, and trusted identifiers**.

### 9.1. Example of two visually similar letters

```text
Latin a:    a  U+0061
Cyrillic а: а  U+0430
```

These two characters are **not** canonical equivalents. `NFC` or `NFKC` cannot be treated as a general detector for all confusables.

Someone could register a username rendering like a staff member's username in the UI. If the UI displays plain text without trust indicators, users may be misled. Yet for many international users, Cyrillic letters are **legitimate** and cannot be banned wholesale just for resembling Latin letters.

### 9.2. Tiered solutions by field

| Field | Reasonable approach |
|---|---|
| Display name | Allow multilingual text, encode properly in UI, optionally attach explicit verified identity |
| Login username | Identifier profile, normalization/casefold, product-specific script/confusable policy |
| Verified organization name | Verification process, display name paired with dedicated badge/ID |
| Domain/URL | Parse and IDNA/canonical domain policy, hostname allowlist |
| API key/token | Exact bytes/string per protocol, no confusable folding |
| Package/repository name | Ecosystem naming rules and confusable warnings if needed |

Do not rely on `lower()` or `NFKC` as a complete "anti-spoofing algorithm." Standards/frameworks like **Unicode Security Mechanisms (UTS #39)** provide guidance for identifier profiles/confusables; adoption must be evaluated by user population, Unicode version, script policy, and UX.

### 9.3. Identifier collisions: block at creation, do not fix later

If two usernames map to the same canonical key, enforce **uniqueness** transactionally:

```text
input username
  -> apply documented identifier profile
  -> canonical key
  -> atomic unique constraint / reservation
  -> account association
```

Never automatically merge two accounts just because a new normalization version views them as similar. Merging/renaming identities requires migration procedures, ownership verification, and conflict resolution.

### 9.4. Visually confusing does not automatically mean phishing

A message containing multilingual text or fullwidth characters **is not necessarily malicious**. Strict restrictions belong on fields participating in **security-sensitive identity/routing/hosting**. For educational content, comments, or human names, prefer preserving text, rendering clearly, and avoiding false positives.

## 10. Bidirectional Text and Control Characters: Controlled Preservation

Unicode supports **left-to-right (LTR)** and **right-to-left (RTL)** text, along with directional marks/isolates. These are foundational for many languages, not attacks in themselves.

### 10.1. Display and logging risks

A string with **bidirectional control characters** can make visual order differ from code-point order in editors, terminals, audit logs, or code reviews. This can cause:

- Filenames displaying misleading extensions.
- Source code/logs appearing different from reality.
- Links or usernames becoming hard to read accurately.
- Analysts mistaking a data field for part of log structure.

Meanwhile, control characters like newlines/tabs can be valid in **comments** yet inappropriate in **usernames, header values, or single-line audit labels**.

### 10.2. Do not strip all format characters

Unicode `Cf` (*format characters*) includes many characters with linguistic and display roles, such as **ZWJ**, **ZWNJ**, and bidirectional marks/isolates. A regex stripping all `Cf` can:

- Break the emoji sequence `👩‍💻`.
- Alter text rendering in several languages.
- Lose text-direction information.
- Create collisions between previously distinct strings.

Do not treat `\p{Cf}` or every invisible code point as carrying identical risk. Evaluate **field context**, UI, and security use cases.

### 10.3. Stricter policies may be appropriate for sensitive fields

For example, an **opaque account ID** with grammar `[A-Za-z0-9_-]` may intentionally reject all Unicode. That does not contradict Preserve legitimate Unicode: **an ID token is not free text**.

A Unicode username can use a **well-defined identifier profile**, restricting certain controls, bidi behavior, and confusables; document the policy, test it, and do not copy it onto display names.

### 10.4. Safe RTL display in HTML

In an HTML page mixing LTR and RTL content, use direction-aware elements/properties where appropriate to reduce **visual ordering confusion**:

```html
<p>Sender: <bdi dir="auto">اسم المستخدم</bdi></p>
```

`bdi` and `dir="auto"` help isolate display direction in many scenarios; they **are not an HTML sanitizer**. When inserting user input into a text node, still use DOM/text-node/HTML escaping; for `href`, still check scheme/URL.

### 10.5. Logs should separate data from structure

```python
import json

event = {
    "event": "profile_updated",
    "displayName": "محمد",
    "requestId": "req-demo-001",
}
print(json.dumps(event, ensure_ascii=False))
```

Structured JSON avoids concatenating input into free-form delimited log lines. However, when rendering logs in terminals/UIs, consider whether control chars/Bidi indicators should be **escaped/rendered visibly** so analysts read accurately. There is no need to alter the original in the database; apply a **log-display policy**.

### 10.6. Control characters and protocol headers

For HTTP headers, CSV, filenames, CLI arguments, or single-line fields, CR/LF/NUL can cause structural or interoperability issues. Define **field-specific validation** clearly and use APIs that keep raw bytes from becoming syntax.

Blocking CR/LF in an **HTTP header value** is reasonable; blocking all newlines in a **multi-line text comment** is unreasonable if the feature needs line breaks.

## 11. Emojis, ZWJ, Variation Selectors, and Text Segmentation

An emoji perceived by humans as one symbol may comprise:

- Base emoji code point.
- Skin-tone modifier.
- Variation selector `U+FE0F`.
- Zero-width joiner `U+200D` joining multiple emojis.
- Regional indicator sequence for flags.

Consequently:

```js
const singleEmoji = "😀";
const joinedEmoji = "👩‍💻";

console.log(singleEmoji.length); // 2 UTF-16 code units
console.log([...joinedEmoji].length); // Multiple code points
```

If code uses `slice(0, N)` on a UTF-16 string, it can split inside a surrogate pair or emoji sequence. If code uses `Array.from` by code points, it fails to keep a complete grapheme cluster together.

### 11.1. JavaScript `Intl.Segmenter`

```js
function countGraphemes(value) {
  const segmenter = new Intl.Segmenter("vi", {
    granularity: "grapheme",
  });
  return [...segmenter.segment(value)].length;
}

const text = "Xin chào 👩‍💻";
console.log(countGraphemes(text));
```

`Intl.Segmenter` segments graphemes per the runtime's algorithm/Unicode data and locale; it is an appropriate tool for some UI length limits. **Do not assume grapheme count equals bytes, display width, SMS billing character count, or rendering complexity**.

### 11.2. Define a transparent length policy

Illustrative display-name input field policy:

```text
Minimum: 1 grapheme cluster
Maximum: 60 grapheme clusters
Maximum UTF-8 bytes: 512
Allow: multilingual text, intentional punctuation, emojis if product supports
Reject: NUL and controls inappropriate for the field
```

This is an **illustrative policy**, not a mandatory standard. Depending on the product, human names might disallow emojis or use a different max length. Do not check only `value.length <= 60` in JS and call it 60 user-visible characters.

### 11.3. Never slice mid-UTF-8-sequence

If storing text as UTF-8 bytes, never slice at an arbitrary byte index and re-decode with replacement chars. When truncating for UI, use **grapheme-aware segmentation** alongside separate resource limits.

In databases, field sizes may be bounded by bytes or characters depending on the engine; test multi-byte UTF-8 data to avoid insert errors or silent truncation.

### 11.4. When must variation selectors be preserved?

A character with or without a variation selector can render in text-style vs. emoji-style differently. Stripping format code points to "sanitize" can lose display intent. If a product disallows emojis in an **identifier**, define the grammar explicitly rather than silently turning display text into an "invisibles-stripped" string.

## 12. Input Validation Should Work With Legitimate Unicode, Not Against It

### 12.1. Per-field validators, not "system-wide allowed Unicode"

A validator for **display name** might:

1. Confirm input is a string.
2. Check the interface's UTF-8/Unicode scalar policy.
3. Apply NFC if the product specifies canonical display storage.
4. Bound bytes and grapheme clusters.
5. Reject inappropriate controls such as NUL or line breaks if single-line.
6. Avoid arbitrarily banning Vietnamese, punctuation, or valid emojis/marks.
7. Store the original or normalized value **per contract**; do not silently trim/transliterate unexpectedly.

### 12.2. "Suspicious" strings must be interpreted by sink

Examples:

```text
Alice & Bob
"Nguyễn"
<script>alert(1)</script>
; rm -rf /
' OR '1'='1
```

In a **plain-text comment** or search field, users may write these strings to **discuss code/security**. The right protection is never interpreting them as HTML source, shell commands, or SQL structure. There is no need to strip strings simply because they resemble syntax in another language.

### 12.3. When is a character allowlist appropriate?

Some fields **inherently have tight grammars**:

- UUID/resource ID.
- ISO country code.
- Enum/action name.
- DNS hostname or package identifier per spec.
- Payment/reference token.
- File extension allowlist or route slug per product contract.

For such fields, rejecting out-of-grammar characters is **business-justified validation**; it is not a blanket policy to impose on human names, product descriptions, or comments.

### 12.4. When is normalization needed before validation?

If an **identifier** is defined in normalized form, produce the canonical representation and check grammar on **the value actually used**. For instance, NFKC can turn fullwidth characters into ASCII syntax:

```python
import unicodedata

assert unicodedata.normalize("NFKC", "＜") == "<"
```

If a security filter checks `<` **before** NFKC while a downstream template engine receives text **after** NFKC, a validation/interpretation mismatch can happen. The right solution is:

- Avoid using input as template source.
- Fix transformation ordering.
- Validate semantic grammar on the final representation.
- Apply sink-appropriate output encoding.
- Never rely on a `<` blacklist to stop XSS.

**Normalization order matters, yet normalization alone does not stop injection.**

### 12.5. Raw text storage and rich text storage

If the product permits only plain-text comments, store the string and render via a text-safe API. If permitting **HTML/Markdown rich text**, use a parser/sanitizer with tags/attributes/URLs allowlists, restrict resource loading, and encode output properly; permitting Unicode does not mean permitting raw HTML/scripts.

## 13. Python: Validate Unicode Without Stripping Diacritics

A profile API may allow multilingual display names, Vietnamese, and emojis, while rejecting control characters because names must fit on one line. Suppose **the field contract specifies storing NFC**:

```python
import unicodedata

MAX_NAME_BYTES = 256

def validate_display_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Name must be a string")

    normalized = unicodedata.normalize("NFC", value)

    try:
        payload = normalized.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        raise ValueError("Invalid Unicode scalar text") from exc

    if not normalized or len(payload) > MAX_NAME_BYTES:
        raise ValueError("Invalid name length")

    for char in normalized:
        if unicodedata.category(char) == "Cc":
            # Valid only because display name is single-line.
            raise ValueError("Controls are not allowed")

    return normalized

assert validate_display_name("Nguyễn Thị Ánh") == "Nguyễn Thị Ánh"
assert validate_display_name("👩‍💻") == "👩‍💻"
assert validate_display_name("e\u0301") == "\u00E9"
```

This is **not** a universal validator for every field:

- Blocking Unicode category `Cc` makes sense for single-line names, whereas multiline comments may need newlines/tabs.
- Does not strip combining marks, ZWJ, and emojis.
- Limits byte count, not automatically grapheme count; if UX specifies 60 graphemes, separate segmentation is needed.
- NFC may alter byte representations while keeping canonical equivalence. Fields requiring exact raw source bytes need a different contract.
- Passwords, tokens, and usernames have independent policies.

### 13.1. JSON escapes and lone surrogates

```python
import json

body = b'{"name":"Nguy\\u1ec5n Th\\u1ecb \\u00c1nh"}'
data = json.loads(body.decode("utf-8", errors="strict"))

assert validate_display_name(data["name"]) == "Nguyễn Thị Ánh"
```

A JSON body may contain **ASCII bytes** yet the parsed string has Unicode code points from `\u` escapes. Thus a strict UTF-8 body decoder alone does not guarantee every decoded string is valid Unicode scalar text; validators must catch lone surrogates if the parser can retain them.

### 13.2. Avoid silent data corruption

```python
raw = b"Na\xffme"

# Do not use for credentials/identifiers needing integrity.
ignored = raw.decode("utf-8", errors="ignore")
replaced = raw.decode("utf-8", errors="replace")
```

`ignore` drops characters; `replace` inserts U+FFFD. These approaches may fit **best-effort display of corrupted data**, but are unsuitable for authentication, signed data, or identity equality. For JSON APIs requiring valid UTF-8, return an input error instead of silently repairing bytes.

## 14. JavaScript/TypeScript: Code Points, Graphemes, and Scalar Validity

### 14.1. Checking surrogate pairs before UTF-8 encoding

```ts
function isWellFormedUtf16(input: string): boolean {
  for (let i = 0; i < input.length; i++) {
    const unit = input.charCodeAt(i);

    if (unit >= 0xD800 && unit <= 0xDBFF) {
      if (i + 1 >= input.length) return false;
      const next = input.charCodeAt(i + 1);
      if (next < 0xDC00 || next > 0xDFFF) return false;
      i++;
    } else if (unit >= 0xDC00 && unit <= 0xDFFF) {
      return false;
    }
  }
  return true;
}

function normalizeName(input: unknown): string {
  if (typeof input !== "string" ||
      !isWellFormedUtf16(input)) {
    throw new Error("INVALID_UNICODE");
  }

  const normalized = input.normalize("NFC");
  const bytes = new TextEncoder().encode(normalized).length;
  if (bytes === 0 || bytes > 256) {
    throw new Error("INVALID_NAME_BYTES");
  }

  const segmenter = new Intl.Segmenter("vi", {
    granularity: "grapheme",
  });
  const graphemes = [...segmenter.segment(normalized)].length;
  if (graphemes < 1 || graphemes > 60) {
    throw new Error("INVALID_NAME_GRAPHEMES");
  }

  if (/[\u0000-\u001F\u007F-\u009F]/u.test(normalized)) {
    throw new Error("INVALID_NAME_CONTROL");
  }

  return normalized;
}
```

This example assumes runtime support for `Intl.Segmenter` and appropriate Unicode data. `TextEncoder` can replace lone surrogates with replacement characters, so checking well-formed UTF-16 comes **first**. Newer JS runtimes may offer `String.prototype.isWellFormed()`; use it only when verified on the target version.

### 14.2. `JSON.parse` succeeding does not guarantee valid scalar strings

```js
const value = JSON.parse('{"name":"\\ud800"}').name;

if (!isWellFormedUtf16(value)) {
  throw new Error("INVALID_UNICODE");
}
```

JSON parsers can accept `\uD800` and return a JS string with a lone surrogate. For fields requiring Unicode scalar text, add post-parse verification. For raw binary or protocol-specific escape fields, policies differ.

### 14.3. Outputting to HTML and URLs without stripping Unicode

```js
const name = normalizeName(requestName);

const label = document.createElement("span");
label.textContent = name;

const link = document.createElement("a");
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", name);

link.href = url.toString();
link.textContent = "Search";

container.append(label, link);
```

`textContent` keeps the name as HTML text; `URLSearchParams` keeps it as a query value. It is not that "`normalizeName` makes input safe in every sink": two **context-appropriate output APIs** handle the syntax boundaries.

## 15. Java: Strict UTF-8 Decoder, Normalizer, and JDBC Binding

### 15.1. Decode malformed input with errors, do not silently replace bytes

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;

final class TextInput {

    static String utf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    static String nfc(String text) {
        return Normalizer.normalize(text, Normalizer.Form.NFC);
    }
}
```

Depending on the API, `new String(bytes, StandardCharsets.UTF_8)` can replace malformed sequences with U+FFFD rather than throwing. For exact-identity fields, select strict decoding and define error handling.

### 15.2. Java `String.length` differs from code point count

```java
String emoji = "😀";
int units = emoji.length();                 // 2 UTF-16 units
int points = emoji.codePointCount(
    0, emoji.length()
);                                           // 1 code point
```

Code point count is still not extended grapheme count. If the UI caps "user-visible characters," use appropriate Unicode grapheme segmentation instead of `String.length()`.

### 15.3. Do not concatenate Unicode names into SQL strings

```java
import java.sql.Connection;
import java.sql.PreparedStatement;

void updateDisplayName(
    Connection db, String profileId, String tenantId,
    String displayName
) throws Exception {
    String sql = """
        UPDATE profile
        SET display_name = ?
        WHERE profile_id = ? AND tenant_id = ?
        """;

    try (PreparedStatement ps = db.prepareStatement(sql)) {
        ps.setString(1, displayName);
        ps.setString(2, profileId);
        ps.setString(3, tenantId);
        ps.executeUpdate();
    }
}
```

Using bound parameters keeps Unicode text as SQL data; the example includes profile ID and tenant constraints, yet production still needs **authentication, authorization, transactions, and affected-row checks**. `Normalizer` does not replace SQL binding.

## 16. Database: Store Unicode and Use Collations Appropriately

### 16.1. End-to-end charset

Verify UTF-8 across HTTP, JSON parser, application strings, drivers, database, export/import, and responses. In PostgreSQL, verify database/client encoding and appropriate collation. In MySQL/MariaDB, `utf8mb4` supports full 4-byte UTF-8 such as many emojis; never assume legacy charsets named `utf8` have the same capability.

### 16.2. Collation can alter equality

A database collation can be case-insensitive, accent-insensitive, or locale-sensitive. Therefore:

- `"cafe"` and `"café"` can compare equal in **some** collations/indexes while differing in binary comparison.
- An app normalizing usernames to NFC while a unique index uses a different collation can face collision/mismatch bugs.
- Search features may want accent-insensitivity; **authorization** must use stable opaque IDs and tenant scopes, never using display names or search matches as proof of access.
- Collation/Unicode version migrations can change which values count as duplicates; test before upgrading.

### 16.3. JSON does not need to strip Unicode to be "ASCII-safe"

```python
import json

value = {
    "name": "Nguyễn Thị Ánh",
    "greeting": "Xin chào 👩‍💻",
}

wire = json.dumps(value, ensure_ascii=False).encode("utf-8")
assert json.loads(wire.decode("utf-8")) == value
```

`ensure_ascii=True` also preserves semantic values via JSON `\u` escapes, though bytes differ. **Measure round-trip data fidelity** rather than checking only whether output contains literal Unicode.

### 16.4. Mojibake is a charset mismatch bug

Data rendering as `Nguyá»…n` indicates UTF-8 may have been decoded under another charset. The fix is aligning encoding/decoding, not stripping diacritics to "avoid errors." For JSON web APIs, use UTF-8 and a contract-compliant serializer.

## 17. Contextual Output Encoding: Preserve Unicode, Block Injection

### 17.1. HTML text and attributes

```python
from html import escape

text = "O'Connor & Nguyễn"
html_value = escape(text, quote=True)
# O&#x27;Connor &amp; Nguyễn
```

`html.escape` suits corresponding HTML text/attribute scenarios, yet **does not** replace JavaScript/CSS escaping or URL destination validation. In the browser DOM, `textContent` is the natural choice for plain text.

### 17.2. URL query values

```python
from urllib.parse import urlencode

query = urlencode({"q": "cà phê & trà"})
# q=c%C3%A0+ph%C3%AA+%26+tr%C3%A0
```

Unicode text is preserved under UTF-8 URL encoding; `&` does not become a query delimiter. URL encoders do not prevent SSRF/open redirects if input is a user-chosen **full destination URL**.

### 17.3. JSON, logs, and CSV

- **JSON:** use serializers; avoid building JSON strings via concatenation, and never drop Unicode code points to avoid escaping.
- **Structured logs:** write explicit fields; consider visibly escaping/rendering control/Bidi characters in log UIs per policy alongside PII/secret redaction.
- **CSV/spreadsheets:** use CSV quoting/UTF-8 encoding and formula-injection policies; do not treat Unicode normalization as preventing spreadsheet formula execution.
- **Markdown/rich HTML:** compile/parse strictly per product policy; if permitting HTML, sanitize tags/attributes/URLs contextually.
- **SQL/LDAP/XPath/OS command:** sink-appropriate binding/executable argv; never use ASCII filtering as a substitute.

### 17.4. One data value can pass through multiple sinks

```mermaid
flowchart TD
    A["Unicode name"] --> B["NFC per field policy"]
    B --> C["DB bound parameter"]
    B --> D["JSON serializer"]
    B --> E["URLSearchParams"]
    B --> F["DOM textContent"]
    C --> G["Storage + exact/authz lookup"]
    D --> H["HTTP UTF-8"]
    E --> I["Query value"]
    F --> J["HTML text"]
```

**Never use a URL-encoded string as HTML escaping**, and never use an HTML-escaped string as a SQL value transformation. Both correctness and security depend on knowing **the language/syntax at the sink**.

## 18. Pipeline Input → Processing → Output: Points That Can Lose Unicode

An API can accept valid data at the frontend yet corrupt it at another layer: reverse proxies, body decoders, schema coercion, ORMs, database collations, event queues, CSV exports, logging, or frontend renderers.

### 18.1. A data-safe and security-safe flow

```mermaid
flowchart TD
    A["HTTP bytes"] --> B["Body-byte limit + Content-Type"]
    B --> C["Strict UTF-8 decoding"]
    C --> D["JSON parser / typed DTO"]
    D --> E["Field policy + scalar validity"]
    E --> F["NFC if required by contract"]
    F --> G["Separate canonical key if needed"]
    F --> H["Bound DB write + authorization"]
    G --> I["Unique/index check per collation"]
    H --> J["Read Unicode data"]
    J --> K["JSON / DOM / URL output encoding"]
    K --> L["UI or client API"]
```

At every step, answer:

1. Is data currently held as **bytes**, Unicode text, a canonicalized key, or encoded output?
2. Is representation changed in a **lossy** way?
3. Do parsing, validation, authorization, and execution use **the exact defined value**?
4. When data enters another language, is it kept separate from **executable syntax**?
5. On error, does the system **reject** or silently mutate text into something else?

### 18.2. Do not normalize raw JSON before parsing without a protocol reason

```text
JSON bytes
  -> decode UTF-8
  -> JSON parse
  -> validate field values
  -> optional field-specific Unicode normalization
```

This is an auditable order. Never blindly run NFKC over the entire HTTP body before parsing; it can alter **JSON syntax characters, quoted literals, or raw-body signatures**. Each field needs its own policy; a binary/string signature must never be rewritten alongside a person's name.

### 18.3. HMAC signatures and byte preservation

A webhook may be signed over **raw request bytes**. Any normalization, decoding/re-encoding, or JSON re-serialization **before verification** can alter the signed bytes.

The flow must match the **provider signing contract**:

```text
bounded raw request bytes
  → verify signature on protocol-defined bytes
  → parse body
  → validate Unicode/text fields
  → schema + authz + idempotency
  → side effect
```

If the provider signs canonical JSON instead of raw bytes, follow the exact canonicalization algorithm. **Never arbitrarily apply NFC/NFKC to signed data** and expect the signature to stay valid.

### 18.4. Event queues and "second-order" data corruption

An API may store Unicode comments accurately while an email worker converts to ASCII using `errors="ignore"`; or a queue consumer deserializes with a different charset, distorting data.

Check:

- Producer and consumer agree on schema/encoding.
- Data passing through queues/caches is never automatically trusted.
- Originals/canonical keys are distinguished per contract.
- Workers enforce resource limits, retries/dead-letter handling.
- Never overwrite original data just because one downstream system lacks emoji support.
- Services share an identity canonicalization policy when permissions and uniqueness depend on it.

### 18.5. Generating representations for legacy systems

If a legacy system accepts only ASCII or a restricted charset, consider:

- **Preserving the original Unicode** in the source system.
- Building a separate **derived export representation**, with warnings/tracking for potential data loss.
- Using transliteration suited to the need, never calling it security sanitization.
- If data loss is unacceptable, **reject the export explicitly** rather than silently dropping characters.
- Never treat the derived ASCII value as a canonical identity.

## 19. Common Anti-Patterns and Fixes

### 19.1. ASCII allowlist to "prevent SQL injection"

```js
// DO NOT:
const safe = userName.replace(/[^A-Za-z0-9 ]/g, "");
const sql = "SELECT * FROM users WHERE name = '" + safe + "'";
```

Both strips diacritics from names and fails to replace prepared statements. **Fix:** use field-specific validation and bound SQL parameters, preserving valid names.

### 19.2. Stripping combining marks to prevent XSS

```python
# DO NOT use as a general XSS defense.
value = unicodedata.normalize("NFD", value)
value = "".join(
    c for c in value
    if unicodedata.category(c) != "Mn"
)
```

This is lossy accent stripping/transformation, not HTML escaping. **Fix:** keep permitted text; when rendering HTML, use HTML text/attribute encoding or DOM text APIs.

### 19.3. Applying NFKC to all inputs before validation

Compatibility normalization can turn certain Unicode characters into ASCII syntax characters, e.g., fullwidth `＜` into `<`. A blacklist check running **before** the transformation can become invalid.

**Fix:** never rely on character blacklists to protect interpreters. If an identifier profile picks NFKC, normalize per contract and validate the resulting representation; every sink still uses parameterization/encoding.

### 19.4. Applying `trim()` to every field

`trim` can be a reasonable business choice for some form fields, yet is not default Unicode preservation. It can alter valid leading/trailing data, affecting secrets, signatures, and exact-match IDs.

**Fix:** declare explicitly which fields are trimmed; search queries may strip outer whitespace, while passwords/codes/tokens typically require exact protocol semantics.

### 19.5. Using `String.length` to limit emojis

JavaScript UTF-16 length, code point count, and grapheme cluster count differ. A UI policy of "max 20 characters" can unfairly reject emojis/combining marks if measuring code units.

**Fix:** define length units, use grapheme segmentation for UIs when needed, and enforce byte and resource quotas separately.

### 19.6. Normalizing after checking username uniqueness

```text
check duplicate on raw username
  -> normalize/casefold later
  -> store canonical key
```

If two strings map to the same canonical key, this order can cause collisions. **Fix:** canonicalize per profile **before checking uniqueness**, enforce atomic DB unique constraints, and authorize using stable account IDs.

### 19.7. Validating normalized value while executing raw value

```text
security validator: NFC/NFKC(value)
downstream sink:   original raw value interpreted again
```

Two layers process different representations. **Fix:** once a canonical contract is chosen, pass that exact validated object/field to consumers or re-verify at the sink, never inadvertently reverting to raw bytes.

### 19.8. Stripping all zero-width characters

Deleting all `\p{Cf}` can break ZWJ emojis, certain scripts, and text correctness. **Fix:** if restricting Bidi controls to stop filename/identifier spoofing, use a per-field profile and clear rendering in audits/editors; do not turn it into a "global Unicode filter."

### 19.9. Storing output-encoded text as original data

```text
Input text:  Nguyễn & Co.
Stored:      Nguyá»…n &amp; Co.
```

The string suffered both a charset mismatch and HTML entity encoding at storage. **Fix:** store Unicode text or a defined canonical value, applying output encoding **at the sink**.

### 19.10. Using accent-insensitive matching as proof of permission

A search match linking `cafe`/`café` does not prove it is the same person or account. **Fix:** sensitive operations use stable resource/account IDs and object/tenant authorization.

## 20. Case Study: Customer Profile with Vietnamese and Emojis

An application lets customers enter:

```text
Display name:  Nguyễn Thị Ánh 👩‍💻
Organization:  Cà phê & Trà
Comment:       Tôi đang học <script> trong khóa bảo mật.
```

The comment contains `<script>` written as **educational text**, with no intention to execute HTML. The app must preserve Vietnamese diacritics, emojis, and the comment content, without letting the string become HTML source.

### 20.1. Flawed design

```js
// DO NOT:
const name = req.body.name.replace(/[^\x20-\x7E]/g, "");
db.query("INSERT INTO profile(name) VALUES ('" + name + "')");
profileElement.innerHTML = req.body.comment;
```

Three independent flaws:

1. The ASCII regex strips Vietnamese diacritics and emojis.
2. SQL concatenation opens SQL injection despite the input-mangling regex.
3. `innerHTML` causes the comment to be interpreted as HTML source, creating XSS risk.

### 20.2. Recommended design

```mermaid
flowchart TD
    A["JSON UTF-8 request"] --> B["Strict decode/parse"]
    B --> C["Display-name policy + NFC"]
    B --> D["Plaintext comment policy"]
    C --> E["Authorize profile ID"]
    D --> E
    E --> F["Prepared SQL statement"]
    F --> G["Store Unicode text"]
    G --> H["JSON serializer"]
    H --> I["DOM textContent"]
```

**Browser example:**

```js
const profile = await fetch("/api/profile/me")
  .then((res) => {
    if (!res.ok) throw new Error("PROFILE_FETCH_FAILED");
    return res.json();
  });

nameNode.textContent = profile.displayName;
organizationNode.textContent = profile.organization;
commentNode.textContent = profile.comment;
```

**Database example:** the backend uses prepared statements with `displayName`, `organization`, and `comment` as bound parameters, never turning text into SQL source.

### 20.3. Search must not overwrite the original name

Suppose a user searches `Nguyen Thi Anh` and expects to find `Nguyễn Thị Ánh`. The system can maintain an accent-insensitive **search key** alongside the display name (if required by the product). However:

- Never overwrite the display name to strip diacritics.
- Never use the search key as a login ID or permission.
- Never change the canonicalization policy on runtime upgrades without testing collisions.
- Never use raw search strings to build dynamic SQL fragments.

### 20.4. Signatures and normalization

If the app receives customer details via an HMAC-signed webhook, verify the signature on bytes per protocol **before** normalizing fields. If the app issues a signed profile export, signatures must be computed/verified on the defined representation.

### 20.5. How to verify correctness

Inspect before/after across stages:

| Measurement point | What must be preserved |
|---|---|
| API body decode | Valid UTF-8, no replacement/truncation |
| Display-name normalization | Canonical-equivalent text per NFC policy |
| Database storage | Diacritics, emojis, combining marks kept per contract |
| Search index | Accurate derived key; original unaltered |
| HTTP JSON response | Round-trip identical semantic text |
| Browser display | Text renders, HTML code never executes |
| Logs/audit | No PII leaks, not forged by control chars |
| Authorization | Stable account/resource IDs, not name-search based |

**Case study conclusion:** Proper Unicode preservation and injection prevention work **together**. You do not choose between preserving customer names and protecting SQL/HTML — use the right APIs at each boundary.

## 21. Preserve Legitimate Unicode Test Matrix

A good test checks more than "server returned 200." Inspect **decoded content, canonicalization policy, database values, JSON responses, and UI output**. For rejected requests, verify **zero side effects**.

| Category | Input | Expected outcome |
|---|---|---|
| Precomposed Vietnamese | `Nguyễn Thị Ánh` | Diacritics preserved, round-trips through DB/API |
| Decomposed Vietnamese | `e + U+0301` or Vietnamese with combining marks | Per field NFC policy; identical canonical content |
| Name with apostrophe | `O'Connor` | Apostrophe intact; prepared SQL |
| Name with ampersand | `Cà phê & Trà` | No unintended query param/HTML entity |
| Comment with HTML syntax | `<script>alert(1)</script>` | Displayed as text, never executed |
| Single emoji | `😀` | Stored as 4-byte UTF-8, no `?`/U+FFFD replacement |
| ZWJ-joined emoji | `👩‍💻` | Sequence preserved, format chars not stripped |
| Skin-tone emoji | Emoji + modifier | Modifier not split/lost |
| Country flag | Regional indicator sequence | Accurate UI segmentation |
| RTL text | `مرحبًا` | Round-trips and renders with proper direction |
| CJK text | `東京` | Round-trips, no ASCII transliteration |
| Precomposed/decomposed | `é` vs. `e\u0301` | NFC equality if field contract selects NFC |
| NFKC compatibility | `①` vs. `1` | Display data not silently merged; derived keys per policy |
| Fullwidth syntax | `＜` | If NFKC used, validate **after** transform and encode per sink |
| Casefold | `Straße` | Derived key matches profile, display unchanged |
| Locale-specific casing | `I` in Turkish locale | Case policy independent of host locale |
| Confusable username | Latin `a` vs. Cyrillic `а` | Clear identifier policy/UX; do not assume NFC solves |
| Same display name | Two users sharing a name | Accounts not merged; permissions via stable ID |
| Invalid UTF-8 bytes | Standalone `0xFF` | Strict decoder rejects, no ignore/replace |
| Truncated UTF-8 | Byte sequence missing continuation | Rejected, no encoding guessing |
| Overlong UTF-8 encoding | Invalid representation | Strict UTF-8 decoder rejects |
| JSON-escaped surrogate | Unpaired `\uD800` | Rejected if field requires Unicode scalar text |
| Valid surrogate pair | Escaped emoji pair | Valid scalar text post-parse and round-trips |
| ASCII JSON escapes | `\\u1ec5` source | Decodes to exact code point |
| NUL in display name | `U+0000` | Rejected under single-line field policy |
| Tab/newline in comment | `\n`/`\t` | Preserved if comment schema permits; rendered safely |
| Bidi controls | Text with directional controls | Per field policy; log UI renders unambiguously |
| ZWJ in display | Emoji/Indic sequence | `Cf` not indiscriminately stripped |
| Grapheme max | 60/61 graphemes | Accepted/rejected at exact UI threshold |
| UTF-8 byte max | At/over 256 bytes | Checks bytes, not only code point count |
| Very long combining sequence | Many combining marks | Parser/render resource limits, no DoS |
| Extremely long input | Text exceeding body/field quota | Rejected early without unbounded allocation |
| SQL-injection-like text | `' OR '1'='1` | Stays data, bound SQL, query structure unchanged |
| URL delimiters | `?`, `&`, `=`, `#` in name | Query serializer keeps them inside value |
| HTML attribute | Name containing quotes/markup | HTML attribute encoding or DOM property |
| JSON API | UTF-8 literals and `\u` escapes | Round-trips identical semantic values |
| DB collation | Accent/case variants | Clear uniqueness/search policy; not implicit authz |
| Webhook HMAC | Unicode JSON with differing escapes/whitespace | Signature matches protocol byte contract |
| CSV export | Unicode name + formula-like prefix | Dedicated encoding/CSV formula policy |
| Log controls | Newline/Bidi text | Structured logs, does not forge events/fields |
| Queue worker | Name sent via event | Producer/consumer agree on encoding |
| Frontend render | Unicode text from API | `textContent`/autoescape, no `innerHTML` |
| Browser typing | Vietnamese IME composition | Normalization/truncation does not break mid-composition |
| Client/server library upgrade | Unicode tables change | Regression tests, migration/version policy |
| Cross-tenant ID | Valid name, unauthorized record | Object authorization denies |
| Invalid input rejection | Invalid bytes/schema | No DB/queue writes, no notifications sent |

### 21.1. Golden test vectors

Prepare a suite of test vectors including:

```json
[
  {"id":"vi-precomposed","value":"Nguyễn Thị Ánh"},
  {"id":"latin-combining","value":"e\u0301"},
  {"id":"emoji","value":"👩‍💻"},
  {"id":"rtl","value":"مرحبًا"},
  {"id":"cjk","value":"東京"},
  {"id":"punctuation","value":"O'Connor & Co."},
  {"id":"html-like-text","value":"<script>alert(1)</script>"}
]
```

These values are **illustrative**. In a real suite:

- Define expected **bytes** or **NFC-equivalent outputs** per field.
- Test the same fixtures across API→database→worker→JSON→frontend if applicable.
- Do not convert text to HTML in snapshot tests.
- Keep separate fixtures for malformed UTF-8 bytes/JSON-escaped lone surrogates since they should not reside as valid Unicode literals in the same JSON golden-vectors file.
- For usernames, add dedicated profile/collision/uniqueness tests.

## 22. Automated Testing Examples in Python and JavaScript

### 22.1. Python: canonical equivalence and display-name preservation

These functions assume `validate_display_name` defined in Section 13.

```python
import unicodedata
import pytest

def test_vi_and_emoji_preserved():
    assert validate_display_name("Nguyễn Thị Ánh") == "Nguyễn Thị Ánh"
    assert validate_display_name("Xin chào 👩‍💻") == "Xin chào 👩‍💻"

def test_nfc_contract():
    source = "e\u0301"
    result = validate_display_name(source)
    assert result == "\u00E9"
    assert unicodedata.is_normalized("NFC", result)

def test_invalid_single_line_control():
    with pytest.raises(ValueError):
        validate_display_name("Alice\nAdmin")

def test_lone_surrogate_rejected():
    with pytest.raises(ValueError):
        validate_display_name("\ud800")

def test_distinct_display_names_are_not_merged():
    assert validate_display_name("①") != validate_display_name("1")
```

The final test confirms **NFC does not merge compatibility characters**. If the product specifies NFKC for **usernames**, test that profile separately; never take display-name behavior as a username specification.

### 22.2. Python: strict decoder and JSON round-trip

```python
import json
import pytest

def test_invalid_utf8_rejected():
    with pytest.raises(UnicodeDecodeError):
        b"\xff".decode("utf-8", errors="strict")

def test_json_unicode_round_trip():
    data = {
        "name": "Nguyễn Thị Ánh",
        "comment": "Xin chào 👩‍💻",
    }

    wire = json.dumps(data, ensure_ascii=False).encode("utf-8")
    parsed = json.loads(wire.decode("utf-8", errors="strict"))
    assert parsed == data

def test_json_escape_surrogate_not_accepted_as_name():
    text = json.loads('{"name":"\\ud800"}')["name"]
    with pytest.raises(ValueError):
        validate_display_name(text)
```

**Note:** `pytest` is a test runner that must be installed in the environment; this is illustrative code for adding to a test suite later, **not tests executed while authoring this document**.

### 22.3. JavaScript: code points, graphemes, valid scalar text

```js
import assert from "node:assert/strict";

assert.equal("😀".length, 2);
assert.equal([..."😀"].length, 1);

const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme",
});
assert.equal([...segmenter.segment("👩‍💻")].length, 1);

assert.equal(isWellFormedUtf16("Nguyễn"), true);
assert.equal(isWellFormedUtf16("\uD800"), false);
assert.equal(isWellFormedUtf16("😀"), true);

assert.equal(
  normalizeName("e\u0301"),
  "\u00E9"
);
assert.equal(
  normalizeName("Nguyễn Thị Ánh 👩‍💻"),
  "Nguyễn Thị Ánh 👩‍💻"
);
```

`isWellFormedUtf16` and `normalizeName` are the illustrative functions from Section 14. Run tests on the real Node/browser version to verify Unicode data and `Intl.Segmenter`.

### 22.4. JavaScript: Unicode query value does not create new URL structure

```js
import assert from "node:assert/strict";

const input = "cà phê & trà? #1";
const url = new URL("https://shop.example/search");

url.searchParams.set("q", input);

assert.equal(url.searchParams.get("q"), input);
assert.equal(url.searchParams.has("trà? #1"), false);
assert.equal(url.searchParams.size, 1);
```

This is a **URL query serialization test**, not an XSS/SSRF/SQL test. A backend must still parse/validate the query, use parameterized database access, and enforce permissions.

### 22.5. Integration test verifying zero data loss

Testing the real backend:

```text
POST /profile
  name = "Nguyễn Thị Ánh 👩‍💻"

GET /profile
  expected = "Nguyễn Thị Ánh 👩‍💻"

Database row
  expected = same value or documented NFC canonical equivalent

Frontend text rendering
  expected = human-visible name with no HTML execution
```

For a comment containing `<script>` in a security course, tests must confirm it is **displayed as text**, neither stripped nor executed. For a rich-HTML-comment feature, the sanitizer contract differs: test the canonical rendered/sanitized representation per requirements.

### 22.6. Testing Unicode identity collisions

If usernames use a canonical key:

```text
Create username A
  -> compute canonical key K
Create username B whose key is also K
  -> atomic uniqueness check must reject duplicate
```

Test **concurrency** (two simultaneous requests) to eliminate TOCTOU races between "check username available" and "insert account." Audits/migrations must not silently merge accounts when Unicode library versions change.

### 22.7. Testing invalid Unicode and side effects

When receiving malformed bytes or fields containing out-of-contract lone surrogates, tests must verify **zero DB writes, queue publishes, or notifications**. Returning 400/422 is necessary yet insufficient if the controller performed side effects prior to validation.

### 22.8. Browser IME and normalization timing

Vietnamese users often type using Input Method Editors/composition events. If the frontend normalizes/truncates on every keystroke, the application can break composition or jump the cursor.

Practices:

- Respect the composition lifecycle.
- Validate/truncate at appropriate times (post-composition or on submit per UX).
- Backend always enforces schema/byte limits independently of the frontend.
- Never treat client-side validation as a trusted security boundary.

## 23. Self-Assessment Exercises with Answers

### Exercise A — Strip diacritics to prevent SQL injection?

A developer wants to apply regex `[^A-Za-z0-9 ]` to "sanitize" the name `Nguyễn Thị Ánh`.

**Answer:** No. This corrupts names and does not replace SQL prepared statements. Use field-specific validation, UTF-8 handling, query parameterization, and authorization.

### Exercise B — NFC and raw bytes

`"é"` (U+00E9) and `"e\u0301"` look alike yet are not byte-identical.

**Answer:** They are canonical-equivalent; NFC aligns them to the same text representation. However, an HMAC/raw signature or exact-byte legal document may require preserving exact raw bytes. Choose a dedicated contract.

### Exercise C — Why does NFKC need caution?

```python
import unicodedata
assert unicodedata.normalize("NFKC", "①") == "1"
```

**Answer:** Compatibility normalization can erase distinctions the original content needed to keep and cause collisions. Do not apply NFKC to all display text/secrets. If an identifier profile chooses NFKC, document normalization, validate afterward, and test uniqueness.

### Exercise D — Unicode graphemes are not UTF-16 length

```js
"😀".length // 2
```

**Answer:** `length` counts UTF-16 code units, not graphemes. Use Unicode grapheme segmentation for UI policies and bound UTF-8 bytes independently.

### Exercise E — Stripping all invisible/format characters

**Answer:** Stripping all `Cf` can break ZWJ emojis and certain scripts. Apply targeted policies to usernames/path IDs or UI/log Bidi controls rather than blanket filters on free text.

### Exercise F — JSON decoding into a lone surrogate

A parser accepts escaped `\uD800`.

**Answer:** If the field requires Unicode scalar text, validate the string after parsing. `TextEncoder`/UTF-8 serializers may substitute or reject lone surrogates depending on runtime; never silently alter an identifier/secret.

### Exercise G — Invalid UTF-8 replaced by U+FFFD

**Answer:** For exact-match/signature fields, replacing bytes with U+FFFD alters identity. Use a strict decoder and return an input error; best-effort display of corrupted documents requires a separate workflow.

### Exercise H — Confusable usernames

Two usernames contain Latin `a` and Cyrillic `а`, looking nearly identical.

**Answer:** NFC does not automatically stop spoofing. Identifier profiles/UTS #39-inspired policies and verification UX may be required; do not ban all Cyrillic in display names.

### Exercise I — Comment containing HTML source

A student writes `<script>alert(1)</script>` in a plaintext comment.

**Answer:** Store as data with SQL binding and render via `textContent`/HTML escaping. No need to strip content to prevent XSS, nor pass it into unsanitized `innerHTML`.

### Exercise J — Ampersand in a company name

`Cà phê & Trà` is used as a search query.

**Answer:** Use `URLSearchParams.set("q", text)`/`urlencode`; never concatenate raw values to spawn new parameters. The backend must still validate, parameterize, and enforce permissions.

### Exercise K — Accent-insensitive search

Searching `Nguyen` returns several people named `Nguyễn`.

**Answer:** That is search matching, not identity verification. Sensitive operations rely on stable resource/account IDs and tenant/role permissions.

### Exercise L — Webhook HMAC and Unicode normalization

A provider signs raw JSON, then the server runs NFC/NFKC on the whole body before verifying.

**Answer:** Signed bytes may have changed. Verify the exact provider byte/canonical contract first, then parse/validate text fields.

### Exercise M — Password `trim()`

A team wants to run `password.trim().normalize("NFKC")` before hashing.

**Answer:** Never apply automatically if the active password protocol does not specify it. It can alter credentials, create collisions, and break existing logins. Design/migrate credentials under dedicated security rules.

### Exercise N — Collation version upgrade

A username unique index previously distinguished two keys, yet the new collation equates them.

**Answer:** Test collisions before deployment, plan migrations and ownership reviews; never automatically merge two accounts simply because search/collation changed.

### Exercise O — Very long combining marks

A comment containing hundreds of thousands of combining marks consists entirely of valid Unicode code points.

**Answer:** Encoding validity does not mean resource safety. Enforce appropriate byte/field/grapheme/node/render limits without banning all combining marks to stop DoS.

## 24. Code Review Checklist: Preserve Legitimate Unicode

### Contracts and data

- [ ] Distinguish free text, display names, usernames, tokens, passwords, path IDs, search keys, and signed payloads.
- [ ] Do not apply an "ASCII sanitizer" to every field containing names, Vietnamese, comments, or international text.
- [ ] Define length units: bytes, code points, UTF-16 units, or grapheme clusters.
- [ ] UTF-8 decoders/parsers have explicit policies for malformed bytes, never silently `ignore`/`replace` on identity fields.
- [ ] JSON escapes and lone surrogates are checked when Unicode scalar text is required.
- [ ] NFC/NFD/NFKC/NFKD and casefolding are applied **per field**, not as a global security filter.
- [ ] If storing NFC, the contract allows canonical-equivalent byte transformation and tests round-trips.
- [ ] Derived search keys never overwrite original display text against the contract.
- [ ] Control/Bidi/zero-width policies distinguish display data from sensitive identifiers.
- [ ] Emoji/ZWJ, combining marks, RTL, CJK, and Vietnamese are supported in required fields.
- [ ] Byte-size/field/resource quotas cover long Unicode text or unusual combining sequences.

### Canonicalization, storage, and identity

- [ ] Validation operates on **the representation actually used**, avoiding checking before a transform and executing another form.
- [ ] Create/compare/lookup/uniqueness checks use the exact same identifier canonicalization profile.
- [ ] Database collation/charset/ORM and API encoding support full Unicode; 4-byte emoji round-trips work.
- [ ] Username uniqueness is enforced atomically in the DB, not via racy check-then-insert.
- [ ] Stable account/resource IDs and object-level authorization never rely on display names/search matches.
- [ ] Confusables/mixed scripts/IDNA are evaluated when fields involve security identities.
- [ ] Passwords/tokens/signed bytes are not arbitrarily trimmed/casefolded/NFKC-normalized.
- [ ] Upgrading Unicode tables, collations, or libraries has regression/migration plans.
- [ ] Webhook/signature verification uses the exact raw/canonical representation before field-specific normalization.

### Output encoding and injection prevention

- [ ] SQL/NoSQL use parameter binding and allowlisted query structures, never concatenating Unicode data into source.
- [ ] HTML text uses DOM `textContent` or autoescaping; attributes/URLs/JS/CSS have context-appropriate encoding.
- [ ] `URLSearchParams`/`urlencode` used for query values; full URLs have destination/SSRF policies.
- [ ] Template sources are application-controlled; Unicode values are bound as data.
- [ ] OS commands use fixed executables/separated argv, never using Unicode filtering instead of shell safety.
- [ ] JSON output uses serializers without dropping code points to force ASCII.
- [ ] CSV exports use Unicode encoding/CSV quoting and formula-injection policies.
- [ ] Structured logs escape/visualize controls/Bidi and redact PII/secrets.
- [ ] Rich text has its own sanitizer/format policy; Unicode-preserving does not mean allowing arbitrary HTML.
- [ ] Do not store HTML-escaped/URL-encoded strings as original text when data must display accurately.

### Testing and operations

- [ ] Unit tests include precomposed and decomposed Vietnamese names, emoji/ZWJ, RTL, CJK, and punctuation.
- [ ] Tests cover NFC equivalence, NFKC compatibility collisions, and casefold/locale-specific behaviors.
- [ ] Tests cover malformed UTF-8, lone surrogates, control chars, and byte/grapheme limits.
- [ ] Tests cover round-trips HTTP → parser → database → queue → JSON → UI.
- [ ] Tests cover signed payloads, URL encoding, HTML escaping, and SQL binding with Unicode.
- [ ] Tests cover confusable identities/IDNA and Bidi rendering where relevant to the product.
- [ ] Tests cover browser IME composition, cursor/truncation, and UTF-8 byte limits.
- [ ] When input is rejected, verify zero DB/queue/network side effects.
- [ ] Runtime/Unicode data/collation upgrades rerun data fidelity and security regression tests.
- [ ] Do not claim "normalized/stripped diacritics = injection prevented" in documentation or code reviews.

## Takeaways

**Preserve legitimate Unicode means preserving data meaning and form according to each field's contract, end-to-end across input → processing → storage → output.** Vietnamese diacritics, non-Latin scripts, combining marks, emoji/ZWJ, and RTL text are not bad data simply because they fall outside ASCII. Banning or stripping them globally corrupts data without fixing the root cause of injection.

Use UTF-8 consistently, strict decoding where integrity matters, and **NFC/NFKC/casefolding only per defined policy**. Display text, derived search keys, username identifiers, passwords, and signed payloads serve distinct purposes. When comparing identities, align canonicalization, collation, unique constraints, and stable account IDs.

**Keep data as data:** use SQL bound parameters, DOM text/HTML contextual escaping, URL component serializers, JSON serialization, and structured logs. Normalization brings consistency per policy, yet **never replaces authorization or output encoding**.

**Final invariant:** Valid Unicode must be preserved per contract; simultaneously, untrusted data **must never become executable syntax, unauthorized resources, or another identity** due to inconsistent handling across decoders, normalizers, parsers, databases, or renderers.
