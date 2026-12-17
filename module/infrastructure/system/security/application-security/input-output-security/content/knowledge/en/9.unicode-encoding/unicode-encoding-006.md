# Byte Length Differs from Character Length

A string may contain only a single visible character to a user yet occupy multiple bytes when transmitted over the network or stored. Conversely, an API may enforce a byte limit while the UI counts characters, causing data valid on the client to be rejected by the server or truncated mid-character. To handle Unicode safely, applications must define explicitly whether they are counting bytes, code units, code points, or grapheme clusters.

In designing controls for untrusted data, length is part of both the input contract and resource limits. Character-oriented limits serve business rules and user experience; byte-oriented limits protect requests, memory, databases, message queues, and protocols with capacity constraints. Both types of limits are related, yet neither can replace the other.

## 1. Four Ways to Understand Length

The word "character" is often used as if there were a single universal unit. In practice, Unicode and runtimes represent text at multiple levels:

| Unit | Meaning | Example with `😀` |
|---|---|---:|
| Byte | Octet in a specific encoding, such as UTF-8 | 4 UTF-8 bytes |
| UTF-16 code unit | 16-bit unit used by JavaScript and Java for strings | 2 code units |
| Unicode code point | A Unicode code value | 1 code point |
| Grapheme cluster | Unit closest to a user-perceived character | 1 grapheme cluster |

These units answer different questions. Bytes indicate storage or wire size in an encoding. Code units reflect how a runtime stores strings. Code points represent Unicode values. A grapheme cluster approximates a displayed character recognized by a user, yet may consist of multiple code points.

Another example is `é`. It can be represented as a single precomposed code point U+00E9 or as `e` U+0065 combined with acute accent U+0301. Both strings can render identically yet differ in code point count and UTF-8 byte length. Under NFC normalization, the combining sequence can be converted to the precomposed form where applicable.

## 2. UTF-8 Uses Variable Byte Counts per Code Point

UTF-8 is a variable-length encoding. A Unicode scalar value (a valid code point outside the surrogate range) is encoded using one to four bytes. Consequently, a string's UTF-8 byte length depends on its valid code points and cannot be derived by counting characters and multiplying by a constant.

| Text | Code points | UTF-8 bytes | Notes |
|---|---:|---:|---|
| `A` | 1 | 1 | ASCII fits in one-byte UTF-8 |
| `é` (U+00E9) | 1 | 2 | One code point, two bytes |
| `ế` (U+1EBF) | 1 | 3 | One code point, three bytes |
| `e` + acute U+0301 | 2 | 3 | Two code points, can display as one grapheme |
| `😀` (U+1F600) | 1 | 4 | One non-BMP code point |

Therefore, a 100-character limit does not equal a 100-byte limit. A name with 100 ASCII letters takes 100 UTF-8 bytes; a string of 100 emoji can take 400 UTF-8 bytes. If a system checks only character count, it may allow data that exceeds the byte limit of a database column, message broker, or header.

Conversely, enforcing only a 100-byte limit means users writing in languages with multi-byte characters can enter fewer than 100 characters. The UI should explain limits in the appropriate unit while the server enforces the required byte limits.

## 3. Code Units, Code Points, and Grapheme Clusters

### UTF-16 Code Units

JavaScript and Java represent strings using UTF-16 code units. Characters in the Basic Multilingual Plane typically use one code unit; code points outside that plane use a surrogate pair of two code units. Thus, JavaScript's `length` property does not count code points, let alone user-perceived characters.

~~~js
const value = '😀';

console.log(value.length);              // 2 UTF-16 code units
console.log(Array.from(value).length);  // 1 Unicode code point
console.log(Buffer.byteLength(value, 'utf8')); // 4 UTF-8 bytes (Node.js)
~~~

Do not use `string.length` in JavaScript as a generic character limit when the API contract specifies code points or grapheme clusters. Nor should you assume `String.length` means the same thing across languages; verify the semantics of each runtime and library.

### Unicode Code Points

A code point is a value in the Unicode codespace. Some languages provide APIs to count code points directly. In JavaScript, `Array.from(text).length` or a `for...of` loop can count code points. In Java, `String.codePointCount` can be used.

Counting code points is useful when business rules are defined in terms of code points. However, a grapheme can span multiple code points—such as a letter plus combining marks, an emoji with a skin-tone modifier, or emoji joined by zero-width joiners. Hence code point count still does not always equal visible character count.

### Grapheme Clusters

A grapheme cluster is a text segmentation unit close to how a user perceives a single character. A grapheme can consist of one or multiple code points. For display names, labels, or text inputs, grapheme limits usually align better when a product specifies "at most 40 characters" in an intuitive sense.

In JavaScript, `Intl.Segmenter` segments by grapheme:

~~~js
const segmenter = new Intl.Segmenter(undefined, {
  granularity: 'grapheme'
});

function graphemeLength(value) {
  return Array.from(segmenter.segment(value)).length;
}
~~~

Grapheme segmentation depends on the Unicode data supported by the runtime. If consistent results are needed across multiple services, align library versions or Unicode standards, and test combining marks, emoji, flags, and zero-width joiner sequences.

## 4. Choosing Limit Units by Purpose

No single length unit fits every field. Document the exact contract for each field:

| Purpose | Unit to consider | Why |
|---|---|---|
| HTTP body size | Bytes | Transport protocols and parser limits measure payloads in bytes |
| File or object size | Bytes | Storage quotas and I/O depend on byte capacity |
| Display name | Grapheme clusters, plus a byte limit | Matches user experience while still bounding storage size |
| ASCII identifier | Character count per allowlist, plus byte limit | Simple character set, easy to normalize and compare |
| Text content | Graphemes or code points per product needs, plus byte limit | Balances business rules and resource bounds |
| Database column or message | Per DBMS semantics and actual byte limits | Prevents write errors, index errors, or transport limit violations |
| HTTP headers | Bytes and parser/server limits | Headers are protocol data requiring explicit size bounds |

A single field may require both constraints simultaneously—for example, a display name of 1 to 40 graphemes and at most 160 UTF-8 bytes. The grapheme rule bounds UX and business length; the byte rule bounds resources and ensures storage compatibility.

Do not pick arbitrary numbers solely because a framework has a default. Base limits on expected valid data, encoding, database constraints, request sizes, processing cost, multilingual needs, and client compatibility.

## 5. Normalizing Unicode Before Counting When Required by Contract

Unicode allows certain visually identical characters to have multiple representations. For example, an accented letter can be a precomposed code point or a base letter plus combining mark. If an application counts, compares, or stores these forms without a policy, identical content can have different byte lengths or produce inconsistent search keys.

Unicode Normalization defines common forms:

- **NFC:** Canonical Composition—decomposes canonically and recomposes into precomposed form where possible.
- **NFD:** Canonical Decomposition—decomposes characters into base components and combining marks.
- **NFKC/NFKD:** In addition to canonical equivalence, applies compatibility mappings, which can erase meaningful distinctions in some contexts.

For display names and ordinary text, NFC is often a practical choice when a product wants uniform storage form. Do not apply NFKC mechanically to all data: compatibility normalization can merge characters that remain distinct in business logic, identifiers, or legal content. For passwords, tokens, signatures, and data where exact bytes are part of the protocol, do not normalize unless required by specification.

The processing order should be explicit: decode bytes using the specified encoding, reject invalid sequences per policy, normalize if required by the domain, then count in the contract's unit and check the byte length of the representation to be stored or transmitted.

## 6. Counting Bytes and Characters in Code

### JavaScript / Node.js

~~~js
function measureText(value) {
  const normalized = value.normalize('NFC');
  const codePoints = Array.from(normalized).length;
  const bytes = Buffer.byteLength(normalized, 'utf8');
  const graphemes = Array.from(
    new Intl.Segmenter(undefined, { granularity: 'grapheme' })
      .segment(normalized)
  ).length;

  return { normalized, codePoints, graphemes, bytes };
}

function validateDisplayName(value) {
  if (typeof value !== 'string') {
    throw new Error('displayName must be a string');
  }

  const measured = measureText(value);
  if (measured.graphemes < 1 || measured.graphemes > 40) {
    throw new Error('displayName must contain 1 to 40 characters');
  }
  if (measured.bytes > 160) {
    throw new Error('displayName exceeds the UTF-8 byte limit');
  }

  return measured.normalized;
}
~~~

This example uses `Buffer.byteLength` in Node.js. In browsers, `new TextEncoder().encode(value).length` measures UTF-8 byte length. For data received directly as bytes, use a strict UTF-8 decoder that throws on error rather than silently replacing invalid byte sequences before validation.

### Java

~~~java
import java.nio.charset.StandardCharsets;

String normalized = java.text.Normalizer.normalize(
    input, java.text.Normalizer.Form.NFC);

int codePoints = normalized.codePointCount(0, normalized.length());
int utf8Bytes = normalized.getBytes(StandardCharsets.UTF_8).length;

if (codePoints < 1 || codePoints > 40 || utf8Bytes > 160) {
    throw new IllegalArgumentException("displayName is outside allowed limits");
}
~~~

`String.length()` in Java returns UTF-16 code units. `codePointCount` counts code points; `getBytes(UTF_8).length` measures UTF-8 encoded bytes. If the contract requires grapheme clusters, use a suitable grapheme segmentation library instead of `codePointCount`.

### Python

~~~python
import unicodedata

normalized = unicodedata.normalize("NFC", value)
code_points = len(normalized)
utf8_bytes = len(normalized.encode("utf-8"))

if not 1 <= code_points <= 40 or utf8_bytes > 160:
    raise ValueError("displayName is outside allowed limits")
~~~

In Python 3, `len(str)` counts code points under Python's string model—not grapheme clusters and not UTF-8 bytes. You must encode to UTF-8 to measure byte size. When using other libraries or runtimes, verify semantics before applying the same limit.

## 7. Byte Limits in Protocols and Storage

### HTTP and Message Bodies

`Content-Length` indicates the byte length of the HTTP message body, not the character count of JSON or form data. With streaming or chunked requests, `Content-Length` is not always present up front. The server must count actual bytes while reading and abort once the limit is exceeded. If content encoding is decompressed, enforce limits on both compressed input and decompressed output.

Do not substitute the character count of a decoded string for a body byte limit. A JSON body with multi-byte characters can occupy more bytes than code points; conversely, JSON escapes like `\\uXXXX` represent a single code point using multiple ASCII bytes on the wire. Length limits must match the exact representation received by that layer.

### Databases and Message Brokers

String type semantics vary across database engines and encoding/collation settings. A `VARCHAR(n)` constraint may be defined in characters in one system while indexes, pages, or wire protocols still impose byte limits. Never assume `n` always means bytes or always means grapheme clusters.

Check database documentation, column encodings, index limits, and driver behavior. If the application must guarantee a field never exceeds 160 UTF-8 bytes, check byte length prior to writing and handle database errors as a last line of defense. Message brokers also enforce byte-based message size limits; serialize first, then measure the actual payload size.

### Headers, Cookies, and Tokens

HTTP headers and cookies have size limits enforced by servers, proxies, and clients. Never measure them in visible characters. Unicode values may be percent-encoded, Base64-encoded, or otherwise transformed, increasing size. Tokens and signatures typically have exact byte specifications; do not normalize or re-encode them unless required by the protocol.

## 8. Avoiding Truncation at Invalid Boundaries

Truncating a string by byte count can produce invalid UTF-8 if it cuts inside the bytes of a single code point. Truncating by UTF-16 code unit can split a surrogate pair. Truncating by code point can still split a grapheme consisting of a base letter and combining mark or a composite emoji sequence.

If display content must be shortened, truncate by grapheme cluster while ensuring the result stays within the byte limit:

~~~js
function truncateByGraphemeAndBytes(value, maxBytes) {
  const normalized = value.normalize('NFC');
  const segmenter = new Intl.Segmenter(undefined, {
    granularity: 'grapheme'
  });
  const encoder = new TextEncoder();

  let result = '';
  let usedBytes = 0;

  for (const { segment } of segmenter.segment(normalized)) {
    const segmentBytes = encoder.encode(segment).length;
    if (usedBytes + segmentBytes > maxBytes) break;
    result += segment;
    usedBytes += segmentBytes;
  }

  return result;
}
~~~

This approach works for display content when the product accepts shortening. For identifiers, tokens, signatures, financial data, or integrity-critical values, reject oversized values rather than truncating them. If truncation is used, verify whether it alters meaning or causes collisions between distinct values.

Never truncate bytes by taking an arbitrary prefix and decoding it in replacement mode. That can yield data differing from the input, breaking signatures, altering lookup keys, or masking encoding errors.

## 9. Security Impact of Confusing Bytes with Characters

Confusing length units creates real-world bugs:

| Mistake | Impact | Mitigation |
|---|---|---|
| Client counts characters, server enforces bytes | Data valid in UI gets rejected unexpectedly | Publish units clearly; align client/server measurement rules where appropriate |
| Server counts only code points, database limits bytes | Write failures, rollbacks, or storage-layer truncation | Check both code points/graphemes and UTF-8 bytes before writing |
| One service normalizes, another does not | Inconsistent keys, comparisons, or length checks | Standardize normalization by data domain and version |
| Truncating mid-code-point or mid-grapheme | Garbled text, replacement characters, or altered content | Reject or truncate at proper Unicode boundaries |
| Limiting characters without limiting bytes | Large payloads inflate RAM, I/O, and storage usage | Enforce byte limits on requests, fields, and storage |
| Measuring bytes in a different encoding than storage | Inaccurate capacity estimates | Measure after encoding with the specified charset |
| Replacing invalid UTF-8 with U+FFFD | Decoded value differs from sent data, affecting comparisons and signatures | Use a strict decoder when the contract requires valid UTF-8 |

A single request may traverse multiple layers with different measurement rules. For example, a gateway counts HTTP bytes, the application counts name graphemes, the database enforces column limits, and a message broker enforces message limits. Place each limit at its proper layer and verify representation consistency end-to-end.

## 10. Design and Testing Checklist

- [ ] For every field, document whether the limit is in bytes, code units, code points, or grapheme clusters.
- [ ] Specify the encoding used on the wire and at rest, typically UTF-8 for modern web content.
- [ ] Measure bytes after encoding into the actual transmission or storage charset.
- [ ] Use units matching user expectations; never treat JavaScript `.length` as visible character count.
- [ ] Apply Unicode normalization only when required by domain rules, consistently across services.
- [ ] Never apply compatibility normalization to passwords, tokens, signatures, or identifiers unless permitted by spec.
- [ ] Reject invalid byte sequences when the contract requires valid data; never silently replace and continue.
- [ ] Set byte limits on HTTP bodies, individual fields, files, headers, databases, and messages.
- [ ] Enforce both grapheme/code point limits and byte limits when a field has both UX and storage requirements.
- [ ] Avoid truncating strings inside UTF-8 sequences, surrogate pairs, or grapheme clusters.
- [ ] Test ASCII, accented Vietnamese, precomposed/decomposed Unicode, emoji, flags, skin tones, and zero-width joiner sequences.
- [ ] Test exact thresholds, one byte over, one grapheme over, empty strings, and very long strings.
- [ ] Align semantics across client, server, database, queue, and downstream services.

When a requirement says "at most 40 characters", clarify whether that means 40 graphemes, 40 code points, or 40 code units. When a requirement says "no more than 160 bytes", measure bytes after encoding with the actual charset. Specify both when a field must satisfy both user experience and resource bounds, helping applications avoid unexpected rejections, storage failures, and mishandled Unicode data.
