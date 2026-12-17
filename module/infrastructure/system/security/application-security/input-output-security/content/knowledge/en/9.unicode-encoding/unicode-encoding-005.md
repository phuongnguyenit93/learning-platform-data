# Never Truncate a String in the Middle of a Code Point

Length limits are part of input controls, yet string truncation can corrupt data if an application misunderstands how Unicode is represented. A character visible to a user may consist of multiple code points; a single code point may occupy multiple code units in UTF-16 or multiple bytes in UTF-8. Truncating by index or byte limit without understanding which unit is being counted can produce strings with invalid surrogates, incomplete UTF-8 bytes, or a visual character split into pieces.

Within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson explains how to enforce limits and truncate strings at valid Unicode boundaries. The goal is to keep data consistent across ingestion, normalization, storage, and output to HTML, APIs, logs, or files—preventing validation bugs, identifier discrepancies, content corruption, and exploits stemming from application and storage layers measuring length differently.

## 1. Four Length Units to Distinguish

When stating how long a string is, specify which unit is being counted:

| Unit | Meaning | Example |
|---|---|---|
| Byte | Unit of storage or transmission in a specific encoding. | An ASCII character takes 1 UTF-8 byte; a non-ASCII character can take multiple bytes. |
| Code unit | Fundamental unit of an internal encoding. JavaScript and Java use UTF-16 code units. | A non-BMP character typically uses a surrogate pair of 2 code units. |
| Unicode code point | A Unicode code value; valid code points for Unicode text exclude the surrogate range. | A non-BMP emoji is 1 code point but 2 UTF-16 code units. |
| Grapheme cluster | A unit close to a character perceived by a user when reading. | A letter with a combining mark or a family emoji can consist of multiple code points. |

These concepts are not interchangeable. Database limits may be counted in bytes or characters depending on the engine and column type; APIs may specify code points; UIs often need grapheme cluster limits to avoid splitting a displayed character in half. If API documentation merely says "maximum 100 characters" without defining what a character is, clients, backends, and databases can apply different counting rules.

### 1.1. Code Points and Unicode Scalar Values

Unicode assigns numbers to code points from U+0000 to U+10FFFF. The range U+D800 to U+DFFF is reserved for UTF-16 surrogates and does not consist of standalone Unicode scalar values. A scalar value is any code point outside the surrogate range.

UTF-16 represents BMP code points using a single code unit, except for the surrogate range which is invalid on its own. Code points outside the BMP are represented using a pair: a high surrogate and a low surrogate. Truncating between the two code units of a pair leaves the resulting string with a lone surrogate, which no longer represents a valid scalar value.

### 1.2. What Is a Grapheme Cluster?

A grapheme cluster can contain one code point or several code points. Examples:

- An accented letter may be represented as a single precomposed code point or as a base letter plus a combining mark.
- An emoji may be combined with a skin-tone modifier.
- A country flag typically consists of two regional indicator code points.
- A family or profession emoji may consist of multiple emoji joined by a zero-width joiner (ZWJ).

Consequently, truncating at a code point boundary can still split a grapheme cluster. For display names, titles, or UI text, truncation usually needs to respect grapheme clusters. For a protocol specifying a count of Unicode scalar values, truncating by code point matches the contract. For transmission or storage limits, bytes in the actual encoding must be counted.

## 2. Why Truncating Mid-Code-Point Causes Bugs

JavaScript and Java use UTF-16 code units for string indexing. In JavaScript, `String.length` returns the number of code units; `slice`, `substring`, and `charAt` likewise operate on code unit indices. A non-BMP emoji typically has a length of 2. Truncating by code unit count can split a surrogate pair:

~~~js
const text = "A🚀B";

console.log(text.length);       // 4 UTF-16 code units
console.log(text.slice(0, 2));  // "A" and the high surrogate of the emoji
~~~

The result of `slice(0, 2)` ends in the middle of the emoji's surrogate pair. Downstream APIs may later replace the lone surrogate with U+FFFD, reject the data, or handle it inconsistently. As data passes through a JSON serializer, database driver, logger, or another system, its representation can change, causing comparisons, digital signatures, or lookups to mismatch.

In other languages, the hazard appears at different units:

- Java: `String.length` and `substring` use UTF-16 code units, so they can split a surrogate pair.
- Go: `string` is a sequence of UTF-8 bytes; slicing by byte index can cut inside a rune's bytes. Use rune iteration for code point boundaries, or a grapheme library for visual boundaries.
- Rust: `str` is valid UTF-8; slicing by byte index is only allowed at UTF-8 character boundaries and otherwise panics. `char` iteration steps by Unicode scalar value, not grapheme cluster.
- Python 3: `str` indexing steps by code point, so it does not normally split a UTF-16 surrogate pair; however, it can still split between a base character and a combining mark or across emoji components of a grapheme cluster. When slicing UTF-8-encoded `bytes`, you can still produce an invalid byte sequence.

## 3. Choosing the Truncation Unit by Purpose

| Purpose | Appropriate unit | Notes |
|---|---|---|
| Limiting Unicode scalar values per API contract | Code point | Does not split surrogate pairs; may split grapheme clusters. |
| Truncating display names or UI content | Grapheme cluster | Preserves user-perceived characters; separate byte limits may still apply. |
| Limiting payload size or byte-bounded storage column | Bytes in the specified encoding | Truncate only at code point boundaries of that encoding, typically UTF-8. |
| Bounding internal UTF-16 memory | Runtime memory code units/bytes | Do not use this unit as a visible "character count". |
| Bounding IDs, tokens, signatures, or passwords | Per exact contract; usually reject rather than truncate | Never truncate silently, as it can cause collisions or alter authentication values. |

Before implementing, determine:

1. Which encoding is the data decoded into at the boundary?
2. Does the system need to enforce limits by byte, code point, or grapheme cluster?
3. Should exceeding the limit cause rejection or truncation?
4. If truncated, could the data be used as an identifier, secret, path, token, or security-relevant value?
5. Do the database, API, and client calculate length in the exact same way?

## 4. Truncating by Code Point in JavaScript

JavaScript's string iterator steps by code point, so spread syntax or `Array.from` can truncate without splitting surrogate pairs:

~~~js
function truncateCodePoints(value, maxCodePoints) {
  if (!Number.isInteger(maxCodePoints) || maxCodePoints < 0) {
    throw new RangeError("maxCodePoints must be a non-negative integer");
  }

  return Array.from(value).slice(0, maxCodePoints).join("");
}

const input = "A🚀B";
console.log(truncateCodePoints(input, 2)); // "A🚀"
~~~

This function bounds by code point, not by grapheme cluster or UTF-8 bytes. `Array.from` allocates an intermediate array proportional to the input string length; for very large inputs, bound byte and string lengths first before materializing an array, or use a bounded loop.

You can avoid allocating the full array by iterating over code points and stopping once the limit is reached:

~~~js
function takeCodePoints(value, maxCodePoints) {
  if (!Number.isInteger(maxCodePoints) || maxCodePoints < 0) {
    throw new RangeError("maxCodePoints must be a non-negative integer");
  }

  let result = "";
  let count = 0;
  for (const codePoint of value) {
    if (count === maxCodePoints) break;
    result += codePoint;
    count += 1;
  }
  return result;
}
~~~

A `for...of` loop iterates by code point. However, a JavaScript string can contain lone surrogates if constructed from non-UTF-8 sources or internal string operations. Code point iteration does not turn a lone surrogate into a valid scalar value. If the contract requires well-formed Unicode, validate or reject strings containing lone surrogates before use.

### 4.1. Checking Well-Formed UTF-16 Strings

In runtimes supporting `String.prototype.isWellFormed`, you can check:

~~~js
function requireWellFormedUnicode(value) {
  if (typeof value !== "string" || !value.isWellFormed()) {
    throw new TypeError("String is not well-formed Unicode");
  }
  return value;
}
~~~

If older runtimes must be supported, use a proven library or surrogate-pair validation function. Do not strip suspicious code units without an explicit policy, since altering data can change identifiers or meaning. For data received as UTF-8, decode in fatal mode to reject invalid byte sequences instead of silently replacing them with replacement characters.

~~~js
const decoder = new TextDecoder("utf-8", { fatal: true });
const decodedText = decoder.decode(requestBytes);
~~~

With `fatal: true`, the decoder throws an error if the byte sequence is not valid UTF-8. The application must catch the error at the boundary and return an appropriate validation response.

## 5. Truncating by Grapheme Cluster for Display Content

When displaying names, labels, or text snippets, truncating by grapheme cluster usually produces better results for users. JavaScript provides `Intl.Segmenter`:

~~~js
function truncateGraphemes(value, maxGraphemes, locale = "und") {
  if (!Number.isInteger(maxGraphemes) || maxGraphemes < 0) {
    throw new RangeError("maxGraphemes must be a non-negative integer");
  }

  const segmenter = new Intl.Segmenter(locale, {
    granularity: "grapheme"
  });

  let result = "";
  let count = 0;
  for (const item of segmenter.segment(value)) {
    if (count === maxGraphemes) break;
    result += item.segment;
    count += 1;
  }
  return result;
}

const label = "👩‍💻abc";
console.log(truncateGraphemes(label, 1)); // Preserves the entire first ZWJ emoji
~~~

`Intl.Segmenter` segments according to the Unicode grapheme rules supported by the runtime. Results can depend on the runtime's Unicode version; if client and server must agree identically, align library/version choices or treat the server as authoritative. A grapheme cluster approximates a displayed character, not a byte count or storage limit.

Do not use code point counts to bound display names and assume the UI will never split a perceived character. For example, a letter plus a combining mark is two code points yet one grapheme; an emoji with ZWJ can span many code points. Truncating by code point can leave behind dangling combining marks or a partial emoji sequence.

## 6. Truncating to a UTF-8 Byte Limit

When a protocol or storage layer enforces a byte limit, measure bytes after encoding into the agreed encoding. Never use `String.length` to estimate UTF-8 byte length. An ASCII character takes one byte, accented Latin characters typically take more, and many non-BMP code points take four bytes.

JavaScript example limiting UTF-8 bytes while adding only whole code points:

~~~js
function truncateUtf8Bytes(value, maxBytes) {
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 0) {
    throw new RangeError("maxBytes must be a non-negative integer");
  }
  if (!value.isWellFormed()) {
    throw new TypeError("String must be well-formed Unicode");
  }

  const encoder = new TextEncoder();
  let result = "";
  let usedBytes = 0;

  for (const codePoint of value) {
    const codePointBytes = encoder.encode(codePoint).length;
    if (usedBytes + codePointBytes > maxBytes) break;
    result += codePoint;
    usedBytes += codePointBytes;
  }

  return result;
}
~~~

This example assumes the runtime supports `isWellFormed` and `TextEncoder`. The function truncates only at code point boundaries, so it never produces a split UTF-8 sequence or UTF-16 surrogate pair. It can still split inside a grapheme cluster. For display content, combine grapheme segmentation with per-cluster byte measurement, appending a cluster only when the entire cluster fits within the byte budget.

If rejection is preferred over truncation, compute the byte length of the full value and return an error when it exceeds the limit. For identifiers, tokens, passwords, signatures, filenames, or lookup data, rejecting is typically safer than truncating because truncation can collapse two distinct inputs into the same value.

### 6.1. Why Not Slice Bytes and Re-Decode?

Suppose a UTF-8 code point occupies three bytes, yet only two bytes remain in the budget. Taking the first two bytes and decoding them may cause a decoder to reject or insert U+FFFD. If another layer uses replacement mode, the stored string will differ from the original input. This creates mismatches between validation, storage, and comparison.

Do not do this:

~~~js
const bytes = new TextEncoder().encode(value);
const shortened = bytes.slice(0, maxBytes);
const result = new TextDecoder().decode(shortened);
~~~

This snippet can slice inside a UTF-8 sequence. Iterate by code point or grapheme cluster, compute the byte size of each unit, and append whole units only when they fit within the limit.

## 7. Unicode Normalization and Length Checks

A string can have multiple visually equivalent Unicode representations. For example, an accented character can be represented as a precomposed code point or as a base letter plus combining marks. If business logic treats them as equivalent, normalize to NFC before comparing and enforcing meaningful limits.

~~~js
const canonicalName = requireWellFormedUnicode(suppliedName).normalize("NFC");
const codePointCount = Array.from(canonicalName).length;

if (codePointCount > MAX_NAME_CODE_POINTS) {
  throw new RangeError("Name exceeds limit");
}
~~~

Rules must remain consistent across layers. If length is checked before normalization while storage happens after normalization, code point counts can change. If a database or another service normalizes under different rules, values can diverge. Define the normalization form per field and check lengths after canonicalization.

Do not normalize every string unconditionally. For passwords, tokens, signatures, checksums, or data where exact bytes are part of the protocol, arbitrary normalization can alter secrets or invalidate signatures. Follow the authentication system and protocol contract; do not introduce normalization unless permitted by specification.

For UTF-8 inputs, decoders must have an explicit policy for invalid byte sequences. At sensitive boundaries, reject malformed UTF-8 rather than replacing invalid bytes with U+FFFD and proceeding to validation. If layers use different decoder modes, the same payload can become different strings.

## 8. Avoid Truncating Identifiers and Security Values

Truncation is a lossy transformation. It is acceptable for certain display content, yet dangerous when applied silently to values used for identification or authorization.

| Data type | Preferred behavior | Reason |
|---|---|---|
| Display names, descriptions, titles | May truncate by grapheme cluster if allowed by product. | Avoids splitting visible characters. |
| Usernames, emails, tenant keys | Usually reject if exceeding published limits. | Truncation can cause collisions or alter identities. |
| Passwords, tokens, API keys, signatures | Never truncate; enforce length contracts and reject oversized inputs. | Truncation alters secrets or makes distinct values match as one. |
| Filenames and paths | Canonicalize, validate, and use server-generated storage names; do not truncate arbitrarily. | Can change extensions, paths, or create collisions. |
| Log contents | Bound deliberately by byte/code point and mark omitted portions. | Prevents log flooding while preserving investigative value. |
| Signed data or checksums | Preserve exact bytes per protocol; reject malformed formats. | Normalization or truncation breaks signature verification. |

When truncating display content, clearly indicate it is a shortened presentation; retain the full value in controlled storage if required by business logic. Never use truncated strings as database keys or authorization inputs.

## 9. Checking Lengths Across System Layers

Applications typically enforce limits in multiple places:

- Gateways limit request bodies in bytes.
- Parsers and validators limit bytes, code points, or field lengths.
- Business layers enforce domain-specific limits.
- Databases enforce column limits, collations, and encodings.
- API serializers convert strings into JSON or other formats.
- UIs truncate content for display.

Layers must agree on what limits mean. For instance, if an API allows up to 100 code points while a database column holds at most 100 UTF-8 bytes, accented names or emoji can fail on insert. If a validator counts UTF-16 code units while the database counts code points, an input can pass validation yet fail or get truncated at the storage layer.

Distinguish input limits from presentation limits. Validators should decide whether data may be stored; the UI may shorten displayed views without silently altering underlying values. Silent automatic database truncation should be disabled or explicitly handled according to engine capabilities; never rely on implicit truncation.

## 10. Testing Unicode Strings at Boundaries

Tests must include ASCII, BMP characters, non-BMP characters, combining marks, composite emoji, and malformed data. For each field, verify the exact length unit specified by the contract.

| Category | Cases to test | Expected result |
|---|---|---|
| ASCII | Strings of ASCII-only characters at max - 1, max, and max + 1. | Exact length and byte counts match. |
| UTF-16 surrogate pair | Non-BMP emoji positioned right at the truncation boundary. | No lone high/low surrogate in the result. |
| Combining marks | Base letter plus combining mark. | Grapheme truncation preserves the full cluster; code point count is tracked separately. |
| ZWJ emoji | Profession or family emoji. | Not split mid-grapheme when used for UI. |
| Regional indicators | Flag emoji formed from a pair of regional indicators. | Grapheme truncation never leaves half a flag. |
| UTF-8 byte limit | 1-, 2-, 3-, and 4-byte characters right at the byte boundary. | No incomplete byte sequences; result stays within byte budget. |
| Malformed UTF-8 / lone surrogates | Invalid byte sequences or lone surrogates. | Rejected or handled per explicit policy; no silent mutation. |
| Unicode normalization | NFC and NFD of the same content. | Consistent comparison and limits per field policy. |
| Identifiers / secrets | Two distinct values sharing a prefix within the limit. | Not truncated into the same identifier or secret. |
| Round trip | Receive, normalize, store, read, and serialize. | No lost code points or uncontracted changes. |

Test against the actual runtime, database, driver, and segmentation library deployed in production. If multiple clients submit data, test round-trips from each client because language length semantics vary.

## 11. Review Checklist

1. Are limits measured in bytes, UTF-16 code units, code points, or grapheme clusters?
2. Does that unit fit the business purpose and API contract?
3. Can any truncation split a surrogate pair or UTF-8 sequence?
4. Should display content be truncated by grapheme cluster rather than code point?
5. Are malformed UTF-8 sequences or lone surrogates checked per policy?
6. Is Unicode normalization defined for the field, and does validation run after canonicalization?
7. Are identifiers, passwords, tokens, filenames, or signed data ever silently truncated?
8. Do gateway, backend, database, serializer, and client agree on the limits?
9. Are byte limits measured after actual encoding and before writing or transmitting?
10. Do tests cover surrogate pairs, combining marks, ZWJ, regional indicators, and length boundary edges?

When truncating well-formed Unicode strings, identify the right unit to bound and cut only at valid boundaries of that unit. Code point boundaries protect Unicode scalar structure; grapheme boundaries preserve user-perceived characters; UTF-8 byte boundaries protect transmission and storage limits. For identity or security-sensitive data, rejecting oversized values is generally safer than silent truncation.
