# Choosing Among Strings, Character Arrays, Byte Arrays, and Bit Sequences

A piece of text, a network packet, and a collection of on/off flags can all be stored as **a sequence of small units**. Yet choosing the wrong unit of representation complicates indexing, slicing, comparing, mutating, or transmitting data across systems. For instance, a Vietnamese character can take multiple bytes in UTF-8; a true/false flag requires only one bit of information; and a sequence displayed as one character can comprise multiple Unicode code points.

This lesson belongs to the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The goal is to choose properly among a **string**, a **character array**, a **byte array**, and a **bit sequence / bitset** based on data semantics, common operations, invariants, and time/space costs. These concepts complement foundations across arrays, dynamic arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs: those structures often use strings as keys, byte arrays as buffers, or bit sequences to track state.

## 1. Ask the Right Question: What Data Needs to Be Represented?

| Option | Typical logical unit | Primary purpose | Examples | Essential caveat |
| --- | --- | --- | --- | --- |
| **String** | Text; APIs may index by code point or code unit | Store, search, concatenate, normalize, and display text | Name "Cà phê", alphanumeric product codes | A "character" does not necessarily equal one byte or one displayed character. |
| **Character array (char array)** | Language-specific **char** units | Implement mutable character buffers, position-based edits | Java `char[]`, C `char[]` | `char` may be a byte, a UTF-16 code unit, or another unit. |
| **Byte array** | 8-bit byte in modern system contexts | Hold binary data, encoded bytes, packets, images, files | `bytes`, `bytearray`, `Uint8Array` | Bytes carry no inherent text meaning; interpreting as text requires knowing the encoding. |
| **Bit sequence / bitset** | Single 0/1 bit | Store many flags, finite-domain set membership, bitwise ops | Visited flags, permission masks, bitmaps | Requires bit-ordering convention, logical length, and byte/word packing rules. |

Initial rule of thumb:

- **Users read and enter text?** Start with **string**.
- **Need to edit a buffer of character units by position?** Consider **char array** or a string builder, while clearly defining the **character unit**.
- **Interfacing with files, sockets, binary APIs, encryption, or compression?** Use **byte array/buffer** at the I/O boundary.
- **Only need 0/1 states for millions of items?** Consider **bitset**.

No single type is "best" everywhere. Measure exact sizes, access frequencies, and mutability requirements before comparing.

## 2. Four Easily Confused Layers: Perceived Character, Unicode Code, Code Unit, and Byte

Unicode text spans multiple layers of representation:

1. **Grapheme cluster**: unit a user typically perceives as one character; may span multiple code points.
2. **Unicode code point**: identifier such as U+0065 for `e` or U+0301 for combining acute accent.
3. **Code unit**: storage unit of an encoding, such as 8 bits in UTF-8 or 16 bits in UTF-16.
4. **Byte**: unit stored or transmitted; one code point can correspond to multiple bytes.

Example of two strings that can both render as **é**:

~~~text
Representation A:  U+00E9                   (1 code point)
                   é
UTF-8:             C3 A9                    (2 bytes)

Representation B:  U+0065 U+0301            (2 code points)
                   e + combining acute accent
UTF-8:             65 CC 81                 (3 bytes)

Rendered under compliant Unicode rules,
both sequences can look identical despite differing in code points and bytes.
~~~

Likewise, certain emojis combine multiple code points via special joiners, and a flag emoji can consist of two *regional indicators*. Thus:

\[
\text{perceived character count}\ne\text{code point count}\ne\text{code unit count}\ne\text{byte count}
\]

in many cases. This discrepancy directly impacts **length**, **slicing**, **string reversal**, **character limits**, and **editor cursor coordinates**.

### Python Example: Code Points and Bytes

~~~python
import unicodedata

composed = "é"           # U+00E9
decomposed = "e\u0301"   # U+0065, U+0301

assert len(composed) == 1
assert len(decomposed) == 2
assert len(composed.encode("utf-8")) == 2
assert len(decomposed.encode("utf-8")) == 3

assert composed != decomposed
assert unicodedata.normalize("NFC", composed) == (
    unicodedata.normalize("NFC", decomposed)
)
~~~

In Python, **len(str)** counts code points under the language's string representation; this is **not** the number of perceived grapheme clusters. Standard Unicode grapheme segmentation requires an appropriate algorithm/library, especially with combining marks, emojis, and complex scripts.

## 3. Storage Shape of the Four Data Types

~~~text
1) STRING: "Aé"
   Semantics: text
   UTF-8 when encoded to bytes: [41][C3][A9]

2) CHARACTER ARRAY (language-dependent unit)
   Characters / code units:     ['A']['é']
   May be char, code unit, or character object.

3) BYTE ARRAY
   Byte values:                 [0x41][0xC3][0xA9]
   Only becomes text once decoded using UTF-8.

4) BIT SEQUENCE of the three bytes above
   [01000001][11000011][10101001]
   24 bits; the bits themselves do not declare they are text.
~~~

How `"Aé"` sits in memory depends on runtime and string type; not every string stores UTF-8, and some store extra metadata like length/capacity. The diagram illustrates **UTF-8 encoding into bytes**, not a claim about every string's internal memory layout.

Character arrays are also not synonymous with byte arrays:

- In **C**, `char` is a language byte unit; C does not automatically turn `char[]` into Unicode code points.
- In **Java**, `char` is a **16-bit UTF-16 unit**; non-BMP code points typically require **two chars** (*surrogate pair*).
- In **Python**, there is no primitive `char` type like C/Java; one uses length-1 `str`, `list[str]`, or an appropriate buffer type.
- In **JavaScript**, `String` is exposed via UTF-16 code units in many APIs; not every `s[i]` element is a complete user-perceived character.

## 4. Strings: Choose When Semantics Are Textual

**Strings** are the default choice for user names, messages, UI labels, textual paths, query text, and values subject to language processing rules.

Commonly needed capabilities:

- **Comparing** two strings under defined rules.
- **Searching** for characters or substrings.
- **Concatenating** and building strings.
- **Slicing** at valid positions/boundaries.
- **Unicode normalization**, case-insensitive search, or locale-aware sorting.

### Immutability and Building Strings

Python `str`, Java `String`, and JavaScript `String` are immutable at the string level: you cannot mutate one index of an existing string object directly. An "edit" generally yields a new string value.

~~~python
name = "Data"
name = name + " Structures"
assert name == "Data Structures"

# name[0] = "d"  # TypeError: str does not support item assignment.
~~~

When joining **very many segments**, repeatedly copying contents can incur heavy cost. Usually it is better to collect parts and join once:

~~~python
pieces = ["Array", " · ", "Stack", " · ", "Queue"]
title = "".join(pieces)
assert title == "Array · Stack · Queue"
~~~

For total output length **L**, a naive concatenation strategy that copies the entire prefix on **every step** can cost **Θ(L²)** across growing fragments. Using a builder or **join** typically takes **O(L)** time to produce the final string, excluding initial fragment creation costs. Some runtimes apply concatenation optimizations, so inspect the exact API/implementation when predicting latency.

### String Comparison Requires the Right Kind of "Equality"

| Goal | Appropriate comparison | Watch out for |
| --- | --- | --- |
| Exact match of code point/code unit sequence per string type | Type's default equality comparison | May treat canonically equivalent Unicode strings as unequal. |
| Treat canonically equivalent Unicode forms as identical text | Normalize both sides to the same form such as NFC before comparing | Must stay consistent across key storage and lookup. |
| Case-insensitive match | Apply suitable matching rules, e.g., Unicode case folding | `lower()` alone is insufficient for all language rules. |
| Sort per a language's conventions | Locale-aware comparator/collator | Code point/byte order differs from dictionary order in many languages. |
| Compare secrets or auth tokens | Byte-comparison API with appropriate timing properties | Binary/security semantics, not lexical text comparison. |

When using strings as **hash-table keys** or **search-tree keys**, equality and comparison rules must match your normalization policy. For instance, if the system treats precomposed and decomposed `"é"` as the same name, normalize **before storing and querying** or define a custom matcher; otherwise a map can end up holding two visually identical keys.

## 5. Character Arrays: Choose When Managing Individual Storage Units

**Character arrays** are useful when a problem requires positional edits, fixed buffers, low-level API interop, or manipulating specific **code units**. They also back string builders in some implementations.

~~~text
char array / buffer:
index:       0      1      2      3       4
          ┌──────┬──────┬──────┬──────┬───────┐
          │ 'H'  │ 'o'  │ 'c'  │  ?   │   ?   │
          └──────┴──────┴──────┴──────┴───────┘
            ▲                  ▲
            └── length=3 ──────┘  capacity=5
~~~

With logical **length = 3**, spare slots are not string content. Under C's **NUL-terminated** convention, an extra slot after content holds `'\0'`. Keep **explicit length** and **sentinel termination** clearly separate.

### C: char Arrays and NUL Terminators

~~~c
#include <stdio.h>
#include <string.h>

int main(void) {
    char label[] = "Hoc";      /* {'H','o','c','\0'} */
    printf("%zu\n", strlen(label));  /* 3 bytes before NUL */

    char raw[3] = {'H', 'o', 'c'};
    /* raw has no trailing NUL: do not pass raw to strlen
       or printf("%s", raw) as a valid C string. */

    unsigned char packet[4] = {0x00, 0x41, 0xFF, 0x7F};
    printf("%zu\n", sizeof packet);  /* 4 C byte units */
    return 0;
}
~~~

In C, `strlen` counts **char bytes before the zero byte**, not Unicode code points or perceived characters. In UTF-8 Vietnamese text, one code point can span multiple bytes. C strings stop at the first NUL, so binary data containing `0` bytes must be handled with **explicit length** rather than relying solely on `strlen`.

**Invariant for C-string buffers:** capacity must cover **content + NUL byte**, and every write/append must stay in bounds. For counted non-NUL char arrays, the invariant can be **0 ≤ length ≤ capacity**, where index `length` is not necessarily NUL.

### Java: `char[]` Holds UTF-16 Units

~~~java
String text = "A\uD83D\uDE0A";   // Letter A and emoji 😊.
char[] units = text.toCharArray();

System.out.println(text.length());              // 3 UTF-16 code units.
System.out.println(units.length);                // 3 chars.
System.out.println(text.codePointCount(0, text.length())); // 2 code points.
~~~

Splitting a **surrogate pair** mid-pair loses the ability to represent the original code point when processing text. Calling something a "char array" does not guarantee each slot holds an independent visible character.

**Price of mutability:** character arrays require manual management of size, spare space, terminators, encoding validity, and buffer lifetime. Use them when those requirements are explicit; application-level multilingual text processing should generally start with string types and Unicode APIs.

## 6. Byte Arrays: Transport, Storage, and Binary Data

**Byte arrays** are the direct representation whenever elements are octets/bytes: images, audio, packets, encryption, compression, hash digests, file formats, and messages needing exact byte sizes.

A byte sequence could be UTF-8, UTF-16, part of a PNG file, or random values. **The byte array type does not store that interpretation**. Converting between text and bytes requires naming the encoding:

~~~text
Unicode text       -- encode UTF-8 -->    byte array
     "é"                                  [0xC3, 0xA9]

Unicode text       <-- decode UTF-8 --    byte array

Encoding and decoding are semantic operations,
not merely renaming variable types.
~~~

~~~python
text = "Cà phê"
payload = text.encode("utf-8")  # bytes: immutable byte sequence.
assert isinstance(payload, bytes)
assert payload.decode("utf-8") == text

mutable = bytearray(payload)     # Mutable byte buffer.
mutable[0] = ord("c")
assert mutable.decode("utf-8") == "cà phê"

binary = bytes([0x00, 0xFF, 0x41])
assert len(binary) == 3
# binary.decode("utf-8")  -> UnicodeDecodeError because 0xFF is invalid.
~~~

**Not every byte array decodes cleanly as UTF-8.** On invalid inputs, decoding APIs may raise an error, substitute `U+FFFD`, or skip bytes per policy. Skipping/replacing discards information; when lossless recovery matters, choose an explicit strategy.

### Why Slicing Bytes Can Corrupt Text

~~~python
encoded = "é".encode("utf-8")
assert encoded == bytes([0xC3, 0xA9])

first_byte = encoded[:1]
# first_byte.decode("utf-8") -> UnicodeDecodeError.
~~~

Byte `0xC3` starts a multi-byte UTF-8 sequence; slicing right after it leaves an incomplete UTF-8 sequence. To slice **text** by characters, work at the Unicode level or use an incremental decoder and valid code point boundaries rather than cutting raw bytes arbitrarily.

Conversely, when a protocol asks for **the exact first 4 bytes** of a header, slicing by byte is right. Protocols also specify lengths and **endianness** for multi-byte integer fields—rules belonging to binary formats, not strings.

## 7. Bit Sequences: Packing Many Flags in Compact Memory

A bit sequence is **an ordered sequence of 0 or 1 values**. It can be implemented using:

- An array of booleans or bytes: easy to access, though typically using at least one byte or more per flag.
- A **packed bitset**: packing multiple bits into each byte/word.
- An integer used as a **bitmask**: handy for small flag sets within integer width limits.
- A specialized compressed/bitmap format when sets are huge and sparse/dense runs vary.

Example of 10 flags:

~~~text
Bit index:         9 8 7 6 5 4 3 2 1 0
Value:             0 0 1 0 0 1 0 0 1 1

Packed as a bitset requires ceil(10 / 8) = 2 bytes,
excluding container metadata.
~~~

For **U** flags, packed bit payload needs:

\[
B_{\text{packed}}=\left\lceil\frac{U}{8}\right\rceil\ \text{bytes}.
\]

For instance, **1,000,000 flags** take at least **125,000 data bytes** (~122 KiB), compared to ~**1,000,000 bytes** at one byte per flag. That is an **8x savings on raw bit data**; object headers, buffers, alignment, and metadata alter exact total footprints.

### Bit-Ordering Convention

If bit `i` sits in byte `i // 8` at offset `i % 8` from the least significant bit (LSB), then:

~~~text
bit index:            7 6 5 4 3 2 1 0
byte with bits 0 & 3: 0 0 0 0 1 0 0 1   = 0x09
~~~

This is **one specific convention**. Another format may number from the most significant bit (*MSB-first*). Do not confuse **bit order within a byte** with **byte order of multi-byte integers** (*endianness*); those two conventions are independent.

### Implementing a Bitset with bytearray

~~~python
class BitSet:
    def __init__(self, universe_size):
        if universe_size < 0:
            raise ValueError("universe_size must be non-negative")
        self._size = universe_size
        self._bytes = bytearray((universe_size + 7) // 8)

    def _position(self, index):
        if not (0 <= index < self._size):
            raise IndexError("bit index out of range")
        return divmod(index, 8)

    def set(self, index):
        byte_index, bit_index = self._position(index)
        self._bytes[byte_index] |= 1 << bit_index

    def clear(self, index):
        byte_index, bit_index = self._position(index)
        self._bytes[byte_index] &= ~(1 << bit_index)

    def contains(self, index):
        byte_index, bit_index = self._position(index)
        return bool(self._bytes[byte_index] & (1 << bit_index))


visited = BitSet(10)
visited.set(0)
visited.set(3)
visited.set(9)
assert visited.contains(3)
assert not visited.contains(2)
visited.clear(3)
assert not visited.contains(3)
~~~

With direct word/byte access, `set`, `clear`, and `contains` are O(1) in the RAM model for a valid index. Allocating an all-zero bitset takes **O(U/8)** storage bytes and initialization work proportional to allocated bytes, not O(1) for the entire array. Counting all set bits can leverage **popcount** per word for practical speed; scanning words still scales with word count.

### Why Bitsets Are Not Always Space-Saving

If index domain **0 to U - 1** is huge while only **k** elements are active with **k ≪ U**, a bitset still takes **Θ(U) bits**. A **hash set** storing only present keys often fits better on ultra-sparse domains, despite higher per-key overhead. If ordered traversal is needed, sorted arrays/lists or compressed bitmaps may help depending on workload.

## 8. Operation Costs: Comparing Against the Right Size Unit

Let:

- `n`: number of logical elements considered; depending on type, could be code units, chars in an array, bytes, or bits.
- `L`: byte count of the encoded representation.
- `k`: number of units copied or processed.
- `w`: bits per machine word in a word-backed bitset.

| Task | String | Character array | Byte array | Packed bitset |
| --- | --- | --- | --- | --- |
| Read one **storage unit** by index | Usually O(1) for APIs directly indexing code units/code points; varies by encoding/type | O(1) per array element | O(1) per byte | O(1) per bit via byte/word + mask |
| Scan entire content | O(n) in internal units; complex Unicode may take extra steps per cluster | O(n) | O(L) | O(U/w) word ops with word algorithms; O(U) bit-by-bit |
| Copy k units | Usually O(k), depending on API and type | O(k) | O(k) | O(ceil(k/w)) words when word-copied |
| Replace one unit in place | No in-place write API for immutable strings | O(1) when write is valid | O(1) if mutable | O(1) via mask ops |
| Insert/delete in middle of contiguous sequence | Usually creates new string, potentially O(n) | O(n) if elements shift | O(L) if bytes shift | O(U/w) or O(U) depending on layout and bit shifting |
| Core data memory | Depends on encoding and runtime | n × char-unit size | L bytes | ceil(U/8) bytes |

These are **general complexity levels**, not guarantees for every API. For example, UTF-8 strings may require scanning from the start to find the `i`-th *code point* without an offset table; *grapheme cluster* operations need additional Unicode rules. In Python, `str` indexing returns a code point in O(1) under common implementations, which does not mean accessing the `i`-th *perceived character* is O(1).

For **bitsets**, whole-sequence AND/OR/XOR across two equal-sized sequences runs word-by-word in O(U/w) word operations. Turning on a single known flag does not require scanning the sequence.

## 9. Invariants and Characteristic Bugs of Each Representation

| Representation | Invariant to uphold | Typical bug |
| --- | --- | --- |
| **Unicode string** | Valid content per type contract; consistent comparison/normalization if used as keys | Splitting graphemes; using byte length as char count; byte comparison where collation is needed. |
| **Char array + length** | **0 ≤ length ≤ capacity**, valid typed char units, valid sliced segments | Out-of-bounds access; mixing code units with code points; forgetting to update `length`. |
| **NUL-terminated C string** | Valid NUL within allocated bounds; no embedded NUL if API expects whole data | Calling `strlen` on non-NUL buffer; forgetting to reserve 1 slot for terminator. |
| **Byte array** | **0 ≤ length ≤ capacity**; byte values in range; encoding/format defined externally | Decoding with wrong encoding; cutting mid-UTF-8; wrong endianness. |
| **Bitset** | **0 ≤ index < U**; consistent bit order; trailing padding bits handled properly | Wrong shift/mask; mixing MSB/LSB; treating padding bits as enabled flags. |

When **U** is not divisible by 8 in a bitset, the last byte holds **padding bits** outside the logical domain. For example, U = 10 needs 2 bytes, yet only 10/16 bits are valid. When counting, comparing, or serializing to a protocol, ensure those **six padding bits** are never interpreted as active flags. Keeping them zeroed or masking them out where needed is standard practice.

## 10. Practical Case 1: Vietnamese Name Input and Search

An application accepts display names such as **“Cà phê”**, allowing re-entry and name matching. This data is **Unicode text**, so use **string**, not byte array, as the primary processing type.

Sensible pipeline:

1. Accept API input; if received as bytes, **decode** using the agreed encoding (usually UTF-8).
2. Define comparison rules: accent/case sensitivity and whether Unicode normalization is needed.
3. Apply consistent normalization when **storing** and **querying**.
4. **Encode** back to bytes only when writing files or sending over the network.

~~~python
import unicodedata

def canonical_key(text):
    # Canonical Unicode normalization without stripping accents.
    return unicodedata.normalize("NFC", text).casefold()

first = "Café"
second = "Cafe\u0301"

assert canonical_key(first) == canonical_key(second)
~~~

**Note:** this illustrates **case-insensitive matching after NFC**, not **Vietnamese collation**, nor does it cover every business rule for names. If a system distinguishes uppercase and lowercase, never apply `casefold` automatically.

If cursor movement must step by **perceived character** or limits enforce "at most 20 user-visible characters", use grapheme segmentation. Checking `len(text) <= 20` is insufficient in general.

## 11. Practical Case 2: File/Packet with Header and Payload

Suppose a simple binary format has:

~~~text
Byte offset:
0        1        2        3       ...
┌────────┬────────┬────────┬─────────────────┐
│ magic  │ length │ flags  │ payload (UTF-8) │
└────────┴────────┴────────┴─────────────────┘

magic = 0xA5; length = payload byte count, 0..255.
flags: bit 0 = compressed, bit 1 = urgent.
~~~

Here:

- **The whole packet** is a **byte array**, since the protocol specifies exact byte boundaries.
- **Payload** becomes **text** after UTF-8 decoding (assuming protocol rules).
- **flags** is a **bitmask** where two bits carry distinct meanings.
- **length** is the payload byte count, not code point or perceived-character count.

~~~python
def parse_packet(packet):
    if len(packet) < 3:
        raise ValueError("Missing header")
    if packet[0] != 0xA5:
        raise ValueError("Invalid magic")

    length = packet[1]
    flags = packet[2]
    if len(packet) != 3 + length:
        raise ValueError("Payload length mismatch")

    data = packet[3:]
    return {
        "compressed": bool(flags & 0b00000001),
        "urgent": bool(flags & 0b00000010),
        "payload": data,  # Keep as bytes until processed according to flags.
    }


message = "Hi!"
raw = message.encode("utf-8")
packet = bytes([0xA5, len(raw), 0b00000010]) + raw
parsed = parse_packet(packet)
assert parsed["urgent"] and not parsed["compressed"]
assert parsed["payload"].decode("utf-8") == "Hi!"
~~~

When `compressed = True`, `payload` holds compressed bytes and **must not be UTF-8 decoded immediately**. Decompress using the protocol's algorithm, validate the result, and only then decode to text if text is expected. This underscores that **the exact same byte sequence's meaning depends on metadata and protocol contract**.

## 12. Practical Case 3: Marking Visited Vertices in a Graph

When running BFS/DFS on a graph with vertices numbered **0 to V-1**, we track whether each vertex is **visited or unvisited**.

Three options:

- **list[bool]**: readable and convenient for moderate `V`; each item has language-dependent storage overhead.
- **bytearray(V)**: one byte per flag, updatable in place.
- **bitset(V)**: ~`ceil(V/8)` bytes for bit payload, suitable when `V` is large and vertex IDs are dense.

~~~python
from collections import deque

def reachable_count(adjacency, start):
    vertex_count = len(adjacency)
    if not (0 <= start < vertex_count):
        raise IndexError("Invalid start vertex")

    visited = BitSet(vertex_count)  # Using the class from section 7.
    waiting = deque([start])
    visited.set(start)
    count = 0

    while waiting:
        vertex = waiting.popleft()
        count += 1
        for neighbor in adjacency[vertex]:
            if not visited.contains(neighbor):
                visited.set(neighbor)
                waiting.append(neighbor)
    return count


graph = [[1, 2], [0, 3], [0], [1], []]
assert reachable_count(graph, 0) == 4
~~~

With valid adjacency lists where each vertex is enqueued at most once, BFS still takes **O(V + E)** time. Switching `visited` from a boolean array to a bitset mainly alters **state storage** and potentially shrinks RAM; it does not make BFS O(1). Bit operations execute masks/shifts, which may shift constant factors.

If **vertex IDs are very sparse** such as 10, 1,000,000, and 1,000,000,000, sizing a bitset up to the max ID is wasteful. In that case, **remap IDs to contiguous indices** or use a set/map per specification.

## 13. Practical Case 4: Testing Edges via a Bitmap

A graph with `V` vertices can store edge existence in an **adjacency matrix**. Using a 1-byte boolean per cell takes ~`V²` bytes for data; packing each cell into one bit takes ~`ceil(V²/8)` bytes. This shines when graphs are **dense** and edge checks `u → v` are frequent.

~~~text
V = 4, pair index (u, v) = u*V + v.

        v=0 v=1 v=2 v=3
u=0      0   1   0   0
u=1      1   0   1   0
u=2      0   0   0   1
u=3      0   0   0   0

Logical representation has 16 flags -> only 2 bytes of bit data.
~~~

However, on **sparse** graphs, a bit matrix still uses Θ(V²) bits, while **adjacency lists** take O(V + E) appropriate storage units. Adjacency lists are far leaner when E is tiny compared to V². The decision also hinges on the frequency of **edge existence checks**, **neighbor enumeration**, **edge insertion/deletion**, and whether word-level AND intersections of neighbor sets are needed.

**Connection to data structures:** a bitset is a **representation technique for sets/matrices**, not a replacement for vertex/edge semantics, graph invariants, or traversal algorithms.

## 14. Byte Arrays and Bitmasks in APIs: Design Clear Boundaries

An important principle is **never force a single type across all processing layers**. For example, in a messaging pipeline:

~~~text
User types             "New notification"    (string/Unicode)
        │
        ▼ encode UTF-8
Sent over socket       byte array            (exact byte format)
        │
        ▼ header: flags byte
Options                bitmask/bitset        (one bit per flag)
        │
        ▼ decode UTF-8 for display
Receiving app          string/Unicode
~~~

Similarly, a hash table's **key** might be `str` or `bytes` depending on protocol. Because `"A"` and `b"A"` look similar yet are distinct types/values in code, enforce strict conversion rules. For durable storage, specify encoding, normalization, and key stability so persisted data never becomes unfindable.

Structures like **stacks and queues** can hold either strings or byte arrays; they govern **retrieval order**, not whether payloads are textual or binary. **Heaps** may carry string labels while comparing numeric priorities; **trees** sort string keys under a chosen comparator. Choosing **element representation** and choosing **container structure** are two complementary decisions.

## 15. Common Mistakes

| False claim | Consequence | Accurate view |
| --- | --- | --- |
| "One character always equals one byte." | Broken UTF-8 cuts, wrong length checks | A code point can take multiple bytes; a perceived character can span multiple code points. |
| "`len(string)` always equals user-visible character count." | Wrong length caps and cursor jumps | Count graphemes separately when business rules require it. |
| "A Java `char` array holds one Unicode character per slot." | Splits surrogate pairs | `char` is a UTF-16 code unit. |
| "`char[]` in C is always a C string." | Out-of-bounds reads without NUL | A char array can be a raw buffer; C strings require a terminating NUL. |
| "Bytes are text." | Decoding with wrong encoding, crashes on binary data | Bytes are octets; encoding/format must be known. |
| "Taking the first 10 UTF-8 bytes always yields 10 characters." | Cuts mid-code-point | Slice text on valid Unicode boundaries. |
| "Bitsets are always smaller than any set structure." | Memory waste on huge sparse key domains | Compare **universe U** against **active count k**. |
| "Bit order doesn't matter." | Misread flag positions across systems | Specify MSB-first/LSB-first and logical bit length. |
| "Strings are immutable, so concatenation is always O(1)." | Repeated loops create huge copies | Check builders/`join` and total output length. |
| "Byte comparison suffices for dictionary sorting." | Surprising sort order | Pick locale collation when domain requires it. |
| "Bitsets improve graph algorithm Big-O." | Misjudged traversal complexity | Bitsets mainly change storage and constants; traversal analysis still rests on V, E. |

## 16. Step-by-Step Process for Choosing a Representation

Walk through six questions before implementing:

1. **Input semantics:** is this display text, character units of an encoding, protocol bytes, or 0/1 flags?
2. **Size unit:** do you need code points, graphemes, code units, bytes, or bits? State it clearly in APIs and bounds checks.
3. **Core operations:** text search, in-place fixed-buffer edits, file/network I/O, toggling bits, or membership tests?
4. **Mutability and sharing:** should data be immutable or mutable? Are slices copies or views? Any aliasing with other buffers?
5. **Scale and distribution:** average byte length, flag count U, set-bit density, append/scan counts, and access locality?
6. **Interop contract:** have encoding, Unicode normalization, byte order, bit order, length/capacity, and error handling been specified?

Quick decision table:

| Primary need | Preferred choice | What else to verify |
| --- | --- | --- |
| Names, sentences, Vietnamese/Unicode text | **String** | Normalization, grapheme segmentation, matching, and rendering. |
| Mutating a buffer of known code units | **Character array / builder** | Char unit type, length/capacity, encoding validity. |
| Sending/receiving packets, binary files | **Byte array** | Framing format, encoding if text is embedded, byte order. |
| Storing many flags with dense IDs `0..U-1` | **Bitset** | Bit order, U, padding, payload vs. metadata size ratio. |
| Ultra-sparse ID set | **Hash set / suitable set** | Per-key overhead, distribution, ordered-traversal needs. |
| Language-aware search and sorting | **String + comparator/collator** | Locale rules, Unicode, normalized keys. |
| Dense graph adjacency with frequent edge checks | **Bitmap / bit matrix** | O(V²) bits and vertex numbering scheme. |

## 17. Self-Check

1. Must two texts appearing as `"é"` always have the same UTF-8 bytes and code point count? Illustrate with NFC and combining form.
2. Why cannot C's `strlen` count Vietnamese characters or measure a binary payload containing `0` bytes?
3. How many UTF-16 code units and how many code points does a Java string containing `A` and emoji `😊` have? Need those two counts be equal?
4. If asked to read **the first 16 bytes of a packet**, should you use a string or a byte array? What if asked to read **the first 16 visible characters of a message**?
5. With `U = 1,000,000` flags, how many bytes does the bitset payload require? Why can actual object size be larger?
6. If graph vertices are randomly numbered up to billions yet only a few thousand exist, what problem arises when indexing a bitset directly by vertex ID?
7. When does `a[1:4]` in a library create a copy versus a view? Why does that affect source mutability?
8. Why can comparing strings by raw UTF-8 bytes fail Vietnamese dictionary sorting requirements?
9. If a bit sequence holds 10 flags packed into two bytes, how must the remaining six bits in the last byte be handled?
10. Why does replacing a boolean array with a bitset for BFS `visited` not automatically make the entire algorithm O(V/8)?

**Takeaways:** **strings** model *text*, **character arrays** model *char/code-unit buffers*, **byte arrays** model *byte-level binary data*, and **bitsets** model *packed 0/1 states*. Choose the type by **semantics** first, then analyze **access unit, mutability, invariants, length, memory, and complexity**. Conversions among text, bytes, and bits require explicit conventions; otherwise identical-looking data can be interpreted by programs in drastically different ways.
