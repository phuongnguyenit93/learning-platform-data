# Characters and Text: ASCII, Unicode, Code Points, UTF-8, and UTF-16

## 1. Why Do Computers Need Text Representation Conventions?

CPUs and memory operate on bits and bytes. Meanwhile, humans read letters, digits, punctuation, mathematical symbols, scripts of many languages, and emoji. To store or transmit text, a system needs a convention mapping characters to bit sequences.

That convention has two distinct layers:

- **Character repertoire:** defines the characters or character values a system can represent.
- **Character encoding:** specifies how those values are represented as bytes for storage or network transmission.

ASCII is a simple character set and encoding for basic English. Unicode expands the scope to represent text from many writing systems. UTF-8 and UTF-16 are encodings that map Unicode values into sequences of code units and bytes.

This topic belongs to the Data Representation chapter of Computer Science System Foundations. It connects binary representation, memory, files, network protocols, compilers, and runtimes to explain why the same text can have different byte forms, why string length does not equal the number of user-perceived characters, and how to avoid bugs during data conversion.

## 2. Characters, Glyphs, and Bytes Are Not the Same Concept

In everyday speech, we often call every visible textual symbol a "character". In data processing, we must distinguish:

- **Byte:** an 8-bit unit of data in common systems, used to store or transmit data.
- **Code unit:** the fixed-width unit of an encoding. UTF-8 uses 8-bit code units; UTF-16 uses 16-bit code units.
- **Code point:** a numeric value identifying a position in the Unicode codespace, written like `U+0041`.
- **Grapheme cluster:** one or more code points combined into a unit that users typically perceive as a single character.
- **Glyph:** the graphical shape that a font and text-rendering engine display on screen or in print.

For example, the letter `é` can be represented by a single code point U+00E9 or by two code points U+0065 and U+0301 (the letter `e` plus a combining acute accent). Both may render identically, yet their code point and byte counts differ.

A family emoji can consist of multiple code points joined by zero-width joiner (ZWJ) control characters, while users see a single icon. Therefore, neither byte count nor code point count can be used as the visible character count in all cases.

### 2.1. Encoding Is Not a Font

Encoding determines the byte sequence corresponding to text. Fonts and shaping engines determine how characters, combining marks, ligatures, and contextual letterforms are drawn.

A valid UTF-8 file can still display boxes if the machine lacks a font supporting the corresponding glyphs. Conversely, installing fonts cannot fix a file decoded with the wrong encoding.

## 3. ASCII

**ASCII (American Standard Code for Information Interchange)** is a 7-bit character set containing 128 values from 0 to 127.

- `0x00` to `0x1F`: control characters such as NUL, TAB, LF, CR.
- `0x20` to `0x7E`: printable characters, including English letters, digits, punctuation, and space.
- `0x7F`: DEL.

Examples:

| Character | Decimal value | Hex code | Common 8-bit binary storage |
|---|---:|---:|---|
| `A` | 65 | `0x41` | `01000001` |
| `a` | 97 | `0x61` | `01100001` |
| `0` | 48 | `0x30` | `00110000` |
| space | 32 | `0x20` | `00100000` |
| LF | 10 | `0x0A` | `00001010` |
| CR | 13 | `0x0D` | `00001101` |

ASCII uses 7 bits but is typically stored in an 8-bit byte with the highest bit set to 0. This makes ASCII directly compatible with the single-byte range of UTF-8.

### 3.1. What Scope Does ASCII Fit?

ASCII suffices for basic English text, some legacy protocols, control commands, and simple data formats. It lacks accented Vietnamese letters, most non-basic-Latin scripts, many mathematical symbols, and emoji.

For example, `A` is in ASCII, whereas `ă`, `ế`, `đ`, and `😀` are not in ASCII.

### 3.2. "Extended ASCII" Is Not a Single Character Map

Older systems used bytes with the high bit set to 1 to extend ASCII. Many different code pages existed, such as Windows-1252, ISO-8859-1, and language-specific tables.

A byte like `0xE9` can represent `é` in some code pages, yet have a completely different meaning in another code page. Thus, saying "extended ASCII" without naming a specific table is ambiguous.

## 4. Code Pages and Mismatch Errors

Before Unicode gained widespread adoption, systems typically selected a code page by language or platform. The exact same byte sequence could be decoded into different characters if the wrong code page was used.

For instance, a byte outside the ASCII range might be interpreted as an accented letter in Windows-1252, yet carry a different meaning in ISO-8859-1 or another encoding table.

When one application writes data using encoding A and another reads it using encoding B, the result can be:

- Garbled characters (mojibake).
- Characters replaced by `` (replacement character).
- Decoding failure.
- Data loss when converting to a code page unable to represent the original character.

For example, the UTF-8 bytes `C3 A9` represent `é`. If those two bytes are decoded as Windows-1252, the result typically turns into `Ã©`. The original bytes remain intact, yet the reader sees corrupted text because the two sides used different encodings.

The solution is to explicitly declare encoding at file, network, database, and API boundaries rather than guessing from content.

## 5. What Is Unicode?

**Unicode** is a standard assigning codes to characters across many writing systems, symbols, combining marks, control characters, and more. Unicode defines code points and related rules; UTF-8 and UTF-16 are encodings used to represent those code points.

Do not equate Unicode with UTF-8:

- Unicode defines the codespace and the meaning of code points.
- UTF-8 encodes code points as variable-length byte sequences.
- UTF-16 encodes code points as one or two 16-bit code units.
- UTF-32 uses one 32-bit code unit per Unicode scalar value.

Unicode is divided into planes. The Basic Multilingual Plane (BMP) spans code points from U+0000 to U+FFFF. Supplementary planes hold higher code points, including many historical scripts and emoji.

## 6. Code Points and Unicode Scalar Values

A **code point** is a value in the range U+0000 to U+10FFFF. However, not every value in that range is a Unicode scalar value.

The range U+D800 to U+DFFF is reserved for UTF-16 surrogate code points. These values do not represent standalone Unicode characters and must not be directly encoded into valid UTF-8.

A **Unicode scalar value** is any code point outside the surrogate range. UTF-8 and UTF-16 encode scalar values according to each encoding's rules.

Examples:

| Symbol | Code point | Note |
|---|---|---|
| `A` | U+0041 | Latin letter A |
| `é` | U+00E9 | Precomposed letter e with acute accent |
| `ă` | U+0103 | Letter a with breve |
| `đ` | U+0111 | Letter d with stroke |
| combining acute | U+0301 | Combining acute accent |
| `€` | U+20AC | Euro sign |
| `😀` | U+1F600 | Grinning face |

A code point is not synonymous with a glyph or a user-perceived character. A code point may have no standalone glyph, may be a combining mark, or may participate in a grapheme cluster with other code points.

## 7. Grapheme Clusters and User-Perceived Characters

Unicode text segmentation defines how to divide text into grapheme cluster, word, and sentence boundaries. A grapheme cluster corresponds closely to a "user-perceived character," though final rendering still depends on fonts, shaping, and applications.

Examples:

- `e` + U+0301 has two code points, yet typically displays as one grapheme `é`.
- An emoji can be followed by a skin-tone modifier.
- A national flag can be represented by two regional indicator code points.
- A family emoji can combine multiple emoji using ZWJ.

~~~text
"A"                  -> 1 code point, 1 grapheme
"é" (U+00E9)         -> 1 code point, 1 grapheme
"e" + U+0301         -> 2 code points, usually 1 grapheme
"😀"                 -> 1 code point, 1 grapheme
"👨‍👩‍👧‍👦"            -> multiple code points, usually 1 grapheme
~~~

If a UI limits users to at most 20 characters, counting bytes or code points may be inappropriate. Specify whether the limit applies to storage bytes, code points, grapheme clusters, or a domain unit.

## 8. UTF-8

**UTF-8** is a variable-length encoding using 1 to 4 bytes per Unicode scalar value.

UTF-8 is designed to:

- Be ASCII-compatible: code points U+0000 to U+007F have the exact same bytes as ASCII.
- Be independent of CPU byte order.
- Never use a continuation byte as the leading byte of a character.
- Encode Unicode scalar values into byte sequences whose validity can be checked.
- Save bytes for predominantly ASCII text.

### 8.1. UTF-8 Byte Structure

General bit patterns:

| Byte count | Bit pattern |
|---:|---|
| 1 | `0xxxxxxx` |
| 2 | `110xxxxx 10xxxxxx` |
| 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| 4 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

The leading byte indicates the byte length of the encoded sequence. Subsequent bytes in a multi-byte sequence have the form `10xxxxxx`, called continuation bytes.

### 8.2. UTF-8 Examples

| Character | Code point | UTF-8 bytes | Byte count |
|---|---|---|---:|
| `A` | U+0041 | `41` | 1 |
| `é` | U+00E9 | `C3 A9` | 2 |
| `€` | U+20AC | `E2 82 AC` | 3 |
| `😀` | U+1F600 | `F0 9F 98 80` | 4 |

For example, `A` has code point U+0041, or hex `0x41`. Because it falls within ASCII, UTF-8 represents it as the single byte `0x41`.

For U+1F600, UTF-8 requires four bytes `F0 9F 98 80`. A single byte cannot hold the full value of this code point.

### 8.3. UTF-8 Is Endian-Independent

UTF-8 is a sequence of bytes ordered by the encoding definition. There is no such thing as UTF-8 little-endian or big-endian. Endianness only arises when multi-byte code units are stored as bytes in memory or files, as in UTF-16 and UTF-32.

## 9. Validating UTF-8 Sequences

Not every arbitrary byte sequence is valid UTF-8. A decoder must check:

- The leading byte matches a valid pattern.
- The number of continuation bytes matches the sequence length.
- Continuation bytes match `10xxxxxx`.
- The encoded value is not an overlong form.
- The code point does not fall in the surrogate range U+D800–U+DFFF.
- The code point does not exceed U+10FFFF.

Some leading-byte constraints:

| Leading byte | Constrained second byte | Purpose |
|---|---|---|
| `C2`–`DF` | `80`–`BF` | Prevent overlong ASCII encodings |
| `E0` | `A0`–`BF` | Prevent 3-byte overlong forms |
| `ED` | `80`–`9F` | Exclude surrogate range |
| `F0` | `90`–`BF` | Prevent 4-byte overlong forms |
| `F4` | `80`–`8F` | Do not exceed U+10FFFF |

Leading bytes `C0`, `C1`, and `F5`–`FF` are invalid in modern UTF-8.

### 9.1. Overlong Encoding

A code point must have the shortest valid UTF-8 representation by rule. For instance, the ASCII character `/` may only be encoded as byte `2F`; a multi-byte sequence attempting to encode the same value is overlong and invalid.

Modern decoders must reject overlong forms. If a proxy, application, and filesystem handle invalid byte sequences differently, an attacker may exploit the discrepancy to bypass path filters or security checks.

### 9.2. Policy Upon Encountering Invalid Bytes

A library can:

- Report an error and stop decoding.
- Replace invalid byte sequences with U+FFFD (replacement character).
- Apply a custom recovery policy.

For protocol data, identifiers, or security-sensitive inputs, strict mode rejecting invalid input is generally preferred. Silent replacement can cause two components to interpret the same input differently.

## 10. UTF-16

**UTF-16** uses 16-bit code units. A Unicode scalar value is represented:

- By a single code unit if it lies in the BMP and outside the surrogate range.
- By a surrogate pair if it lies outside the BMP.

Thus, UTF-16 is not a fixed-width encoding of one code unit per character.

### 10.1. BMP and Supplementary Planes

Examples:

| Character | Code point | UTF-16 code units |
|---|---|---|
| `A` | U+0041 | `0041` |
| `é` | U+00E9 | `00E9` |
| `€` | U+20AC | `20AC` |
| `😀` | U+1F600 | `D83D DE00` |

`😀` has code point U+1F600 outside the BMP, so it requires two code units: high surrogate `D83D` and low surrogate `DE00`.

When stored as bytes, these two code units take different byte orders depending on the encoding variant:

| Encoding | Bytes for U+1F600 |
|---|---|
| UTF-16BE | `D8 3D DE 00` |
| UTF-16LE | `3D D8 00 DE` |

### 10.2. Computing a Surrogate Pair

For a code point \(U\) in the range U+10000 to U+10FFFF:

1. Compute \(U' = U - 0x10000\).
2. High surrogate:

\[
H = 0xD800 + (U' \gg 10)
\]

3. Low surrogate:

\[
L = 0xDC00 + (U' \mathbin{\&} 0x3FF)
\]

For U+1F600:

- \(U' = 0xF600\).
- \(H = 0xD83D\).
- \(L = 0xDE00\).

During decoding, a high surrogate must be paired with a valid low surrogate. An unpaired surrogate does not form a valid UTF-16 sequence.

### 10.3. UTF-16 Code Units Are Not Code Points

A UTF-16 string containing a non-BMP emoji has two code units yet only one code point. If a program iterates over code units as though each element were a complete character, it can split a surrogate pair and produce an invalid string.

## 11. How Do UTF-8 and UTF-16 Differ?

| Criterion | UTF-8 | UTF-16 |
|---|---|---|
| Code unit | 8 bits | 16 bits |
| Length per scalar value | 1–4 bytes | 1 or 2 code units |
| ASCII | 1 byte, directly compatible | 1 16-bit code unit |
| Common non-ASCII BMP characters | Typically 2 or 3 bytes | Typically 1 code unit |
| Non-BMP characters | 4 bytes | 2 code units |
| Endianness | Not applicable | Requires byte-order specification when stored as bytes |
| Prevalence | Web, files, protocols, and Unix-like systems | Certain APIs/runtimes, including JavaScript and Java string representation |

Neither encoding always uses fewer bytes for every language. Mostly ASCII text is typically more compact in UTF-8; some texts heavy in BMP characters can have different sizes in UTF-16.

In practice, UTF-8 is a strong default for most new file formats and protocols because of broad compatibility and endian-independence. UTF-16 still appears in some APIs and runtimes; convert explicitly at boundaries.

## 12. Endianness and BOM

UTF-16 code units are 16 bits wide. When storing as bytes, byte order must be specified:

- **UTF-16BE:** most significant byte first.
- **UTF-16LE:** least significant byte first.

Example code unit U+0041 with value `0x0041`:

| Encoding | Bytes |
|---|---|
| UTF-16BE | `00 41` |
| UTF-16LE | `41 00` |

### 12.1. Byte Order Mark

A Byte Order Mark (BOM) is a marker at the beginning of a stream that can help identify encoding or byte order:

| Encoding | Common byte signature |
|---|---|
| UTF-8 BOM | `EF BB BF` |
| UTF-16BE BOM | `FE FF` |
| UTF-16LE BOM | `FF FE` |

In UTF-16, a BOM can indicate byte order if permitted by the format. Some protocols or formats fix byte order beforehand and do not need a BOM.

UTF-8 has no endianness issue and does not need a BOM. Some tools still write a UTF-8 BOM to aid detection, yet older parsers or programs may treat those three bytes as file content at the beginning. Therefore, add a BOM only when required by the target format or environment.

## 13. Unicode Normalization

The same text can have multiple textually equivalent code point sequences. For example, the letter `é`:

- Precomposed form: U+00E9.
- Decomposed form: U+0065 U+0301.

Both typically render identically yet have different bytes and lengths. **Unicode normalization** standardizes equivalent sequences according to Unicode rules.

### 13.1. Four Normalization Forms

| Form | Meaning |
|---|---|
| NFC | Canonical decomposition followed by canonical composition |
| NFD | Canonical decomposition |
| NFKC | Compatibility decomposition followed by canonical composition |
| NFKD | Compatibility decomposition |

NFC is commonly used when a canonical composed form is desired. NFD produces decomposed forms. NFKC/NFKD also apply compatibility equivalences, which may erase certain formatting distinctions or presentational meanings.

Character properties, segmentation rules, and normalization data are defined per Unicode version. When multiple services process identifiers or data requiring consistent comparison, control Unicode library versions and upgrade policies to avoid diverging results across components.

### 13.2. When Is Normalization Needed?

Normalization is useful when:

- Comparing strings that may be entered in multiple Unicode-equivalent forms.
- Creating lookup keys or identifiers requiring consistent representation.
- Avoiding storing identical content in unnecessarily varying code point forms.
- Standardizing data before search indexing, per application policy.

Normalization is not transliteration. It does not automatically strip Vietnamese diacritics, translate languages, or resolve all visually similar characters.

### 13.3. NFKC Can Discard Distinctions

Characters with compatibility forms, such as full-width characters or ligatures, may be mapped to ordinary compatible equivalents. This helps in certain search or identifier workflows, yet should not be applied indiscriminately to original text when exact spelling must be preserved.

### 13.4. Normalization Does Not Resolve Confusables

Two characters from different scripts can look nearly identical while having distinct code points. For example, Latin `a` and Cyrillic `а` look similar in many fonts yet are two different characters.

Normalization does not necessarily collapse them into one. Systems handling usernames, domains, or identifiers need dedicated confusable and script-mixing detection policies if required by the threat model.

## 14. Case Conversion and Case Folding

Upper/lowercase conversion is not simply adding or subtracting a constant in character codes. Rules depend on language and Unicode properties.

- **Lowercase/uppercase conversion:** changes letter casing per Unicode and appropriate locale rules.
- **Case folding:** produces a form suited for case-insensitive comparison, commonly used in search or matching.

Some languages have special rules. For example, the letter `I` in Turkish has uppercase/lowercase mappings different from simple English rules.

Do not blindly lowercase all text to form identifier keys without defining locale, normalization, and case-folding policies. For passwords, never silently lowercase or case-fold, because doing so alters the secret entered by the user.

## 15. String Length: Bytes, Code Units, Code Points, and Graphemes

A string can have multiple different lengths depending on the unit measured.

| Text | UTF-8 bytes | UTF-16 code units | Code points | Typical grapheme clusters |
|---|---:|---:|---:|---:|
| `A` | 1 | 1 | 1 | 1 |
| `é` (U+00E9) | 2 | 1 | 1 | 1 |
| `e` + U+0301 | 3 | 2 | 2 | 1 |
| `😀` | 4 | 2 | 1 | 1 |
| `👨‍👩‍👧‍👦` | Many bytes | Many code units | Many code points | Usually 1 |

Therefore:

- Byte length is used for storage sizing or packet limits.
- Code unit length reflects internal units of certain runtimes.
- Code point length counts Unicode values in a valid string.
- Grapheme cluster length approximates user-perceived characters.

Before writing a `length`, `truncate`, or validation function, verify which unit the requirement specifies.

## 16. String Indexing Across Programming Languages

Runtimes use different string models:

| Environment | Common interpretation |
|---|---|
| C with `char *` | NUL-terminated byte sequence; UTF-8 requires handling multiple bytes per scalar value |
| Python `str` | Unicode string; `len()` counts code points, not grapheme clusters |
| Java `String` | UTF-16 code units; `length()` counts code units |
| JavaScript `String` | UTF-16 code units; `length` counts code units |
| Rust `str` | Valid UTF-8; `len()` returns byte count, not code point count |

### 16.1. JavaScript Example

~~~javascript
const s = "😀";

console.log(s.length);        // 2 UTF-16 code units
console.log([...s].length);   // 1 code point

const parts = [...new Intl.Segmenter("vi", {
  granularity: "grapheme"
}).segment("e\u0301")];

console.log(parts.length);    // 1 grapheme cluster
~~~

`[...s]` iterates by code point for valid strings, yet does not segment grapheme clusters. `Intl.Segmenter` supports segmentation according to Unicode rules in runtimes implementing this API.

### 16.2. Python Example

~~~python
import unicodedata

s1 = "\u00e9"       # é: one code point
s2 = "e\u0301"      # e + combining acute: two code points

print(len(s1))      # 1
print(len(s2))      # 2
print(s1 == s2)     # False before normalization

n1 = unicodedata.normalize("NFC", s1)
n2 = unicodedata.normalize("NFC", s2)
print(n1 == n2)     # True
~~~

Python's `len()` is not the grapheme cluster count. If a UI requires limiting by user-perceived characters, use an appropriate Unicode segmentation library.

### 16.3. C Example with UTF-8

~~~c
#include <stdio.h>
#include <string.h>

int main(void) {
    const char text[] = "\xF0\x9F\x98\x80"; /* U+1F600 */
    printf("bytes = %zu\n", sizeof(text) - 1);
    printf("strlen = %zu\n", strlen(text));
    return 0;
}
~~~

On systems with 8-bit bytes, the UTF-8 string for this emoji has four bytes. `strlen()` counts bytes up to the terminating NUL byte, not code points or grapheme clusters. In C, `char` is not inherently a Unicode character.

## 17. Encoding and Decoding Data

**Encoding** converts a Unicode string into bytes according to a rule. **Decoding** converts bytes into a Unicode string under a specified encoding.

~~~mermaid
flowchart LR
    A["Unicode string in application"] --> B["Encoder: UTF-8 or UTF-16"]
    B --> C["Byte sequence"]
    C --> D["File / network / database"]
    D --> E["Received byte sequence"]
    E --> F["Decoder with matching encoding"]
    F --> G["Unicode string"]
~~~

Python example:

~~~python
text = "Xin chào 😀"

data = text.encode("utf-8")
restored = data.decode("utf-8")

assert restored == text
print(data.hex())
~~~

If the wrong encoding is used when decoding, the program can produce garbled text or raise an error. Never guess encoding from just a few bytes when the format already provides metadata or declaration rules.

### 17.1. Strict vs. Replacement

Python allows selecting an error policy:

~~~python
raw = b"\xff"

raw.decode("utf-8", errors="strict")      # UnicodeDecodeError
raw.decode("utf-8", errors="replace")     # contains U+FFFD
~~~

`strict` helps catch invalid data. `replace` is useful when displaying untrusted content or recovering logs, though it can lose original byte information. If forensics or exact round-trip is required, retain the original bytes.

### 17.2. Round-Trip

A string can be encoded and decoded back to the original when using the correct encoding, consistent policy, and valid input:

\[
\operatorname{decode}(\operatorname{encode}(s)) = s
\]

With limited code pages, some characters cannot be represented. Converting to such a code page may fail, substitute `?`, or lose data depending on policy.

## 18. Text in Files, Networks, and Databases

### 18.1. Files

File formats should specify encoding via explicit convention or metadata. UTF-8 is typically a convenient choice for multilingual text. If a file uses UTF-16, byte order and BOM handling must be known.

Filenames on a filesystem may be processed under OS- and filesystem-specific rules. Never assume all filesystems normalize filenames to the same Unicode form.

### 18.2. Network Protocols

Protocols should explicitly specify the encoding of text fields. For JSON exchanged over a network, UTF-8 is the standard encoding widely supported across modern systems.

Never let a client send UTF-8 while the server guesses Windows-1252 or a locale-dependent encoding. The exact same bytes must be interpreted consistently across intermediaries and backends.

### 18.3. Databases

Databases need appropriate character set and collation configurations. Character sets determine how characters are stored and represented; collations determine comparison, sorting, and sometimes matching rules.

Two strings may have different bytes yet be considered equal by a collation; conversely, identical appearance does not guarantee identical bytes or code points. Unique indexes must follow proper business rules to avoid false duplicates or mismatched keys.

### 18.4. Line Endings

Systems may represent line endings with:

- LF (`0x0A`), common on Unix-like systems.
- CRLF (`0x0D 0x0A`), common in Windows text formats.
- CR (`0x0D`), used in some legacy formats.

Line endings are not a difference between UTF-8 and UTF-16. They are a text-content convention at a layer above encoding.

## 19. Sorting, Searching, and Collation

Byte comparison is not equivalent to natural-language sorting.

- Code point order does not always match dictionary order for a language.
- Two strings equivalent after normalization may still have different bytes.
- Vietnamese sorting rules can differ from English or Turkish.
- Case-insensitive search needs proper case folding and locale rules.

When sorting personal names, place names, or natural-language text, use a collation/locale-aware library instead of raw UTF-8 byte comparison.

Accent-insensitive or fuzzy search is a separate policy. It may involve stripping diacritics, case folding, or transliteration, while keeping the original text intact for display and preserving meaning.

## 20. Security Pitfalls and Unicode Consistency

Unicode supports many writing systems, yet also introduces edge cases needing careful handling.

### 20.1. Truncation Mid-Sequence

Truncating UTF-8 at an arbitrary byte count can slice inside a multi-byte sequence, leaving an invalid byte sequence.

Even cutting on a code point boundary can still split a grapheme cluster—for instance, keeping a base letter while dropping a combining mark or splitting a ZWJ emoji.

Solutions:

- If enforcing storage/protocol byte limits, truncate at a valid UTF-8 boundary.
- If limiting displayed content, truncate by grapheme cluster.
- Never split UTF-16 in the middle of a surrogate pair.

### 20.2. Unicode Confusables

Characters from different scripts can look nearly identical. An attacker can craft usernames, domains, or filenames that mimic trusted identifiers.

For sensitive identifiers, consider:

- Allowed script policies.
- Detecting suspicious mixed-script strings.
- Unicode confusable detection using appropriate standard data.
- Displaying escaped forms or supplementary info when needed.
- Consistent normalization before comparison.

### 20.3. Bidi Controls and Invisible Characters

Bidirectional control characters, zero-width characters, and combining marks can make content render in a different order or appearance than readers expect.

In source code, logs, filenames, and identifiers, consider flagging or rejecting unnecessary control characters. Never strip all invisible characters blindly, because some are valid components of text and emoji.

### 20.4. Differing Decoders Across Layers

If a reverse proxy, application server, and backend decode invalid byte sequences using different rules, the exact same request can be interpreted as two different strings.

Align on:

- Accepted encodings.
- Strict vs. replacement error mode.
- Normalization rules.
- Canonicalization rules before authorization and path validation.
- Byte/code point/grapheme limits at the same logical layer.

Never validate one form of a string and then use a differently decoded/normalized form to access resources.

### 20.5. Passwords and Normalization

Do not silently trim, lowercase, case-fold, or normalize passwords unless specified by the authentication policy. Altering the string can make the user's input diverge from the original secret.

If a system defines a Unicode normalization policy for passwords, apply it consistently at both creation and verification, document the behavior clearly, and avoid silently changing legacy credentials.

## 21. Safe Text-Processing Pipeline

A reliable pipeline:

1. Receive bytes from file, socket, or database.
2. Identify encoding according to the data source contract.
3. Decode with a strict decoder when validity is required.
4. Apply normalization per application purpose and policy.
5. Validate control characters, scripts, length, and business rules.
6. Compare or look up using appropriate collation/case folding.
7. Store internally as runtime Unicode strings or standard database encoding.
8. Encode explicitly when outputting to file, network, or API.

Avoid converting through multiple unnecessary code pages. Each conversion can lose data if the target cannot represent a source character.

### 21.1. Example: Accepting a Username

Suppose an API accepts a username:

- Require UTF-8 input.
- Reject invalid UTF-8 byte sequences.
- Apply NFC if required by the identifier policy.
- Apply case folding under chosen rules if usernames are case-insensitive.
- Check grapheme or code point count per product requirements.
- Check control characters, scripts, and confusables per threat model.
- Store the normalized key alongside the original display form if business logic preserves user casing/input.

Apply this policy consistently during registration, login, search, and duplicate-username checks.

## 22. Common Mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Treating extended ASCII as a single map | Bytes are interpreted differently across systems | Specify the code page or use Unicode |
| Equating Unicode and UTF-8 | Confusing codespace with encoding | Distinguish code points from encoding scheme |
| Treating one code point as one visible character | Miscounting combining marks and emoji | Use grapheme segmentation when needed |
| Assuming UTF-16 is always one code unit per character | Splitting surrogate pairs | Handle supplementary code points |
| Cutting UTF-8 at arbitrary byte positions | Producing invalid byte sequences | Truncate at encoding boundaries |
| Measuring `length` without specifying units | Incorrect data limits | Specify bytes, code units, code points, or graphemes |
| Decoding with the wrong encoding | Mojibake or data loss | Declare encoding explicitly |
| Stripping BOM unconditionally in all formats | Can break UTF-16 byte order | Follow format and API specifications |
| Applying NFKC to all text | Losing compatibility distinctions | Choose normalization based on purpose |
| Comparing raw bytes for natural-language sorting | Non-locale ordering | Use appropriate collation |
| Checking only visual appearance | Missing confusables or control characters | Check code points and Unicode policy |
| Normalizing passwords arbitrarily | Altering user-entered secrets | Define an explicit authentication policy |

## 23. Checklist for Designing a Text System

Before storing or transmitting text, determine:

1. What is the input encoding?
2. Is data validated as valid UTF-8/UTF-16?
3. Does the system measure limits in bytes, code units, code points, or grapheme clusters?
4. Is normalization needed? NFC, NFD, NFKC, or NFKD?
5. Is locale-aware case folding or collation needed?
6. Is a Byte Order Mark permitted or required by the format?
7. Do proxy, server, database, and client share the same decoding rules?
8. Is detection of invisible characters, bidi controls, or confusables needed?
9. Is truncation performed on valid boundaries?
10. Are original bytes preserved when needed for forensics or round-trip?

## 24. Self-Check

1. How many values does ASCII represent, and how many bits does it use?
2. Why is "extended ASCII" an ambiguous term?
3. How do Unicode and UTF-8 differ?
4. How does a code point differ from a Unicode scalar value?
5. How does a grapheme cluster differ from a code point?
6. Why can the letter `é` have two Unicode representations?
7. How many bytes does UTF-8 use per scalar value?
8. Why does UTF-8 have no little-endian or big-endian variant?
9. Which byte pattern marks a continuation byte in UTF-8?
10. What is an overlong encoding, and why must decoders reject it?
11. How does UTF-16 represent code points outside the BMP?
12. Which surrogate pair represents U+1F600?
13. How do UTF-16BE and UTF-16LE differ?
14. What role does a BOM serve, and does UTF-8 require one?
15. How does NFC differ from NFKC?
16. Why can `length` in JavaScript differ from code point count?
17. Why does `strlen()` not count UTF-8 characters?
18. Why is strict decoding important at protocol boundaries?
19. Does Unicode normalization eliminate all confusables?
20. Which unit should be considered when truncating text for UI display?

**Answer hints:** ASCII has 128 7-bit values; extended ASCII spans multiple code pages; Unicode defines code points while UTF-8 encodes them as bytes; scalar values exclude the surrogate range; grapheme clusters group one or more code points into a user-perceived unit; `é` can be U+00E9 or U+0065 U+0301; UTF-8 uses 1–4 bytes; UTF-8 is an endian-independent byte sequence; continuation bytes match `10xxxxxx`; overlong encodings use more bytes than necessary and can cause validation discrepancies; UTF-16 uses high/low surrogate pairs outside the BMP; U+1F600 is D83D DE00; BE writes the high byte first while LE writes the low byte first; a BOM can signal byte order/encoding while UTF-8 does not need one; NFKC also applies compatibility mappings; JavaScript length counts UTF-16 code units; strlen counts bytes up to NUL; strict decoding prevents differing interpretations across layers; normalization does not resolve all confusables; UIs usually need grapheme clusters.

## 25. Conclusion

Text in computers requires a convention mapping character values to bytes. ASCII covers only 128 basic values; Unicode provides a broader codespace, while UTF-8 and UTF-16 specify how to encode Unicode scalar values. UTF-8 uses one to four bytes and is ASCII-compatible; UTF-16 uses one or two 16-bit code units, with surrogate pairs for non-BMP code points. Bytes, code units, code points, and grapheme clusters are distinct units and cannot be used interchangeably when counting, truncating, or validating strings. Reliable text-processing systems declare encodings explicitly, decode strictly, normalize and collate purposefully, and check Unicode edge cases at file, network, database, and UI boundaries.
