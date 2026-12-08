# Distinguishing Bytes, Code Units, Unicode Code Points, and Perceived Characters

When asked "how long is the string `"😀"`?", the answer can be **4 bytes**, **2 UTF-16 code units**, **1 Unicode code point**, or **1 grapheme cluster**. There is no contradiction: each number measures a different layer of representation. For Vietnamese, an accented character can also be represented either by a single precomposed code point or by multiple combining code points, even though they look the same on screen.

This lesson belongs to the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. While studying structures such as arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, understanding **invariants, operations, and time/space costs** requires identifying the exact unit of the data. A "string element" can be a byte, code unit, code point, or grapheme cluster; choosing the wrong unit leads to corrupting Unicode on slicing, miscounting length, producing inconsistent hash keys, or misjudging complexity.

## 1. Four Layers to Keep Separate

Let us trace a string from meaning down to storage:

```text
User-perceived text
    │ segmented per Unicode rules
    ▼
Grapheme cluster
    │ consists of one or more
    ▼
Unicode code point (U+....)
    │ encoded into one or more
    ▼
Code unit (of UTF-8 / UTF-16 / UTF-32)
    │ stored as concrete bits/bytes
    ▼
Byte sequence in a file, buffer, or network packet
```

| Concept | What is the unit? | Example with `"😀"` | When to use |
| --- | --- | --- | --- |
| **Byte** | Typically 8 bits (*octet*) in modern text formats | UTF-8 needs **4 bytes**: `F0 9F 98 80` | File sizes, network transmission, buffers, byte limits |
| **Code unit** | Basic unit of **an encoding form**: 8-bit in UTF-8, 16-bit in UTF-16, 32-bit in UTF-32 | UTF-16 needs **2 code units**: `D83D DE00` | APIs storing/indexing in UTF-16 or UTF-8 |
| **Unicode code point** | A position in the Unicode codespace, written `U+...` | **1 code point**: `U+1F600` | Character-code analysis, normalization, Unicode transforms |
| **Grapheme cluster** | Group of one or more code points treated as one user-perceived text segmentation unit | **1 cluster** | Cursor movement, deleting a "character", UI length limits |

Do not equate a **grapheme cluster** with a **glyph**. A grapheme cluster is a string segmentation unit defined by Unicode rules; a glyph is the visual shape drawn by a text shaping engine and font. One cluster can produce multiple glyphs; multiple characters can also be rendered as a single ligature. Visual shape, width, and glyph count also depend on the font, language, and rendering engine.

### 1.1. Bytes and Bits

A bit has value `0` or `1`. Across common UTF formats, a byte is understood as **8 bits**; for example, `0x41` has binary representation `0100 0001`. **A byte is a storage unit and does not by itself specify a character** without knowing the encoding.

The bytes `C3 A9` decode to `é` under valid UTF-8; applying another encoding yields different text or an error. A "text" file is still fundamentally a byte sequence paired with a convention for interpreting it.

### 1.2. Unicode Code Point and Unicode Scalar Value

Unicode assigns numbers from `U+0000` to `U+10FFFF` to its code point space. Some code points are letters, digits, symbols, combining marks, or control characters; some are unassigned or reserved. **A code point is not necessarily a complete letter**, nor is it always a visible character.

Code points `U+D800` through `U+DFFF` are reserved for UTF-16 **surrogates**. They are not valid standalone **Unicode scalar values**. When speaking of a valid Unicode string at the scalar level, these surrogate code points are excluded.

### 1.3. Code Units Depend on the Encoding

A single code point may require **multiple code units**:

- **UTF-8:** each code unit is 8 bits (one byte); each Unicode scalar value uses **1 to 4 code units**.
- **UTF-16:** each code unit is 16 bits; code points from `U+0000` to `U+FFFF` (excluding surrogates) use **1 code unit**, while code points from `U+10000` to `U+10FFFF` use **2 code units** forming a *surrogate pair*.
- **UTF-32:** each code unit is 32 bits; one Unicode scalar value is represented by **1 code unit**.

UTF-8 and UTF-16 are **variable-length encodings** in terms of code units. UTF-32 has fixed-width code units but uses more bytes for text dominated by ASCII characters. They encode **the same Unicode code point space**, not three independent character sets.

## 2. Concrete Examples: Vietnamese Letters, Emoji, and Flags

Read the table below assuming **bytes are measured in UTF-8 without BOM** and **code units are measured in UTF-16**:

| Displayed string | Unicode code point sequence | UTF-8 bytes | UTF-16 code units | Code points | Grapheme clusters |
| --- | --- | ---: | ---: | ---: | ---: |
| `A` | `U+0041` | 1 | 1 | 1 | 1 |
| `ắ` (precomposed) | `U+1EAF` | 3 | 1 | 1 | 1 |
| `ắ` (a + breve + acute) | `U+0061 U+0306 U+0301` | 5 | 3 | 3 | 1 |
| `😀` | `U+1F600` | 4 | 2 | 1 | 1 |
| `🇻🇳` | `U+1F1FB U+1F1F3` | 8 | 4 | 2 | 1 |

The two ways of writing `ắ` in rows 2 and 3 can render identically. However, **their code point sequences and byte sequences differ**:

```text
NFC typically uses a precomposed code point:
"ắ"       U+1EAF                  UTF-8: E1 BA AF

Decomposed form:
"ắ"      U+0061 U+0306 U+0301    UTF-8: 61 CC 86 CC 81

Two sequences can look identical, yet their bytes are not equal.
```

Additional examples:

- **`"é"`** is `U+0065` plus `U+0301`: **2 code points**, typically **1 grapheme cluster**.
- **`"👨‍👩‍👧"`** consists of emojis and the joiner character `U+200D` (*Zero Width Joiner, ZWJ*); this string has **multiple code points** yet typically forms **1 emoji cluster** in environments that support the corresponding ligature/sequence.
- **`"🇻🇳"`** uses two *regional indicator* code points. Unicode segmentation rules group this pair into one grapheme cluster; whether it renders as a flag icon or another symbol depends on the display environment.
- **`"a"`** and **`"а"`** (the Cyrillic letter a in the second example) can look identical yet are **two different code points**. Visual similarity does not imply Unicode equality.

**Invariant to preserve:** never deduce byte count, code unit count, or code point count solely from the number of shapes a user sees on screen. You must identify the encoding and segmentation standard.

## 3. UTF-8: Variable-Length Byte Sequences

UTF-8 encodes Unicode scalar values into 1 to 4 bytes. The leading byte partially indicates the length of the encoded sequence; continuation bytes always have the bit pattern `10xxxxxx`.

| Code point range | UTF-8 bytes | Bit pattern overview |
| --- | ---: | --- |
| `U+0000..U+007F` | 1 | `0xxxxxxx` |
| `U+0080..U+07FF` | 2 | `110xxxxx 10xxxxxx` |
| `U+0800..U+FFFF`, excluding surrogates | 3 | `1110xxxx 10xxxxxx 10xxxxxx` |
| `U+10000..U+10FFFF` | 4 | `11110xxx 10xxxxxx 10xxxxxx 10xxxxxx` |

For example, `U+00E9` encodes to `C3 A9`, and `U+1F600` encodes to `F0 9F 98 80`.

### 3.1. Why Can't You Slice a UTF-8 String at an Arbitrary Byte?

Suppose the string `"A😀B"` in UTF-8 is:

```text
Logical char:   A          😀               B
UTF-8 bytes:    41 | F0 9F 98 80 |          42
Byte offset:     0    1  2  3  4             5
```

If you slice only the first two bytes `41 F0`, byte `F0` opens a four-byte sequence whose continuation bytes are missing: this is an **incomplete** UTF-8 sequence. A strict decoder raises an error; a lossy error-handling mode may replace the invalid sequence with the replacement character `U+FFFD` (often displayed as ``).

**Byte boundaries are not code point boundaries.** Even if you slice at a valid code point boundary, you can still slice **between code points belonging to the same grapheme cluster**, such as `a` and a combining mark. Thus, "valid UTF-8 slicing" and "slicing without breaking perceived characters" are two distinct requirements.

### 3.2. Byte Order and BOM

UTF-8 has a byte-level representation and therefore **has no endianness ambiguity** when interpreting its code units. Some UTF-8 files may start with a BOM `EF BB BF`, though a BOM is unnecessary for UTF-8. Byte counts in this lesson **exclude any BOM**.

For UTF-16/UTF-32 when serialized to bytes, the byte order (**little-endian** or **big-endian**) must be known or indicated by convention/BOM. For example, UTF-16 code unit `0x0041` becomes `41 00` in UTF-16LE, and `00 41` in UTF-16BE. **A code unit is a logical value; bytes are how that value is serialized.**

## 4. UTF-16: Code Points Outside the BMP Require Surrogate Pairs

The **Basic Multilingual Plane (BMP)** spans `U+0000..U+FFFF`; however, the surrogate range within it does not represent standalone scalar values. Code point `U+1F600` lies outside the BMP, so UTF-16 encodes it using two 16-bit units:

```text
U+1F600  ("😀")
    │
    ▼
UTF-16:  D83D DE00
          │    │
          │    └── low surrogate
          └─────── high surrogate
```

Ranges reserved for surrogate pairs:

- **High surrogate:** `U+D800..U+DBFF`.
- **Low surrogate:** `U+DC00..U+DFFF`.

A high surrogate not followed by a matching low surrogate (or an isolated low surrogate) is an **invalid UTF-16 code unit sequence** under the Unicode scalar model. Some string APIs can still store unpaired code units and return them when indexed; you must know when data is validated or converted.

For instance, JavaScript bases strings on UTF-16 code units: `"😀".length === 2`. Indexing `[0]` and `[1]` retrieves individual code units, **not the full code point**. Java's `String.length()` also counts UTF-16 code units, not grapheme clusters.

## 5. Grapheme Cluster: The Unit Closest to User Actions

Unicode defines **extended grapheme cluster** rules to determine text boundaries that many UI operations aim to respect. A cluster can include:

- A base letter plus one or more combining marks, such as `a` + breve + acute.
- A *regional indicator* pair representing a country flag code.
- An emoji with a skin-tone modifier.
- Multiple emojis joined via ZWJ to form a composite image.

In practice, a grapheme cluster is a **standardized engineering approximation** of "one user-perceived character." It does not always coincide with a letter, syllable, or glyph; Unicode rules may also be adjusted across standard versions and specific languages.

### 5.1. You Cannot Use `split("")` or Code Point Splitting to Split Perceived Characters

In JavaScript:

```javascript
const text = "a\u0306\u0301"; // a + breve + acute

console.log(text.length);           // 3 UTF-16 code units
console.log([...text].length);      // 3 code points
console.log(text.split("").length); // 3 code units

const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

console.log([...segmenter.segment(text)].length); // 1 grapheme cluster
```

`Intl.Segmenter` uses the JavaScript runtime's Unicode segmentation mechanism. For user-entered text, `slice`, `substring`, or `split("")` **do not automatically preserve** grapheme cluster boundaries.

Merely grouping characters with the "combining mark" property with the preceding character is **still insufficient**: regional indicator pairs and ZWJ emoji sequences involve much more intricate rules. Use a compliant Unicode segmentation library kept up to date with the standard version.

### 5.2. Grapheme Cluster Is Not Display Width

`"中"` often occupies two columns in many terminals, `"a"` typically occupies one column, and an emoji may occupy two columns or render depending on the font. All three can be **one grapheme cluster**. Terminal column alignment requires a **display width** estimation algorithm and policies for emojis/combining characters, not just counting clusters. Graphical UIs require measuring glyphs against the actual font, size, and text layout rules.

## 6. Counting Strings in Python and JavaScript

Two popular languages return different counts when asked for the length of the exact same string:

| Data | UTF-8 bytes | Python 3 `len(s)` | JavaScript `s.length` | Grapheme clusters |
| --- | ---: | ---: | ---: | ---: |
| `"A"` | 1 | 1 | 1 | 1 |
| `"ắ"` | 3 | 1 | 1 | 1 |
| `"ắ"` (`a\u0306\u0301`) | 5 | 3 | 3 | 1 |
| `"😀"` | 4 | 1 | 2 | 1 |
| `"🇻🇳"` | 8 | 2 | 4 | 1 |

Standard Python 3 `str` counts **code points** via `len(s)` (not grapheme clusters). JavaScript `String.length` counts **UTF-16 code units**. These values are properties of the string APIs; do not assume they equal byte counts on disk.

### 6.1. Python 3 Example

```python
import unicodedata

samples = {
    "ASCII": "A",
    "Vietnamese NFC": "ắ",
    "Vietnamese decomposed": "a\u0306\u0301",
    "emoji": "😀",
    "flag": "🇻🇳",
}

for label, text in samples.items():
    encoded = text.encode("utf-8")
    codepoints = [f"U+{ord(ch):04X}" for ch in text]
    print(label, {
        "utf8_bytes": len(encoded),
        "codepoints": len(text),
        "sequence": codepoints,
    })

composed = "ắ"
decomposed = "a\u0306\u0301"
assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
```

In Python 3, `len(s.encode("utf-8"))` returns the byte count of the **newly encoded UTF-8 output**, whereas `len(s)` returns the number of code points in `str`. Python **does not directly provide in its standard library** a convenient built-in function to count extended grapheme clusters equivalent to `Intl.Segmenter`; one can use a suitable Unicode segmentation library, such as an external package supporting `\X` expressions, after checking which standard version it supports.

Technical note: a Python `str` can contain an unpaired surrogate created through special paths; that form is **not a valid Unicode scalar string**, and default UTF-8 encoding typically raises `UnicodeEncodeError`. All examples in the table contain valid strings.

### 6.2. JavaScript Example

```javascript
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

function countUnits(s) {
  return {
    utf8Bytes: new TextEncoder().encode(s).length,
    utf16CodeUnits: s.length,
    codePoints: [...s].length,
    graphemes: [...segmenter.segment(s)].length
  };
}

console.log(countUnits("ắ"));
// { utf8Bytes: 3, utf16CodeUnits: 1, codePoints: 1, graphemes: 1 }

console.log(countUnits("a\u0306\u0301"));
// { utf8Bytes: 5, utf16CodeUnits: 3, codePoints: 3, graphemes: 1 }

console.log(countUnits("😀"));
// { utf8Bytes: 4, utf16CodeUnits: 2, codePoints: 1, graphemes: 1 }

console.log(countUnits("🇻🇳"));
// { utf8Bytes: 8, utf16CodeUnits: 4, codePoints: 2, graphemes: 1 }
```

Spread iteration `[...s]` uses JavaScript's string iterator, which typically pairs surrogates into a single element corresponding to **one code point**. It **does not group combining marks or ZWJ sequences** into grapheme clusters. `Intl.Segmenter` is available in modern JavaScript environments; older environments require checking support or using an equivalent library.

### 6.3. Wrongly Indexing an Emoji

```javascript
const face = "😀";
console.log(face.length);       // 2 UTF-16 code units
console.log(face.codePointAt(0).toString(16)); // "1f600"

const half = face.slice(0, 1);  // Only the high surrogate, not a valid emoji
console.log(half.length);      // 1
```

If the goal is to get the **first code point**, you can use `Array.from(face)[0]` or the string iterator. If the goal is to get the **first perceived character**, you must segment grapheme clusters; `Array.from()` can still split a multi-code-point cluster.

## 7. Unicode Normalization: Same Appearance, Different Code Sequences

Unicode supports **normalization forms** to handle canonically equivalent representations.

- **NFD:** decomposes into canonically equivalent components (*canonical decomposition*).
- **NFC:** decomposes and then recomposes where canonical precomposed forms exist, commonly used when storing or comparing ordinary text.
- **NFKD/NFKC:** adds **compatibility** transformations, which may erase formatting or symbol distinctions that remain meaningful to some applications.

Example:

```python
import unicodedata

a = "ắ"                # U+1EAF
b = "a\u0306\u0301"     # U+0061 U+0306 U+0301

print(a == b)          # False: different code point sequences
print(
    unicodedata.normalize("NFC", a)
    == unicodedata.normalize("NFC", b)
)                       # True: canonically equivalent
```

**NFC does not turn every visually similar letter into the same letter**, nor does it replace language-aware comparison. For instance, Latin `a` and Cyrillic `а` remain two distinct code points. Case-insensitive comparison, lexicographical sorting, and checking for "lookalike" characters are separate problems.

### 7.1. Why Normalization Matters for Hash Tables and Search Trees

Suppose a dictionary uses strings as keys:

```text
key 1 = "ắ"                 [U+1EAF]
key 2 = "a\u0306\u0301"       [U+0061 U+0306 U+0301]
```

If compared by raw code point or byte sequences, the two keys differ and can produce different hashes. If business requirements treat them as equivalent, you must apply a **consistent normalization rule before both insertion and lookup**:

```python
import unicodedata

def canonical_key(s: str) -> str:
    return unicodedata.normalize("NFC", s)

index = {}
index[canonical_key("ắ")] = "lesson"
assert index[canonical_key("a\u0306\u0301")] == "lesson"
```

**Key invariant:** every key in a hash table or search tree must be constructed and queried using the **same normalization and comparison function**. If a tree is ordered under one rule and searched under another, the ordering invariant breaks.

For caches, databases, or public IDs, you also need to decide whether the original display form must be preserved separately. Changing the normalization policy after data has been persisted may require reindexing and resolving keys that previously differed but now collide.

**Do not blindly apply NFKC or accent stripping to every field**: compatibility transforms and accent removal can merge strings that must remain distinct in a given domain. For usernames, identifiers, and security-sensitive data, design Unicode policies and confusable-character handling separately; normalization alone does not prevent homograph spoofing.

## 8. Operation Complexity Depends on the Chosen Unit

Notation:

- `B`: number of **bytes** of the string in UTF-8.
- `U`: number of **code units** in UTF-16.
- `P`: number of **valid Unicode scalar values / code points**.
- `G`: number of **extended grapheme clusters** under a given segmentation ruleset.

These quantities can differ; normally `G <= P`, `P <= U <= 2P` for valid UTF-16 scalar strings, and `P <= B <= 4P` for valid UTF-8. In a string with long chains of combining marks, `P` can be far larger than `G`.

### 8.1. Indexed Access

| Representation / operation | Typical cost | Assumptions |
| --- | --- | --- |
| Read the `i`-th byte in a contiguous byte array | `O(1)` | Valid byte index |
| Read the `i`-th UTF-16 code unit in a contiguous UTF-16 array | `O(1)` | Valid code unit index; may land inside a surrogate pair |
| Decode every UTF-8 code point sequentially | `O(B)` | Valid UTF-8 or clear error-handling rule |
| Find the `i`-th code point in UTF-8 given only a byte array | `O(B)` worst case | Must walk from the beginning; an auxiliary index can be built |
| Find the `i`-th code point in UTF-16 given only a code unit array | `O(U)` worst case | Must track surrogate pairs before the `i`-th point |
| Count/split grapheme clusters across the whole string | Typically `O(P)` time | Uses valid Unicode segmentation; do not assume `O(1)` per cluster |
| Fetch the `i`-th grapheme cluster without a cluster index | `O(P)` worst case | Must scan preceding boundaries |
| Fetch element using a prebuilt cluster offset table | `O(1)` to read the offset | Excludes cost of building and maintaining the offset table |

Reading successive code points from valid UTF-8/UTF-16 inspects a **constant-bounded number of code units**, so sequential iteration is efficient. Conversely, a single grapheme cluster can span **arbitrarily many** code points (e.g., a base letter followed by many combining marks); one cannot assume finding the next cluster boundary is always `O(1)` for all inputs.

Languages have **different internal representations**. For instance, modern Python 3 uses a `str` representation that lets `s[i]` and `len(s)` run in `O(1)` over code points in common implementations; JavaScript indexes `s[i]` by UTF-16 code unit. The table above describes costs for **raw encoded array representations**, not claiming every language stores strings identically.

### 8.2. Trading Memory for Time with an Auxiliary Index

If an application repeatedly needs the "`i`-th perceived character" in a large text, it can do one pass to build an `offsets` array recording the **starting byte position of each grapheme cluster**:

```text
UTF-8 string:    A | 😀       | B
Byte offsets:    0   1          5   6
                 └──────────────┘
           cluster boundaries: [0, 1, 5, 6]
```

Looking up an element via an existing offset is faster, at the cost of `O(B)` decoding/segmentation time to build the index and `O(G)` storage for boundaries. **Inserting or deleting before a position** shifts subsequent byte offsets, so the index must be updated or rebuilt. Depending on the data structure, updating a plain offset array can cost `O(G)`.

If text is frequently edited in the middle, structures like **ropes, piece tables, or gap buffers** can reduce byte movement compared to copying the entire string on every edit. Regardless of the structure chosen, **Unicode boundary invariants** and API-appropriate index mappings must be maintained.

### 8.3. Payload Memory Differs from String Object Memory

UTF-8 requires 1 to 4 bytes per Unicode scalar; UTF-16 requires 2 to 4 bytes; UTF-32 uses 4 bytes per scalar. That is the **encoded payload** size, excluding object headers, capacity, metadata, BOM, alignment, pointers, or allocator overhead.

Therefore, you cannot assume `len(s) * 2` is always the exact RAM consumed by a JavaScript string, or that `len(s) * 4` is always the memory cost of a Python `str`. Runtimes may use compact representations, ASCII optimizations, external string storage, or data sharing.

## 9. API Design: Explicitly Specify "Length" and "Position"

When an API returns `length`, `offset`, or `index` without stating the unit, callers are very likely to misuse it.

| Requirement | Unit to consider | Why |
| --- | --- | --- |
| Packet/file size limit, network buffer | **Bytes** in wire encoding | Infrastructure enforces physical byte limits |
| Indices of JavaScript `String` or Java `String` | **UTF-16 code units** when calling platform APIs | Matches the API's own `length`/index definition |
| Iterating Unicode symbols or validating scalars | **Code points / Unicode scalar values** | Avoids splitting surrogate pairs |
| Cursor movement by one character, Backspace, character selection | **Grapheme clusters** | Avoids leaving stray combining marks or half an emoji |
| Displaying exact `N` terminal columns | **Display width** per terminal/font | One grapheme does not necessarily occupy one column |
| Sorting names by language | Locale-appropriate **Collation** | Dictionary order differs from byte/code point order |
| Text lookup keys | **Consistent normalization and comparison policy** | Prevents equivalent keys from being treated as distinct |

For instance, if a form allows "at most 20 user-visible characters", enforcing the limit with JavaScript's `String.length` counts a non-BMP emoji as two, and still mishandles combining marks. Counting grapheme clusters aligns much better with the intent. However, **you should also enforce reasonable byte/code-point bounds** to guard against a single grapheme cluster stuffed with huge numbers of combining marks or excessively large payloads.

### 9.1. Avoid Slicing Directly at a Byte Limit

Suppose a channel allows only `10` UTF-8 bytes. You must not simply encode and take `bytes[:10]` assuming the result is valid text: the 10th byte may fall in the middle of a multi-byte UTF-8 sequence.

A safer approach is to **iterate by code point or grapheme cluster**, encode incrementally, and stop **before** adding the next unit would exceed the byte limit. If display requirements forbid splitting a cluster, stop at grapheme cluster boundaries. When handling binary protocols with independent byte framing, preserve the framing intact and decode text payloads only once all bytes have arrived.

### 9.2. Malformed Data and Decoding Policies

An invalid byte sequence in UTF-8 is not a "strange Unicode character." A decoder can:

1. **Raise an error** and reject the data.
2. **Replace** the invalid part with `U+FFFD`.
3. Use a **special byte-preserving scheme** tailored for a specific application if round-tripping invalid bytes is required.

Do not silently switch between policies across different stages of a pipeline; having one component reject errors while another silently replaces them causes discrepancies in validation, storage, or data synchronization.

## 10. Applications in Data Structures

### 10.1. Arrays and Linked Lists

A byte array provides `O(1)` indexed byte access, yet the `i`-th byte is not the `i`-th character. A linked list could store one node per code point or per cluster; inserting/deleting a node given a reference can be fast, yet finding the `i`-th node still requires traversing the list. **Choosing the element unit directly affects invariants and performance.**

### 10.2. Stacks and Queues

An undo stack in a text editor can record **edit operations** rather than treating every single byte as an operation. If a UI Backspace deletes one grapheme cluster, undo metadata needs to restore the cluster's full code point sequence. A queue receiving byte chunks from a network must handle a UTF-8 code point split across **multiple packets**: a streaming decoder must retain state for incomplete byte sequences.

### 10.3. Hash Tables and Trees

Hash maps typically compare strings using the language's equality rules or an application-chosen rule. **Two visually identical strings** can have different code point sequences; if the application treats them as the same key, normalize consistently. In ordered search trees, maintain the **same comparator** for insertion, search, and deletion. UTF-8 byte order, code point order, and Vietnamese dictionary order are three distinct orderings.

### 10.4. Tries and Lexical Graphs

A trie can branch on **bytes**, **code points**, or **grapheme clusters** along each edge:

- **UTF-8 byte trie:** small edge alphabet, suitable for byte-level operations; the path for one symbol may span multiple edges.
- **Code point trie:** each edge carries one code point; more intuitive for Unicode, though combining marks form separate edges.
- **Grapheme cluster trie:** closer to display units, but requires Unicode segmentation and may incur edge-label storage/comparison overhead.

A byte-based trie can still look up UTF-8 keys accurately **if all keys are encoded and normalized consistently**. Across all three approaches, lookup complexity depends on the **number of units traversed** and the cost of finding an outgoing edge at each node; stating "`O(L)`" is only meaningful once `L` is defined in bytes, code points, or grapheme clusters.

## 11. Common Misconceptions

1. **"One character is always one byte."** False. UTF-8 uses 1–4 bytes per Unicode scalar, and a grapheme cluster may span multiple scalars.
2. **"Unicode is UTF-8."** False. Unicode defines the character space and processing rules; UTF-8 is one encoding of Unicode.
3. **"One code point is always one grapheme cluster."** False. Combining marks, flag pairs, and ZWJ emojis can form multi-code-point clusters.
4. **"JavaScript `length` is the number of visible characters."** False. It counts UTF-16 code units; `"😀".length` is 2.
5. **"Python `len(s)` is the number of grapheme clusters."** False. For standard Python 3 `str`, it counts code points; `"a\u0306\u0301"` has `len` 3 yet is a single cluster.
6. **"JavaScript's `Array.from(s)` splits every user-perceived character."** False. It iterates by code point, not by grapheme cluster.
7. **"Slicing on a valid UTF-8 boundary guarantees cutting a whole character."** False. You can still cut between a base code point and its combining mark.
8. **"NFC resolves all visually identical character differences."** False. It handles canonical equivalence, not homoglyphs, collation, or domain semantics.
9. **"One grapheme cluster is always one column wide."** False. Display width and shaping are separate problems.
10. **"UTF-16 uses exactly two bytes per character."** False. Many code points outside the BMP require **two** code units, equating to **four payload bytes**.

## 12. Practice Exercises with Hints

**Exercise 1.** For `"A😀B"`, calculate the number of UTF-8 bytes, UTF-16 code units, code points, and grapheme clusters.

*Hint:* `A` and `B` each have 1 UTF-8 byte, 1 code unit, 1 code point, 1 grapheme; `😀` has 4 bytes, 2 code units, 1 code point, 1 grapheme. Total is **6 bytes, 4 UTF-16 code units, 3 code points, and 3 grapheme clusters**.

**Exercise 2.** Why can `"ắ"` and `"a\u0306\u0301"` render identically yet compare unequal directly in Python or JavaScript?

*Hint:* The first string is one precomposed code point, while the second consists of three code points; the difference lies in the code point sequence. Converting both to NFC yields the same string in this case.

**Exercise 3.** A JavaScript app slices `"🇻🇳"` using `slice(0, 2)`. Does the result contain the full flag?

*Hint:* The flag consists of two regional indicators, each using two UTF-16 code units; `slice(0, 2)` takes only the first code point, failing to preserve the complete grapheme cluster.

**Exercise 4.** An input field limits input to "20 characters" while requiring storage within 60 UTF-8 bytes. Should you check this with a single `length`?

*Hint:* No. Specify whether the 20 units are grapheme clusters or code points, and separately check **the byte count after UTF-8 encoding**. If truncation is needed, truncate at grapheme boundaries and check the byte limit afterward.

**Exercise 5.** A trie indexes names using code point edges; the same Vietnamese word is entered sometimes in NFC and sometimes decomposed. Why might two distinct paths be created?

*Hint:* Different code point sequences lead to different edges. If the application treats them as the same word, normalize under the same rule before every insertion and lookup.

**Exercise 6.** A program repeatedly needs the 10,000th grapheme cluster from a long UTF-8 string. Compare scanning from the start every time versus storing a boundary offset array.

*Hint:* Without an index, each access must segment from the beginning of the string (potentially `O(P)`). Using offsets makes accessing known positions faster, trading off index build/update time and extra memory.

## 13. Key Takeaways

- **Byte** answers "how many 8-bit units does the encoded data occupy?"; size depends on the encoding.
- **Code unit** is the unit of a specific encoding form: 8-bit for UTF-8, 16-bit for UTF-16, 32-bit for UTF-32.
- **Unicode code point** is a `U+...` position in the Unicode codespace; a single code point is not necessarily a visible character.
- **Grapheme cluster** is the segmentation unit closest to user actions; it can contain multiple code points and is not synonymous with display width or glyph.
- **Python 3 `len(str)`** typically counts code points; **JavaScript `String.length`** counts UTF-16 code units.
- **String structure complexity and invariants** are only unambiguous when the index unit, encoding policy, slice boundaries, and normalization rules are stated.

Whenever processing text, always ask: **am I counting or slicing bytes, code units, code points, or grapheme clusters?** Answering this question right at API design time keeps operations across arrays, hash tables, tries, and string structures Unicode-safe, consistent, and accurately costed in time and memory.
