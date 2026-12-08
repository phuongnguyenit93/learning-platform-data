# String Length and Character Access Depend on Encoding

How many characters are in the displayed string **“Việt 🇻🇳”**? The answer depends on whether “character” means a **byte**, a **code unit**, a **Unicode code point**, or a **grapheme cluster**. Miscounting can corrupt text on slicing, place an editing cursor at the wrong position, enforce inaccurate length limits, or distort algorithm complexity analysis.

This lesson belongs to the **Strings and Bit Sequences** chapter of the Data Structures module. When building arrays, hash tables, tries, text buffers, and string-keyed structures, we must know **how data is represented in memory** before claiming that accessing the `i`-th element takes O(1) or O(n).

After this lesson, you will be able to:

- Distinguish **bytes**, **code units**, **Unicode code points**, and **grapheme clusters**.
- Explain how UTF-8, UTF-16, and UTF-32 affect storage length, counting, and character access.
- Analyze the cost of `len`, indexing, slicing, encoding/decoding, and converting to an index array.
- Avoid slicing a string in the middle of a multi-byte/multi-unit encoded character.
- Recognize risks in comparing, searching, hashing, paginating, or capping lengths of Unicode text.
- Distinguish a **logical bit sequence** from a text representation consisting of `'0'` and `'1'` characters.

## 1. Four Levels of “Length” for the Same String

To understand strings, first identify the unit being counted.

| Level | What is the unit? | Question answered |
|---|---|---|
| **Byte** | An 8-bit group | How many bytes does the data occupy after encoding? |
| **Code unit** | One unit of the encoding format: 8 bits in UTF-8, 16 bits in UTF-16, 32 bits in UTF-32 | How many units are in the encoded buffer? |
| **Code point** | A Unicode value such as U+0061, U+00E9, U+1F600 | How many Unicode code points are in the string? |
| **Extended grapheme cluster** | A group of code points typically perceived by a user as one character | How many character units are there for editing/display under segmentation rules? |

**One code point** does not always correspond to **one letter seen by the user**. For example, the letter **é** can be represented as a single code point U+00E9 or as two code points: U+0065 (e) plus U+0301 (combining acute accent). Both forms can look nearly identical visually yet differ in code point count and byte count.

Similarly, the **😀** emoji is one code point U+1F600, yet requires **4 UTF-8 bytes** or **2 UTF-16 code units**. The flag **🇻🇳** is composed of **2 regional indicator code points** and typically renders as **1 grapheme cluster** under grapheme segmentation rules.

### Concrete Counting Table

Here are the results when interpreting strings as valid Unicode, UTF-8, UTF-16, and standard grapheme segmentation:

| Displayed string | Code point representation | UTF-8 bytes | UTF-16 code units | Code points | Grapheme clusters |
|---|---|---:|---:|---:|---:|
| `A` | U+0041 | 1 | 1 | 1 | 1 |
| `é` (*precomposed*) | U+00E9 | 2 | 1 | 1 | 1 |
| `e\u0301` (e + combining accent) | U+0065 U+0301 | 3 | 2 | 2 | 1 |
| `😀` | U+1F600 | 4 | 2 | 1 | 1 |
| `🇻🇳` | U+1F1FB U+1F1F3 | 8 | 4 | 2 | 1 |
| `ắ` (precomposed) | U+1EAF | 3 | 1 | 1 | 1 |
| `a\u0306\u0301` (a + breve + acute) | U+0061 U+0306 U+0301 | 5 | 3 | 3 | 1 |

In the table, `e\u0301` and `a\u0306\u0301` use *escape* syntax to make the code points explicit. When rendered as strings, combining marks are typically drawn onto the preceding character. Grapheme cluster counts follow common standard Unicode rules; **actual visual output** can also be influenced by fonts, text shapers, and environments.

**Key takeaway:** there is no single "string length" number valid for every need. The length used for network transmission, code point lookup, caret placement, and display cell limits may all differ.

## 2. Unicode Is a Code Point Set; UTF Is an Encoding

**Unicode** assigns code point values to characters and many other text elements. **UTF-8, UTF-16, and UTF-32** are ways to **represent code points as code units** for storage in memory or transmission over a wire. A Unicode code point is not by default equal to one byte.

| Encoding | Size of one code unit | Code units per valid Unicode code point | Access consequence |
|---|---:|---:|---|
| **UTF-8** | 8 bits = 1 byte | 1–4 | Byte position `i` is not necessarily the start of the `i`-th code point. |
| **UTF-16** | 16 bits = 2 bytes | 1 or 2 | Code unit position `i` may be half of a surrogate pair. |
| **UTF-32** | 32 bits = 4 bytes | 1 | The `i`-th code point can be accessed directly in a fixed-width code unit array. |

**UTF-8** preserves ASCII compatibility: ASCII characters U+0000 through U+007F use exactly one byte with the same numeric value. Characters outside ASCII use multiple bytes. Example:

```text
String: "A😀"
Code points:   U+0041           U+1F600
UTF-8 (hex):   41               F0 9F 98 80
               |                |-----------|
             1 byte               4 bytes

Total: 2 code points, 5 UTF-8 bytes.
```

In valid UTF-8, a leading byte of a code point is distinguishable from a **continuation byte**. Thus, a decoder can sequentially locate code point boundaries. However, given only a code point index `i`, we usually must scan from the beginning or use an **auxiliary index table** to locate the corresponding byte offset.

**UTF-16** uses one code unit for many code points in the BMP (*Basic Multilingual Plane*, excluding surrogate values). Code points outside the BMP, such as emoji 😀, use a **surrogate pair** of two code units. Consequently, UTF-16 code unit count can exceed code point count.

**UTF-32** uses one code unit per code point, convenient for code-point access yet often consuming more bytes for mostly ASCII text. Even UTF-32 does **not** make accessing the `i`-th grapheme O(1) without prior information on cluster boundaries.

### Representation Layers Diagram

```mermaid
flowchart TD
    A["User-perceived text"] --> B["Grapheme clusters"]
    B --> C["Unicode code point sequence"]
    C --> D["UTF-8: 1–4 bytes / code point"]
    C --> E["UTF-16: 1–2 16-bit units / code point"]
    C --> F["UTF-32: 1 32-bit unit / code point"]
```

The diagram depicts conceptual layers. In practice, grapheme segmentation is determined from the **decoded code point sequence** according to Unicode rules; a single grapheme can contain multiple code points, including combining marks and emoji sequences joined by ZWJ.

## 3. Length in Python and JavaScript Measures Different Units

Two languages can return different numbers for the exact same text because their string APIs count different units.

### Python: `len(str)` Counts Code Points

```python
samples = ["A", "é", "e\u0301", "😀", "🇻🇳", "ắ", "a\u0306\u0301"]

for s in samples:
    print(repr(s), len(s), len(s.encode("utf-8")))

assert len("é") == 1
assert len("e\u0301") == 2
assert len("😀") == 1
assert len("🇻🇳") == 2
assert len("😀".encode("utf-8")) == 4
assert len("🇻🇳".encode("utf-8")) == 8
```

In Python 3, `str` is a Unicode string; `len(s)` gives the number of **code points**, not bytes and not graphemes. In common implementations like CPython, `str` objects cache length and support indexed code-point access in O(1). This is a property of a **runtime-managed string representation**, not an indication that one can index the `i`-th code point from a **raw UTF-8 buffer** in O(1).

`bytes`, on the other hand, counts bytes:

```python
raw = "A😀".encode("utf-8")
assert raw == b"A\xf0\x9f\x98\x80"
assert len(raw) == 5
assert raw[1] == 0xF0          # First byte of the emoji, not the "emoji character".
```

### JavaScript: `String.length` Counts UTF-16 Code Units

```javascript
const s = "A😀";

console.log(s.length);            // 3 UTF-16 code units: A is 1, 😀 is 2.
console.log(s[0]);                 // "A"
console.log(s[1]);                 // First half of the surrogate pair.
console.log(s.codePointAt(1));     // 0x1F600

console.log([...s].length);       // 2 code points (not 2 graphemes).
console.log("🇻🇳".length);          // 4 UTF-16 code units.
console.log([..."🇻🇳"].length);     // 2 code points.
```

In JavaScript, `s[i]` indexes by **code unit** rather than code point; `codePointAt(i)` accepts a **code unit position** and can combine a surrogate pair starting there. Iterating with `for...of` or `[...s]` steps by code point, yet still splits **grapheme clusters** made of multiple code points.

**Application consequence:** if a Python backend enforces `len(name) <= 20` while a web UI checks `name.length <= 20`, the two sides may disagree when emojis or non-BMP characters appear. Define the limit unit in the API contract and use the matching measurement on both sides.

## 4. Counting "User-Perceived Characters" Requires Grapheme Segmentation

An **extended grapheme cluster** approximates a typical text-editing unit: a letter with combining marks, an emoji with a variation selector, or certain multi-code-point emoji sequences. Unicode segmentation rules are specified in **Unicode Standard Annex #29 (UAX #29)**.

Examples:

- Precomposed `"é"`: 1 code point, 1 grapheme.
- `"e\u0301"`: 2 code points, typically 1 grapheme.
- `"🇻🇳"`: 2 code points, typically 1 grapheme.
- `"👩‍💻"`: 3 code points (woman, ZWJ, laptop), typically 1 grapheme.

You cannot count graphemes by **merely skipping combining marks**: the rules must also handle ZWJ, regional indicators, variation selectors, and many other cases.

In JavaScript environments supporting `Intl.Segmenter`:

```javascript
const text = "e\u0301🇻🇳👩‍💻";
const segmenter = new Intl.Segmenter("vi", {
  granularity: "grapheme"
});

const parts = [...segmenter.segment(text)].map(item => item.segment);

console.log(parts);          // ["é", "🇻🇳", "👩‍💻"] (rendering may vary by font).
console.log(parts.length);   // 3 grapheme clusters.
console.log([...text].length); // 7 code points (2 + 2 + 3).
```

`Intl.Segmenter` provides segmentation based on the runtime's Unicode data. Cluster counts can be affected by the **Unicode rule version**; do not assume one grapheme always has an exact width of one cell on screen. Visual dimensions depend on fonts, text shaping, double-width characters, line wrapping, and terminal environments.

In the **Python standard library**, there is no built-in `len_graphemes()` equivalent to `len()`. Applications needing true graphemes should use a compliant Unicode segmentation library instead of rolling a naive loop.

## 5. Random Access: O(1) or O(n) Depends on What Is Indexed

Suppose we want the "`i`-th character." First ask whether `i` is a **byte index**, **code unit index**, **code point index**, or **grapheme index**.

| Data / operation | Typical cost | Condition |
|---|---|---|
| Read `i`-th byte in a contiguous byte buffer | **O(1)** | `i` is a valid byte index. |
| Read `i`-th code unit in a UTF-16 buffer | **O(1)** | `i` is an index of a 16-bit unit, not necessarily a complete character. |
| Read `i`-th code point in a contiguous UTF-32 array | **O(1)** | Each code point resides in a fixed-size slot. |
| Find `i`-th code point in raw UTF-8 without an index | **O(B)** worst case | Must scan encoding boundaries from the start; `B` is byte count. |
| Find `i`-th code point in raw UTF-16 without an index | **O(U)** worst case | Must account for surrogate pairs; `U` is code unit count. |
| `s[i]` on CPython `str` | **O(1)** | Runtime manages strings in a representation allowing direct code-point access. |
| Get `i`-th grapheme without precomputed boundaries | Typically **O(P)** to scan from start in worst case | `P` is code point count; requires segmentation rules. |
| Get `i`-th element from a prebuilt grapheme array | **O(1)** to read slot | Segmentation and array creation costs were already paid upfront. |

Once you have a **valid byte offset for the start of a UTF-8 code point**, decoding **the next code point** reads at most 4 bytes, which is O(1) in the standard model. What costs O(B) is finding the offset of the **`i`-th code point from the start** without stored intermediate positions.

The table describes specific representation and operation models. A `String` class may maintain a **cached length** or an **offset table**; counting or access APIs can then outperform scanning from scratch at the cost of memory to maintain metadata.

### Structure Choice for Character-Based Access

If a system repeatedly accesses arbitrary code points from UTF-8 data, one strategy is to build an offset table:

```python
def utf8_codepoint_offsets(text: str) -> tuple[bytes, list[int]]:
    encoded = text.encode("utf-8")
    offsets = []
    current = 0

    for ch in text:                       # Iterate by code point.
        offsets.append(current)
        current += len(ch.encode("utf-8"))

    assert current == len(encoded)
    return encoded, offsets


raw, starts = utf8_codepoint_offsets("A😀é")

assert starts == [0, 1, 5]
assert raw[starts[1]:starts[2]].decode("utf-8") == "😀"
```

**Trade-off:** building the table takes O(B) time in total input bytes under the encoding model and requires **O(P) memory** for `P` offsets. Once built, reading the **byte offset** of the `i`-th code point is O(1), and decoding one valid UTF-8 code point from that offset is O(1) because it spans at most 4 bytes.

The example code re-encodes each `ch` to determine its length for clarity on normal Unicode data. In a high-performance pipeline, the table can be constructed during a single validation scan over a UTF-8 buffer, avoiding re-encoding from string objects.

If grapheme access is needed, a code-point offset table is **not sufficient**. You need a **grapheme boundary** table produced by a standard segmentation algorithm.

## 6. Slicing on Valid Boundaries: One Misplaced Cut Can Corrupt Data

Consider emoji 😀, whose UTF-8 bytes are `F0 9F 98 80`. Slicing at byte 1 yields an **incomplete code point** byte sequence that cannot decode as valid UTF-8.

```python
emoji = "😀"
data = emoji.encode("utf-8")

assert len(data) == 4
assert data == b"\xf0\x9f\x98\x80"

try:
    data[:1].decode("utf-8")
except UnicodeDecodeError:
    print("Sliced in the middle of a UTF-8 code point")
```

When working with streamed encoded data, a single network read can end mid-code-point. An **incremental decoder** must buffer incomplete trailing bytes until more data arrives. Do not naively decode each network packet independently and concatenate the strings.

Even when slicing **on valid code point boundaries**, you can still break a **grapheme**. Example:

```python
s = "e\u0301"          # e + combining acute accent
left = s[:1]         # Keeps only e.
right = s[1:]        # Keeps only the combining mark.

assert left == "e"
assert len(right) == 1
assert left + right == s
```

Both slices are valid at the code point level, yet when displayed separately, `right` becomes a standalone mark or renders abnormally. If the user's action is **delete one visible character**, an algorithm merely doing `s[:-1]` on this string strips the accent and leaves `e`, which may violate user expectations. Backspace should operate on grapheme clusters to match how users edit text.

### Slicing and Concatenation Complexity

- A slice **copying** `k` code points typically requires **O(k) time and O(k) result memory** under an appropriate representation; Python `str` creates a new immutable string for normal slices.
- A **view** pointing into an underlying encoded region may allocate only small metadata, yet must guarantee **valid boundaries**, buffer lifetime, and mutability safety.
- Repeatedly concatenating immutable strings in a loop can produce many intermediate copies; in a model where **each concatenation copies the entire prefix**, appending `n` small pieces sequentially copies O(n²) total characters. In Python, `"".join(parts)` is idiomatic for assembling once according to total output length; allocation optimizations may vary across runtimes.

A *rope* or *piece table* representation can reduce insertion/deletion costs on large text by retaining chunks, while adding complexity around **encoding boundaries**, indexing, and translating UI positions to structural offsets.

## 7. Unicode Normalization: Identical Appearance Does Not Guarantee String Equality

Some strings have **canonically equivalent representations** despite different code point sequences. The letter `ắ` can be U+1EAF or `a` + U+0306 + U+0301. Comparing code point by code point or byte by byte without normalization treats them as unequal despite identical appearance.

```python
import unicodedata

precomposed = "ắ"               # U+1EAF
decomposed = "a\u0306\u0301"      # a + breve + acute

assert precomposed != decomposed
assert len(precomposed) == 1
assert len(decomposed) == 3

assert unicodedata.normalize("NFC", decomposed) == precomposed
assert unicodedata.normalize("NFD", precomposed) == decomposed
```

Two common forms:

- **NFC:** normalizes to precomposed forms wherever available.
- **NFD:** splits by *canonical decomposition*.

Normalization can **change code point counts, byte counts, or offsets**, even though the text under canonical equivalence is unchanged. Therefore, if offsets are persisted in a database or editor, do not re-normalize the text and reuse old offsets without remapping them.

**Do not equate normalization with case-insensitive comparison.** If case-insensitive lookup is required, also define *case folding* or locale-specific rules. And neither NFC nor casefold **replaces** language-specific sorting rules (*collation*).

### Impact on Hash Maps, Sets, and Tries

- For a **Map/Set** using strings as keys, `"ắ"` and `"a\u0306\u0301"` are two distinct keys under plain code point comparison without normalization. Normalize **consistently** prior to both insertion and lookup if domain rules consider them equivalent.
- Computing a string's hash from its contents generally inspects its data units; do not assume hashing a long string is O(1) on first computation. Some runtimes cache hashes or store metadata, making subsequent lookup costs implementation-dependent.
- In a **trie**, path depth depends on the **edge unit**: byte, code unit, or code point. A UTF-8 byte trie may take more than 5 edges for a 5-code-point string. To operate by grapheme, segment upfront or support composite edge units.
- When enforcing a maximum key limit in **storage bytes**, check after encoding; when enforcing a limit in **visible characters**, use an appropriate grapheme measurement. Those two constraints serve two distinct needs.

## 8. Complexity: Measure Against the Right Input Quantities

Let:

- `B` be the number of **bytes** in the UTF-8 representation.
- `U` be the number of **UTF-16 code units**.
- `P` be the number of **Unicode code points**.
- `G` be the number of **grapheme clusters**.

For valid Unicode text in UTF-8, \(P \le B \le 4P\). In UTF-16, \(P \le U \le 2P\). These inequalities relate unit counts only; they do not dictate whether an API pre-stores length.

| Task | Appropriate analysis | Notes |
|---|---|---|
| Read cached byte buffer length `size` | O(1) | `size` is metadata, not an automatic code point count. |
| Scan valid UTF-8 to count code points | O(B) | Every byte must be examined per decoding rules unless precomputed. |
| Decode entire UTF-8 string | O(B) | Produces output sized by code point count; output memory depends on representation. |
| Encode code point sequence to UTF-8 | O(P + B) | Scans input and emits B bytes; constant factors may simplify. |
| Find `i`-th code point in UTF-8 buffer from start | O(B) worst case | A code point index is not automatically a byte offset. |
| Access `i`-th code unit from a UTF-16 array | O(1) | May not be a complete code point or grapheme. |
| Count/iterate graphemes with segmentation algorithm | Typically linear in code points scanned | Depends on Unicode rules and API; not O(1) unless boundaries are cached. |
| Build an array of `P` code point offsets | O(B) time, O(P) extra space | Subsequent lookup of the `i`-th offset is O(1). |
| Compare two strings in code point order | O(min(P₁,P₂)) worst case before per-unit cost | May terminate early on first mismatch. |
| Copy a buffer containing B bytes | Θ(B) time and Θ(B) output bytes | Not merely copying a reference. |

**Beware of claiming `len` is O(1):** For CPython `str`, `len(s)` is O(1) because code point length is pre-stored; for a custom UTF-8 buffer lacking metadata, counting code points can take O(B). Thus, saying "string length is always O(1)" omits the representation condition.

### Memory: UTF-8, UTF-16, and UTF-32 Trade-offs

For the same `P` code points:

- UTF-8 needs `P` to `4P` bytes to encode valid code points. ASCII text is most compact.
- UTF-16 needs `2P` to `4P` bytes, excluding metadata and byte-order conventions if serialized as a byte stream.
- UTF-32 needs `4P` bytes, excluding metadata.

These figures measure **theoretical encoded payload cost**. `str`, `String`, `bytes`, or character-list objects also carry metadata, spare capacity, references, and internal optimizations. Do not conclude that every Python `str` stores a UTF-8 buffer or that every JavaScript engine stores two bytes for every code unit.

## 9. A Bit Sequence Is Not a String of `'0'` and `'1'` Characters

In this chapter, avoid confusing a **bit sequence** with a **text string representing bits**.

For example, the logical bit sequence `101101` has 6 bits. Written as an ASCII/UTF-8 text string `"101101"`, it requires **6 bytes = 48 bits** for character data alone (excluding metadata). Using **bit packing**, 6 bits fit inside **1 byte**, with 2 unused bits.

| Representation | Stored data | Cost to store 6 logical bits |
|---|---|---|
| ASCII/UTF-8 string `"101101"` | 6 characters, one byte each | 6 data bytes |
| Packed byte | 6 bits within one byte | 1 data byte, plus length convention |
| Runtime array of booleans | 6 logical values | Depends on array/runtime type; do not assume 6 bits |

With a byte buffer and the convention that **bit 0 is the least significant bit of the first byte**, we can access the `i`-th bit using division and modulo:

```python
def get_bit(data: bytearray, index: int) -> int:
    if not 0 <= index < len(data) * 8:
        raise IndexError("bit index out of range")
    byte_index, bit_index = divmod(index, 8)
    return (data[byte_index] >> bit_index) & 1


def set_bit(data: bytearray, index: int) -> None:
    if not 0 <= index < len(data) * 8:
        raise IndexError("bit index out of range")
    byte_index, bit_index = divmod(index, 8)
    data[byte_index] |= 1 << bit_index


packed = bytearray(2)
set_bit(packed, 0)
set_bit(packed, 9)

assert get_bit(packed, 0) == 1
assert get_bit(packed, 1) == 0
assert get_bit(packed, 9) == 1
assert packed == bytearray([0b00000001, 0b00000010])
```

When `data` is a `bytearray`, indexing a byte, shifting, and masking for a fixed bit width takes **O(1)** time and O(1) auxiliary space under the unit-cost model. You must also store **logical bit length** when the valid bit count is not a multiple of 8, because the buffer itself cannot distinguish padding bits from data.

Bit packing is useful for **bitsets**, marker filters, visited state tracking, or bit-packed graph adjacency matrices. For a `V × V` adjacency matrix, using a bitset cuts bytes relative to a byte-per-entry boolean array, though asymptotically memory remains **Θ(V²) bits**, and operation costs depend on bitset/index design. This illustrates a **memory representation** trade-off in data structures.

## 10. Choosing the Right Measurement for Requirements

| Need | What to measure / store? | Common mistake |
|---|---|---|
| Network packet size or byte column limits | **Encoded byte count** per protocol, typically UTF-8 | Using code point count to estimate byte size. |
| Indexing into a compressed/packed byte array | **Byte offset** | Treating the `i`-th byte as the `i`-th character. |
| Analyzing algorithms over code points | **Code point count `P`** or actual scanned unit | Using JavaScript `String.length` thinking it counts code points. |
| Backspace/caret behavior in Unicode text | **Grapheme clusters** and editor-managed positions | Deleting one code unit and leaving half a surrogate pair. |
| Comparing canonically equivalent Unicode names/keys | **Well-defined normalization rule** | Comparing raw bytes while forgetting NFC/NFD. |
| Trie branching by character unit | Specify whether edges hold **bytes, code units, or code points** | Stating depth as number of "characters" without naming the unit. |
| Bitset for millions of boolean flags | **Logical bit count** and byte packing convention | Storing `"0"/"1"` text while assuming one bit per flag. |
| Searching, filtering, and joining many strings | Total **code units/bytes processed** and copy costs | Assuming every concatenation is O(1) despite copying the prefix. |

### API Design Checklist for String Processing

1. **Choose the unit:** byte, code unit, code point, or grapheme? State it clearly in field names and API docs, e.g., `byte_offset`, `codepoint_index`, `grapheme_count`.
2. **Choose the encoding:** UTF-8 for wire/disk, or the language's internal string type? Do not assume all runtimes share the same memory representation.
3. **Specify validity conditions:** Is malformed encoding accepted? If so, is the policy error, skip, or replacement character?
4. **Define normalization:** When comparing or hashing keys, specify NFC/NFD/casefold if needed; never normalize silently if offsets carry meaning.
5. **Account for total cost:** Does the path decode, scan, build offset arrays, segment graphemes, copy, or repeatedly concatenate?
6. **Test hard cases:** combining marks, non-BMP emojis, flags, ZWJ sequences, byte-boundary splits, and very long strings.

If an application needs both **compact UTF-8 storage** and **fast character position lookup**, it can pay O(B) to build an auxiliary index, trading O(P) space for offset-based access. If the application only scans sequentially once, building an index is usually unnecessary.

## 11. Common Pitfalls to Avoid

- **"Unicode is UTF-8."** Unicode defines code points and rules; UTF-8 is one encoding of those code points.
- **"One character always equals one byte."** Only holds in single-byte subsets such as ASCII within UTF-8.
- **"One code point always equals one user-perceived character."** Combining marks, flags, and emoji sequences merge multiple code points into one grapheme.
- **"UTF-16 always uses exactly two bytes per character."** UTF-16 uses one or two 16-bit units per valid code point.
- **"UTF-32 makes all character access O(1)."** UTF-32 provides direct **code point** access, yet graphemes can still contain multiple code points.
- **"`len()` always equals wire byte count."** Python `len(str)` counts code points; to measure UTF-8 bytes, encode first and measure length.
- **"JavaScript `String.length` counts Unicode code points."** It counts UTF-16 code units.
- **"Slicing on code point boundaries always cuts a whole letter."** You can still split a grapheme cluster.
- **"Two visually identical strings are guaranteed equal when comparing code points."** Precomposed and decomposed Unicode forms can differ.
- **"Bit count equals the number of `'0'`/`'1'` characters in RAM."** Text strings and packed bit sequences have different representations and sizes.
- **"O(1) length means fetching the i-th character of any string is O(1)."** An API may cache `length` yet still need to scan when mapping code point/grapheme indices to byte offsets.

## 12. Self-Check

**Question 1.** How do `"é"` and `"e\u0301"` differ in UTF-8 bytes, code points, and graphemes? Why might code-point comparison treat them as unequal?

**Question 2.** A JavaScript app measures `"A😀".length`. What is the result? What is `[..."A😀"].length`? Why?

**Question 3.** Given a byte array holding `B`-byte UTF-8 text with no offset index, why can't you simply read `bytes[i]` to fetch the `i`-th code point? What is the worst-case cost to locate the code point's start position?

**Question 4.** An editor wants to delete one "character" on Backspace when the cursor is right after `"a\u0306\u0301"`. Why might deleting just the last code point be inappropriate? Which unit should the operation target?

**Question 5.** Analyze the time and extra memory required to build a byte-offset array for all `P` code points of a `B`-byte UTF-8 string. How much does looking up the `i`-th offset cost afterward?

**Question 6.** What is the minimum data-byte count required to represent 13 boolean flags as an ASCII string `"0101010101010"` versus as a packed bit sequence (ignoring metadata)?

**Question 7.** A hash table uses names as keys. Why can consistent NFC normalization be important? If code point length changes after normalization, can old offsets still be reused unchanged?

**Question 8.** Why can a UTF-8-byte trie have a path longer than the key's code point count? How does that alter the meaning of `L` in O(L) analysis?

### Answer Hints

1. Precomposed `"é"`: **2 UTF-8 bytes, 1 code point, 1 grapheme**. `"e\u0301"`: **3 UTF-8 bytes, 2 code points, 1 grapheme**. Their code point sequences differ so direct comparison evaluates unequal; NFC produces the canonically equivalent form.
2. `"A😀".length` is **3** UTF-16 code units; `[..."A😀"].length` is **2** code points. The emoji uses two code units yet is a single code point.
3. Byte `i` might land inside a multi-byte UTF-8 code point. Without an auxiliary index, one must scan code points from the beginning; worst-case time is **O(B)**.
4. The string has **3 code points** yet typically **1 grapheme**. Deleting one code point at a time leaves unexpected base letters/marks. Backspace should locate grapheme boundaries.
5. Building the table takes **O(B) time** and **O(P) space** for offsets. Afterward, accessing `offsets[i]` takes **O(1)**; decoding one code point from a valid byte offset is also O(1) because UTF-8 uses at most 4 bytes per code point.
6. The 13-character ASCII string needs **13 bytes**. A packed 13-bit sequence needs **ceil(13/8) = 2 bytes**, with 3 unused padding bits.
7. Different Unicode representations can hash differently even if business logic treats them as the same name. Normalizing before insertion and lookup maintains consistent key rules. Offsets based on the unnormalized representation may **become invalid** after normalization.
8. Non-ASCII code points can take 2–4 UTF-8 bytes; a byte-edge trie has depth proportional to **byte count B**, not code point count P. When writing O(L), clarify whether `L` is measured in bytes or code points.

## Takeaways

String length and access costs are only meaningful once **the indexed unit is clearly specified**:

- **Byte / code unit** is the encoding-level storage unit.
- **Code point** is an element of the decoded Unicode sequence.
- **Grapheme cluster** is the unit closest to user text-editing behavior.

UTF-8 is compact for ASCII yet **byte offsets do not automatically equal code point indices**; UTF-16 has **surrogate pairs**; UTF-32 gives fixed-size code points yet **does not make graphemes fixed-length**. When choosing storage structures and algorithms, weigh **scanning cost, index metadata, normalization, memory, and editing requirements**, rather than grouping everything under the ambiguous label "character."
