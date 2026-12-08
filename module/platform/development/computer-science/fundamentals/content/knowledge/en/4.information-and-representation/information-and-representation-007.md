# Characters, Unicode, Code Points, and UTF-8 / UTF-16 Encodings

The letter "Đ", an acute accent, the emoji "😀", and even a space can all appear inside a program. Yet computers store and transmit data as **bits and bytes**, not directly as the letter shapes we see. How do two programs on different operating systems interpret the same Vietnamese string alike? Why can a single emoji occupy four bytes in UTF-8 yet two code units in UTF-16? Why do two identical-looking words sometimes fail an equality check?

To answer these questions, we must distinguish **character**, **Unicode code point**, **code unit**, and **byte**. This is foundational to information representation in computer science, directly connected to strings in programming languages, database storage, network communication, file I/O, and real-world text processing.

## Learning Objectives

After this lesson, you can:

1. Distinguish abstract character, visual shape (*glyph*), code point, code unit, and byte.
2. Read Unicode notation such as `U+0041`, `U+00E9`, `U+1F600`; know the code point range and scalar value rules.
3. Explain how UTF-8 and UTF-16 encode code points; read concrete examples in hexadecimal.
4. Distinguish lengths measured in bytes, code units, code points, and user-perceived character clusters.
5. Identify issues with Unicode normalization, byte order (*endianness*), BOM, misdecoding, and invalid encoded sequences.
6. Apply this knowledge when designing string-processing code, storage, data exchange, and testing for Vietnamese text.

## 1. From Text Humans See to Data Machines Process

Consider the displayed string **"Hà 😀"**. Humans see letters, a space, and a symbol. A computer relies on a multi-layer pipeline:

~~~mermaid
flowchart TD
    A["Text entered by user"] --> B["Abstract characters and display clusters"]
    B --> C["Sequence of Unicode code points"]
    C --> D["Encoding rules: UTF-8 or UTF-16"]
    D --> E["Code units"]
    E --> F["Bytes stored on disk or sent over network"]
    F --> G["Decoding under the same standard"]
    G --> H["Code point sequence and string in program"]
    H --> I["Font + text shaping engine → visual display"]
~~~

This is a conceptual diagram. In implementation, programs can manipulate already-decoded strings directly, while turning characters into rendered shapes depends on the text shaping engine, fonts, and display environment.

| Concept | Question It Answers | Example |
| --- | --- | --- |
| Character | What meaningful unit of text is this? | Letter A, letter đ, acute accent |
| Glyph | In what visual shape is it drawn on screen? | Same letter A, but different fonts or typefaces |
| Code point | Which number does Unicode assign to the encoded unit? | A = U+0041 |
| Code unit | How many bits are used per encoding step? | UTF-8: 8 bits; UTF-16: 16 bits |
| Byte | How does the actual bit sequence get stored or transmitted? | U+0041 in UTF-8 = byte `41` |
| Extended grapheme cluster | Where does a user perceive a single unit of text? | `e` + combining acute accent can look like one letter é |

**Never equate** "one visible character" with "one code point", "one byte", or "one code unit." Confusing them causes many text-processing bugs.

## 2. What Problem Does Unicode Solve?

Before a unified text representation existed across systems, different **character encodings** could assign the same byte value to different characters. If sender and receiver interpreted bytes under different code pages, text became garbled.

**ASCII** is a 7-bit character set with 128 values from 0 to 127, covering basic Latin letters, digits, punctuation, and control characters. For example, `A` corresponds to decimal 65, or hexadecimal `41`. ASCII lacks Vietnamese letters and tone marks, other writing systems, and emoji.

**Unicode** is a universal standard that assigns **code points** to characters and symbols across writing systems, while defining related properties and text-processing algorithms. Unicode **is not merely a byte table** or a single file storage format. To convert code points into bytes, a program selects a **Unicode encoding form** such as UTF-8 or UTF-16.

Two programs can use different encoding forms yet, after proper decoding, recover the exact same sequence of Unicode code points.

### 2.1. U+ Notation and Hexadecimal

Code points are typically written as `U+` followed by a **hexadecimal** number:

| Notation | Decimal Value | Meaning |
| --- | ---: | --- |
| `U+0041` | 65 | Latin capital letter A |
| `U+0061` | 97 | Latin small letter a |
| `U+00E9` | 233 | Precomposed letter é |
| `U+0110` | 272 | Latin capital letter D with stroke (Đ) |
| `U+0301` | 769 | Combining acute accent |
| `U+20AC` | 8364 | Euro sign € |
| `U+1F600` | 128512 | Emoji 😀 |

Base 16 uses digits `0`–`9` and `A`–`F`. In this context, `U+0041` **is the numeric notation for a code point**, whereas `41` inside a byte table is a **hexadecimal byte value**. Having the same two digits does not mean they are always the same kind of data.

### 2.2. Code Points and Unicode Scalar Values

The Unicode code space spans **U+0000 to U+10FFFF**, totaling 1,114,112 possible numeric positions. However:

- Not every position is assigned to a character.
- The range **U+D800 to U+DFFF** is reserved for **UTF-16 surrogates**; these are not valid **Unicode scalar values** to be encoded on their own.
- Valid scalar values are code points from U+0000 to U+10FFFF, **excluding** the surrogate range above.

A code point being in the valid range does not automatically mean Unicode has assigned a character to it. "Valid to encode" and "currently assigned to a character by Unicode" are distinct concepts.

In many programming languages, decoding valid UTF-8 or UTF-16 produces sequences of scalar values; some string types or APIs may still hold **lone surrogates** for compatibility reasons. When encountering them, define an explicit error-handling policy rather than assuming all in-memory data is valid.

## 3. Three Easily Confused Quantities: Code Point, Code Unit, and Byte

A **code unit** is the basic arithmetic unit of an encoding, not necessarily matching one character.

- UTF-8 uses **8-bit** code units: one scalar value is represented by **1–4 bytes**.
- UTF-16 uses **16-bit** code units: one scalar value is represented by **1 or 2 16-bit units**, i.e., 2 or 4 bytes when serialized to standard bytes.
- One user-perceived character can consist of **multiple code points**; combining diacritics and emoji sequences are familiar examples.

### Comparison Table

| Character or symbol | Code point | UTF-8 (hex bytes) | UTF-16 (hex code units) | UTF-16LE (hex bytes) |
| --- | --- | --- | --- | --- |
| `A` | U+0041 | `41` | `0041` | `41 00` |
| `é` | U+00E9 | `C3 A9` | `00E9` | `E9 00` |
| `Đ` | U+0110 | `C4 90` | `0110` | `10 01` |
| `€` | U+20AC | `E2 82 AC` | `20AC` | `AC 20` |
| `😀` | U+1F600 | `F0 9F 98 80` | `D83D DE00` | `3D D8 00 DE` |

Byte sequences in the table assume **no BOM** at the beginning of the data. Note that the UTF-16 column lists **16-bit code unit values**, whereas the UTF-16LE column lists **actual bytes in little-endian order**.

For example, the same letter `A` can be **one byte** in UTF-8 and **two bytes** in UTF-16LE. This **does not** change its code point U+0041.

## 4. UTF-8: Variable-Length Encoding from 1 to 4 Bytes

**UTF-8** is a Unicode encoding form using bytes as code units. It is ubiquitous in source files, web pages, APIs, and text exchange protocols because it is compatible with ASCII for the first 128 values.

| Scalar value range | UTF-8 bytes | Bit template of bytes |
| --- | ---: | --- |
| U+0000–U+007F | 1 | `0xxxxxxx` |
| U+0080–U+07FF | 2 | `110xxxxx 10xxxxxx` |
| U+0800–U+FFFF, excluding surrogates | 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| U+10000–U+10FFFF | 4 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

The `x` bits hold the bits of the code point. The leading byte determines the sequence length; continuation bytes (if any) start with `10`. Thanks to this structure, a decoder can tell a valid leading byte apart from a continuation byte.

### 4.1. Encoding the Letter A

Code point U+0041 = 65 = `1000001` in binary, fitting within 7 bits.

~~~text
Unicode scalar: U+0041
UTF-8 template: 0xxxxxxx
Binary byte   : 01000001
Hex byte      : 41
~~~

Because code points U+0000–U+007F match the corresponding ASCII byte values, plain ASCII text is valid UTF-8 with **the exact same byte sequence**.

### 4.2. Encoding the Letter é

U+00E9 = 233, greater than 127, so it needs **two bytes**. UTF-8 template: `110xxxxx 10xxxxxx`. Write 233 in 11 bits:

~~~text
Code point        : U+00E9
11-bit binary     : 00011101001
Split per template: 00011 | 101001
Add byte prefixes : 11000011 | 10101001
UTF-8 hex         : C3 A9
~~~

Reading bytes `C3 A9` with proper UTF-8 yields `é`. Decoding them with a different encoding can produce two unwanted characters.

### 4.3. Euro Sign and Emoji

Longer-length examples:

~~~text
€   U+20AC   → UTF-8: E2 82 AC
😀  U+1F600  → UTF-8: F0 9F 98 80
~~~

The emoji 😀 needs **four bytes**, not because the emoji image renders larger, but because **its code point value** lies in U+10000–U+10FFFF.

### 4.4. Validity Conditions for UTF-8

Not every byte sequence is valid UTF-8. A decoder must check:

1. The leading byte and count of continuation bytes match the template.
2. Continuation bytes start with `10`.
3. The sequence uses the **shortest valid form**; *overlong encodings* are rejected.
4. The decoded value is a valid Unicode scalar value; lone surrogates and values above U+10FFFF are forbidden.

For instance, **`C0 AF` is not a valid UTF-8 encoding of `/`**: `/` (U+002F) must be encoded as the single byte `2F`; an overlong representation is invalid. Strict decoders must reject malformed sequences like that.

This affects both correctness and security: if two parts of a system interpret a byte sequence differently, path checks, data keys, or usernames can become inconsistent.

## 5. UTF-16: One or Two 16-Bit Code Units

**UTF-16** encodes a Unicode scalar value using either **one 16-bit unit** or a **pair of two 16-bit units**, called a **surrogate pair**.

- U+0000–U+FFFF **excluding surrogates**: one 16-bit code unit holding the code point value directly.
- U+10000–U+10FFFF: two code units, consisting of a **high surrogate** in U+D800–U+DBFF and a **low surrogate** in U+DC00–U+DFFF.
- An unpaired high or low surrogate **is not valid UTF-16**.

### 5.1. Computing a Surrogate Pair

Suppose code point P lies in U+10000–U+10FFFF:

1. Subtract `0x10000` from P, giving U in `0x00000`–`0xFFFFF` (20 bits).
2. Take the high 10 bits: `H = 0xD800 + (U >> 10)`.
3. Take the low 10 bits: `L = 0xDC00 + (U & 0x3FF)`.
4. UTF-16 is the **two code units** H followed by L.

For 😀, P = `0x1F600`:

~~~text
P - 0x10000 = 0x0F600
High 10 bits = 0x03D
Low 10 bits  = 0x200

H = 0xD800 + 0x03D = 0xD83D
L = 0xDC00 + 0x200 = 0xDE00

UTF-16 code units: D83D DE00
~~~

To convert back from a valid pair H, L to a code point:

~~~text
P = 0x10000 + ((H - 0xD800) << 10) + (L - 0xDC00)
~~~

This example explains why "string length" in an environment using **UTF-16 code units** can be 2 for the single emoji 😀, even though it is one code point and typically renders as one symbol.

### 5.2. UTF-16LE, UTF-16BE, and Byte Order

One **16-bit code unit** consists of two bytes. When writing to a file or sending over a network, systems must agree on whether the high byte or low byte comes first:

| Variant | Convention | U+0041 | U+1F600 (two units D83D DE00) |
| --- | --- | --- | --- |
| UTF-16BE (*big-endian*) | High byte first | `00 41` | `D8 3D DE 00` |
| UTF-16LE (*little-endian*) | Low byte first | `41 00` | `3D D8 00 DE` |

**Unicode code points do not change** when converting between UTF-16LE and UTF-16BE. The difference lies solely in the byte order used to serialize **each 16-bit unit**. Reading UTF-16LE bytes assuming UTF-16BE can turn A into another code point or make the string undecodable.

### 5.3. BOM (Byte Order Mark)

**BOM** is a marker placed at the start of some text streams. It corresponds to code point U+FEFF:

- UTF-16BE with BOM: `FE FF`.
- UTF-16LE with BOM: `FF FE`.
- UTF-8 may carry a BOM: `EF BB BF`; UTF-8 does not need a BOM to determine byte order.

A BOM **is not mandatory for every UTF-16 stream** when encoding is explicitly agreed upon, e.g., an interface specifying UTF-16LE. When a format or protocol relies on a BOM to detect byte order, omitting both the BOM and encoding metadata can cause misinterpretation.

In UTF-8, a leading BOM is usually unnecessary and can break tools not expecting it. When working with UTF-8 files, know whether your tools strip the BOM automatically or treat it as U+FEFF at the start of the content.

## 6. String Length: "One Character" Can Be Counted in Multiple Ways

To design string truncation, form length limits, or buffer sizing, asking **"how long is the string?"** is not enough. You must ask **long in which unit**.

| Data | Code points | Code point count | UTF-8 bytes | UTF-16 code units | Typical user-perceived clusters |
| --- | --- | ---: | ---: | ---: | ---: |
| `A` | U+0041 | 1 | 1 | 1 | 1 |
| `é` (precomposed) | U+00E9 | 1 | 2 | 1 | 1 |
| `e` + combining acute | U+0065 U+0301 | 2 | 3 | 2 | 1 |
| `😀` | U+1F600 | 1 | 4 | 2 | 1 |
| `🇻🇳` (Vietnam flag) | U+1F1FB U+1F1F3 | 2 | 8 | 4 | Usually 1 |

An **extended grapheme cluster** closely matches what users perceive as "one character" when editing text, though exact rendering still depends on fonts and software. For instance, a flag is built from **two regional indicator symbols**, and not all environments render them as a single flag image.

An emoji sequence can also contain a **variation selector**, **skin tone modifier**, or **zero-width joiner (ZWJ)** combining multiple code points into one complex glyph. Thus, counting code points is **not** counting displayed character clusters either.

### Implications for String-Processing Algorithms

- **Slicing by bytes** can slice inside a multi-byte UTF-8 sequence, creating invalid data.
- **Slicing by UTF-16 code units** can split a surrogate pair in half.
- **Slicing by code points** can still separate a base letter from its combining mark or split an emoji sequence.
- For input fields, cursor movement, and limiting "visible characters", consider operating on **grapheme clusters**, not just bytes or code points.

No single count suits every purpose. Packet quotas need bytes; encoding algorithms need code units; Unicode processing needs code points; user interfaces usually need grapheme clusters.

## 7. Vietnamese Text and Unicode Normalization: Same Appearance Does Not Guarantee Same Data

Vietnamese uses tone marks and numerous diacritics. Unicode allows certain text to have **different code point sequences that are canonically equivalent**.

For example, **é** can be represented in two ways:

~~~text
Precomposed:
é      → U+00E9          → UTF-8: C3 A9

Decomposed:
e + ◌́  → U+0065 U+0301   → UTF-8: 65 CC 81
~~~

Both may render identically, yet their code point sequences and byte sequences **differ**. Comparing strings code-point-by-code-point or byte-by-byte can conclude the two values are unequal, even though users see the exact same letter.

### 7.1. Four Common Normalization Forms

| Form | Purpose | Notes |
| --- | --- | --- |
| **NFC** | Canonical decomposition followed by canonical composition | Often useful for bringing text into a stable representation |
| **NFD** | Canonical decomposition | Produces sequences of base letters and combining marks |
| **NFKC** | Compatibility decomposition followed by canonical composition | Can alter visual/semantic distinctions of certain characters |
| **NFKD** | Compatibility decomposition | Can lose distinctions needed in original data |

**NFC/NFD** preserve canonical equivalence; **NFKC/NFKD** also collapse compatibility equivalents, so they cannot be treated as "meaning-preserving" transforms in every application.

When comparing names, searching, or generating keys, a system must specify whether and when normalization occurs. Never assume **stripping Vietnamese accents** or **lowercasing everything** is Unicode-equivalent: such transformations can erase important distinctions in user data.

### 7.2. Python Example: Comparing Before and After Normalization

~~~python
import unicodedata

precomposed = "\u00E9"   # é: one code point
decomposed = "e\u0301"    # e + combining acute accent: two code points

assert precomposed != decomposed
assert len(precomposed) == 1
assert len(decomposed) == 2

assert unicodedata.normalize("NFC", decomposed) == precomposed
assert unicodedata.normalize("NFD", precomposed) == decomposed

assert precomposed.encode("utf-8").hex(" ") == "c3 a9"
assert decomposed.encode("utf-8").hex(" ") == "65 cc 81"
~~~

The strings `"\u00E9"` and `"e\u0301"` use **Unicode escapes in Python source** to explicitly specify code point sequences. They do not dictate whether an external file uses UTF-8 or UTF-16.

**Note:** Normalization alone does not solve all text comparison problems. Case-insensitive matching, language-specific lookups, lexicographical collation, and detecting visually similar characters (*confusables*) are distinct problems requiring separate rules.

## 8. Encoding and Decoding Operations in Programs

**Encoding** turns a sequence of code points into a byte sequence under a chosen standard. **Decoding** uses the matching standard to turn bytes back into a string.

~~~mermaid
flowchart LR
    A["Unicode string<br/>Aé😀"] -->|"encode UTF-8"| B["Bytes<br/>41 C3 A9 F0 9F 98 80"]
    B -->|"decode UTF-8"| C["Unicode string<br/>Aé😀"]
    A -->|"encode UTF-16LE"| D["Bytes<br/>41 00 E9 00 3D D8 00 DE"]
    D -->|"decode UTF-16LE"| E["Unicode string<br/>Aé😀"]
~~~

In Python 3, `str` represents text strings, whereas `bytes` holds raw byte data. This distinction is valuable when reading binary files, sending HTTP requests, or working with network protocols.

~~~python
text = "Aé😀"

utf8_data = text.encode("utf-8")
utf16le_data = text.encode("utf-16-le")
utf16be_data = text.encode("utf-16-be")

print(utf8_data.hex(" "))     # 41 c3 a9 f0 9f 98 80
print(utf16le_data.hex(" "))  # 41 00 e9 00 3d d8 00 de
print(utf16be_data.hex(" "))  # 00 41 00 e9 d8 3d de 00

assert utf8_data.decode("utf-8") == text
assert utf16le_data.decode("utf-16-le") == text
assert utf16be_data.decode("utf-16-be") == text

assert len(text) == 3          # 3 code points in this example
assert len(utf8_data) == 7     # 7 bytes
assert len(utf16le_data) == 8  # 8 bytes = 4 16-bit units
~~~

In the code above, `utf-16-le` and `utf-16-be` specify byte order explicitly and do not automatically prepend a BOM. Using the bare `utf-16` codec name in Python may emit or expect a BOM; so when exact byte layouts matter, state the variant and data contract explicitly.

### 8.1. Invalid Sequences and Error-Handling Policies

When a byte sequence is invalid under the selected encoding, three common handling strategies exist:

| Policy | Meaning | Risk or Benefit |
| --- | --- | --- |
| **Strict** | Raise an error on invalid data | Protects integrity, makes error sources easy to spot |
| **Replace** | Replace invalid part with a replacement character, usually U+FFFD | Allows continued display, but loses original data |
| **Ignore** | Drop invalid part | Silently drops data; avoid for identifiers or critical processing |

Example:

~~~python
invalid_utf8 = b"\xff"

try:
    invalid_utf8.decode("utf-8")  # strict is the default
except UnicodeDecodeError:
    print("Data is not valid UTF-8")

print(invalid_utf8.decode("utf-8", errors="replace"))  # �
~~~

The **replacement character U+FFFD** indicates corrupted content; original bytes or characters cannot be recovered from replaced text. For identifiers, configs, source code, or financial data, failing loudly is usually safer than silent modification.

### 8.2. Misdecoding Errors (*Mojibake*)

Suppose a program encodes `é` in UTF-8 as two bytes `C3 A9`, while the receiving program decodes them using a different 8-bit code page, such as Windows-1252. Those two bytes may render as `Ã©`.

The problem is not the font; the cause is **encoder on the sender side and decoder on the receiver side disagreeing**. Changing fonts usually cannot fix text that has already been misdecoded.

When encountering garbled text, check:

1. Are the original bytes still intact?
2. Which encoding produced the data?
3. Which encoding did the receiver use to decode it?
4. Did an intermediate step decode and re-encode under a different standard?
5. Does the file have a BOM or metadata declaring charset?

## 9. How Programming Languages Count and Iterate Strings

The same code point sequence can be represented differently in memory across languages. This directly affects `length` APIs, indexing, and iteration.

### 9.1. Python: String Length Counts Code Points

For ordinary Unicode strings, Python 3's `len(str)` counts string elements corresponding to **code points**, not bytes or grapheme clusters.

~~~python
text = "😀"
assert len(text) == 1
assert len(text.encode("utf-8")) == 4
assert len(text.encode("utf-16-le")) // 2 == 2

print(hex(ord(text)))  # 0x1f600
print(chr(0x1F600))    # 😀
~~~

`ord` gives the numeric code point of a length-1 string element; `chr` creates an element from a supported numeric value. This does not turn `len` into a visible-character counter: `len("e\u0301")` is still 2.

### 9.2. JavaScript: String Length Counts UTF-16 Code Units

In JavaScript, `String.length` and traditional indexing operate on **UTF-16 code units**:

~~~javascript
const text = "😀";
console.log(text.length);          // 2 UTF-16 code units
console.log(text.codePointAt(0));  // 128512 = U+1F600
console.log([...text].length);     // 1 code point when iterating by code point

const combined = "e\u0301";
console.log(combined.length);      // 2 UTF-16 code units
console.log([...combined].length); // 2 code points, though usually rendered as 1 letter
~~~

`[...text]` uses JavaScript's string iterator and pairs valid surrogates into one code point element. It does **not** segment by grapheme clusters. To handle user-perceived character clusters, use an appropriate Unicode segmentation API such as `Intl.Segmenter` with `granularity: "grapheme"` where supported.

This is a key lesson when porting algorithms across languages: **functions with the same name "length" can count in different units**.

## 10. Connections to Operating Systems, Files, Networks, and Databases

Unicode is not just character trivia; it governs how applications handle data across component boundaries.

### 10.1. Reading and Writing Files

A text file contains **bytes**. When opening a file in text mode, an application must know how to decode them. Relying on the default encoding of the OS or runtime can produce different results across two machines.

~~~python
# Example writing and reading a text file; filename is illustrative only.
sample = "Vietnamese: Đà Nẵng 😀"

with open("example.txt", "w", encoding="utf-8") as file:
    file.write(sample)

with open("example.txt", "r", encoding="utf-8") as file:
    restored = file.read()

assert restored == sample
~~~

This snippet illustrates specifying `encoding` explicitly; it does not require creating a file while reading the lesson. Files are merely byte stores; filenames, filesystems, and OS APIs may also have different Unicode rules for normalization or name comparison.

### 10.2. Network Data Exchange

For text sent over a network, both sides must agree on the encoding. A text HTTP response can declare:

~~~http
Content-Type: text/plain; charset=utf-8
~~~

An HTML document can declare encoding via a `meta` element:

~~~html
<meta charset="utf-8">
~~~

Depending on the format, protocols may mandate a specific Unicode encoding or signal it differently. For instance, JSON exchanged over modern network protocols normally uses UTF-8 per specification; escape notations like `"\u00E9"` belong to **JSON string syntax**, and do not by themselves dictate the message's byte encoding.

When data travels from browser to service to database, proper encoding and decoding at every step preserve letters and accents intact.

### 10.3. Databases, Keys, Search, and Sorting

Databases store text using Unicode-capable mechanisms, yet we must distinguish:

- **Encoding / character set:** how text data is represented as bytes.
- **Collation:** string comparison and sorting rules, often involving locale, case sensitivity, or accents.
- **Normalization:** converting equivalent Unicode sequences into a canonical form.
- **Uniqueness / identity:** the rules determining when two strings represent the same identifier.

For example, two registered usernames might **look identical** yet differ in NFC vs. NFD. If the application layer checks duplicates by byte equality while the database uses a different comparison rule, the app might accept what the database rejects, or vice versa.

For unique keys, accounts, and filenames, establish **one consistent normalization/comparison policy**, test accented Vietnamese inputs, and identify which data must remain verbatim. Never strip accents or flatten casing arbitrarily in ways that destroy meaning.

### 10.4. Memory Usage and Performance

For predominantly ASCII text, UTF-8 usually saves bytes over UTF-16 because each ASCII character takes 1 byte instead of 2 bytes in UTF-16LE/BE. For many characters in U+0800–U+FFFF, UTF-8 usually takes 3 bytes while UTF-16 takes 2 bytes. For code points above U+FFFF, both UTF-8 and UTF-16 take 4 bytes.

That is **raw representation cost**, excluding in-memory string headers, metadata, caching, compression, indexes, or algorithmic costs. Never conclude an application is automatically faster merely because UTF-8 or UTF-16 uses "fewer bytes" on a sample text.

## 11. Summary Comparison: UTF-8 vs. UTF-16

| Criterion | UTF-8 | UTF-16 |
| --- | --- | --- |
| Code unit | 8 bits | 16 bits |
| One Unicode scalar value | 1–4 bytes | 1–2 16-bit units |
| Byte-compatible with ASCII | Yes for U+0000–U+007F | No: every 16-bit unit takes 2 bytes |
| Byte order for code units | No endianness issue per 8-bit unit | Must specify BE or LE when stored as bytes |
| Surrogates | Never encoded individually | Uses surrogate pairs for U+10000–U+10FFFF |
| BOM | Allowed, but unnecessary for byte order | Helps identify byte order if unspecified |
| Storing Vietnamese text | Fully supported | Fully supported |
| Counting string elements | Distinguish bytes from code points/graphemes | Distinguish code units from code points/graphemes |

**Neither form is "more Unicode" than the other**: both UTF-8 and UTF-16 can represent all valid Unicode scalar values. Choice should depend on protocol, runtime environment, compatibility needs, and data characteristics.

## 12. Common Bugs and Troubleshooting

| Symptom | Common Cause | Diagnosis / Fix |
| --- | --- | --- |
| Vietnamese letters become "Ã…" or weird symbols | Decoding bytes under the wrong encoding | Inspect raw bytes and charset at every step |
| One emoji reports length 2 | API counts UTF-16 code units | Identify counting unit; use code-point/grapheme iteration APIs |
| Truncated string ends with � | Sliced mid-sequence in UTF-8 bytes and decoded with replacement | Slice at valid boundaries or operate on decoded text |
| Comparing identical-looking accented words returns "not equal" | NFC vs. NFD mismatch | Inspect code point sequences and normalize per policy |
| Opening file shows stray leading character | Unhandled BOM | Inspect leading bytes and BOM-handling rules |
| UTF-16 decoding failure | Wrong endianness or unpaired surrogate | Check byte format and surrogate pair validity |
| Duplicate username allowed in UI but rejected in system | Inconsistent normalization/collation policies | Establish consistent normalization and identifier matching rules |
| Invalid data silently disappears | Decoding with `ignore` mode | Use `strict` when integrity matters and log errors explicitly |

A short debugging workflow:

1. **Preserve original bytes** if possible; avoid repeated decode/re-encode cycles that destroy evidence.
2. **Identify the declared standard** or contract between the two systems.
3. **Print bytes in hex** and **print code points** after decoding to pinpoint discrepancies.
4. **Check length in the right unit**; never compare byte length against grapheme count.
5. **Test edge cases**: `A`, `Đ`, precomposed/decomposed `é`, `😀`, accented strings, and empty strings.
6. **Test end-to-end** across files, APIs, and databases; passing in a single encode function does not prove the whole pipeline is right.

## 13. Applied Exercises

### Exercise 1 — Identifying Data Layers

For the letter `A`, distinguish: (a) character A, (b) code point U+0041, (c) UTF-8 byte `41`, (d) UTF-16LE bytes `41 00`. Why are these four expressions not synonymous?

### Exercise 2 — Computing UTF-8 by Hand

Starting from code point U+00E9, use the template `110xxxxx 10xxxxxx` to verify the UTF-8 byte sequence is `C3 A9`. Then explain why ASCII byte `65` combined with `CC 81` can also represent a visible letter é.

### Exercise 3 — Computing a Surrogate Pair

Use the formulas in Section 5 to compute the UTF-16 encoding of U+1F600. Then write the UTF-16LE and UTF-16BE byte sequences. State what happens if an LE byte sequence is sent while the receiver reads it assuming BE.

### Exercise 4 — Counting Length for the Right Purpose

For the string `Aé😀`, determine:

- Number of code points.
- Number of UTF-8 bytes.
- Number of UTF-16 code units.
- Number of UTF-16LE bytes, without a BOM.

*Reference answer:* **3 code points, 7 UTF-8 bytes, 4 UTF-16 code units, and 8 UTF-16LE bytes**, respectively.

### Exercise 5 — Analyzing a Real-World Bug

One user enters `é` and another enters `e` + combining acute accent. Both strings look identical yet fail equality when compared code-point-by-code-point. Propose a consistent pipeline for storing and comparing names, and explain why blindly stripping all Vietnamese accents is undesirable.

### Exercise 6 — Choosing Error Handling

An uploaded file contains byte `FF` where the system expects UTF-8. How do results differ under `strict`, `replace`, or `ignore`? Which policy suits a byte inside an identifier whose integrity must be preserved?

### Exercise 7 — Designing End-to-End System Tests

A service accepts Vietnamese names over HTTP, stores them in a database, and returns them via an API. Propose at least five test cases covering encoding, combining marks, emoji, empty strings, and length limits. For each test, specify whether you are checking **bytes**, **code points**, **graphemes**, or **business rules**.

## 14. Key Takeaways

- **Unicode** defines code points and text-processing rules; **UTF-8** and **UTF-16** are two encodings turning those code points into code units and bytes.
- **UTF-8** uses 1–4 bytes per scalar value; **UTF-16** uses 1 or 2 16-bit code units. Astral emoji outside the BMP typically need 4 UTF-8 bytes or one UTF-16 surrogate pair.
- **Code points ≠ bytes ≠ code units ≠ user-perceived character clusters.** Always pick the right unit for counting, slicing, rendering, or enforcing length limits.
- Accented Vietnamese characters can have **different yet canonically equivalent code point sequences**. NFC/NFD help normalize; locale-specific comparison and identifier rules must be designed explicitly.
- When storing/exchanging data, sender and receiver must agree on encoding, byte order if using UTF-16, invalid-data policies, and integrity verification.
- Understanding bytes, code points, and Unicode prevents real bugs across operating systems, files, networks, databases, and string-processing code.

**Self-check question:** If a system enforces "maximum 20 characters" for a username, what extra questions must you ask about **counting unit**, **normalization**, **language**, **display behavior**, and **storage constraints** before writing the length validation function?
