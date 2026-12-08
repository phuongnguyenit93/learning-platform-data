# Strings as Symbol Sequences and Representation Choices

A **string** is an ordered sequence of symbols. We can view a string as a sequence of letters in a person's name, a sequence of Unicode code points in a sentence, a sequence of bytes in a network packet, or a sequence of bits describing on/off states. Those cases share the fundamental property that **the order and position of symbols matter**, yet they differ in **what a symbol is**, **how it is encoded**, and **how it is laid out in memory**.

In the **Strings and Bit Sequences** chapter of the Data Structures module, the goal is not merely to use a built-in string type. We need to distinguish representation choices, invariants, and their time/space costs so we can choose appropriately for traversal, search, concatenation, slicing, insertion, deletion, or comparison. This is also the mindset used when studying arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs: define the specification first, then evaluate operations and complexity.

After this lesson, you will be able to:

1. Describe a string as a sequence of symbols over an *alphabet*.
2. Distinguish **byte**, **code unit**, **Unicode code point**, and **grapheme cluster**.
3. Explain string storage approaches: contiguous buffers, sentinel termination, explicit-length storage, dynamic buffers, slices, ropes, and gap buffers.
4. Compare access, traversal, concatenation, insertion, deletion, search, and memory costs across those representations.
5. Choose a string or bit-sequence representation from practical requirements while preserving data invariants.

## 1. A String Is an Ordered Sequence of Symbols

Let **Σ** be the alphabet of symbols allowed to appear. A string of length **n** is:

\[
S=(s_0,s_1,\ldots,s_{n-1}),\qquad s_i\in\Sigma.
\]

If **Σ = {A, B, C}**, the string **ABCA** has length 4, and the symbol at position 2 is C under 0-based indexing. The empty string **ε** has length 0. The two strings **AB** and **BA** are different because their symbol orders differ; **AA** is a valid string because a symbol may appear multiple times.

| Logical operation | Meaning | Example |
| --- | --- | --- |
| **length(S)** | Count symbols in the specified unit | length(ABC) = 3 |
| **S[i]** | Get the i-th symbol | ABC[1] = B |
| **concat(S, T)** | Append T after S | AB + CA = ABCA |
| **slice(S, l, r)** | Extract the range from l up to before r | slice(ABCA, 1, 3) = BC |
| **equal(S, T)** | Check whether corresponding symbols are equal | AB differs from BA |
| **find(S, P)** | Search for pattern P in S | find(ABCA, BC) = 1 |
| **insert/delete** | Insert or remove a segment | Inserting X into AB yields AXB |

**Essential question before implementation:** which unit are length and indices measured in? If a symbol is a *byte*, a UTF-8 Vietnamese string can be longer than its number of Unicode code points. If a symbol is a *user-perceived cluster*, more complex text segmentation rules are required.

## 2. Byte, Code Unit, Code Point, and Grapheme Cluster

When processing text, the four concepts below are often lumped together as "characters", yet they are not equivalent:

| Concept | Unit | Example and consequence |
| --- | --- | --- |
| **Byte** | 8 bits of data | UTF-8 uses 1 to 4 bytes to represent one Unicode code point. |
| **Code unit** | Unit of an encoding form, such as a byte in UTF-8 or a 16-bit group in UTF-16 | Code points outside the BMP in UTF-16 require two code units (*surrogate pair*). |
| **Code point** | Unicode numeric value, e.g., U+00E1 | The letter **á** has a precomposed code point U+00E1. |
| **Grapheme cluster** | Group of code points typically viewed by a reader as one character | The letter a plus a combining acute accent can render as a single á. |

For example, the same visual letter **á** has two code point sequences:

~~~text
Precomposed form:        "\u00E1"  = U+00E1             (1 code point)
Combining mark form:     "a\u0301" = U+0061 + U+0301     (2 code points)
~~~

In the combining mark form, U+0301 is a combining acute accent placed after the letter a. Two sequences can display identically yet **not be equal when compared code point by code point**. If an application wants to treat them as equivalent, it can apply **Unicode normalization** rules such as NFC before comparing. One must not blindly assume that every normalization or case conversion suits all identifier, search, or security requirements.

~~~python
import unicodedata

composed = "\u00E1"       # á, 1 code point
decomposed = "a\u0301"    # a + combining acute accent, 2 code points

print(len(composed))         # 1
print(len(decomposed))       # 2
print(composed == decomposed)  # False
print(
    unicodedata.normalize("NFC", composed)
    == unicodedata.normalize("NFC", decomposed)
)  # True
~~~

In Python 3, **len(str)** counts the number of code points in a string, not the number of UTF-8 bytes or grapheme clusters. An emoji can be formed from multiple code points and joiners; the number of Backspace presses in an editor does not necessarily equal the `len` of the string.

If the requirement is "place the cursor at the 5th character", the system must explicitly specify whether the 5th position is counted by **byte**, **code unit**, **code point**, or **grapheme**. Confusing units can place the cursor in the middle of a multi-byte encoding or split a combining mark from its base letter.

## 3. Character Encoding Differs from Memory Organization

**Encoding** determines which storage units a code point is converted into. **Data structure** determines whether those units are placed in a contiguous region, multiple chunks, tree nodes, or a shared buffer.

| Encoding form | Storage unit | Characteristics | Indexing risk |
| --- | --- | --- | --- |
| **ASCII** | One byte per ASCII symbol | Simple and compact for ASCII-only data | Cannot directly represent full Vietnamese accented letters. |
| **UTF-8** | 1–4 bytes/code point | ASCII-compatible for codes 0–127, ubiquitous in files and networks | The i-th byte is not necessarily the i-th code point. |
| **UTF-16** | 1–2 16-bit code units/code point | Uses a surrogate pair for code points outside the BMP | A code unit index may land in the middle of a surrogate pair. |
| **UTF-32** | 1 32-bit code unit/code point | Convenient code point positioning due to fixed-size code units | Wastes many bytes for mostly ASCII text. |

~~~python
word = "Aá"
print(len(word))                   # 2 code points
print(list(word.encode("utf-8")))  # [65, 195, 161] => 3 bytes
print(word.encode("utf-16-le"))    # b'A\x00\xe1\x00'
~~~

With UTF-8, A is byte **0x41**, while á is the two bytes **0xC3 0xA1**. Slicing just the single byte **0xC3** and decoding it standalone fails due to the missing continuation byte.

~~~python
data = "Aá".encode("utf-8")   # b'A\xc3\xa1'
print(data[:1].decode("utf-8"))  # A
print(data[1:].decode("utf-8"))  # á

# data[1:2].decode("utf-8")
# UnicodeDecodeError: sliced in the middle of a code point
~~~

Using UTF-8 **does not force** a monolithic buffer: a UTF-8 string can also be stored as multiple chunks in a rope or as a view referencing an original buffer. One must distinguish **byte interpretation rules** from **the physical layout of bytes**.

## 4. Storing Strings in a Contiguous Byte Region

A common representation is a sequence of bytes laid out contiguously in memory. With base address **B**, the **i**-th byte has address **B + i**, for **0 ≤ i < byte_length**.

~~~text
Text "CAT" in ASCII or UTF-8:

Address:       B       B+1     B+2
             ┌──────┬──────┬──────┐
Byte:        │ 0x43 │ 0x41 │ 0x54 │
             └──────┴──────┴──────┘
Symbol:        C       A       T
~~~

A contiguous region is favorable for reading a byte by index in **O(1)**, sequential traversal, and cache locality. However, the program must know **where the data ends**. Two fundamental choices are a **sentinel symbol** and **explicit length**.

### 4.1. NUL-Terminated Strings

Traditional C-style strings end with a **NUL** byte (value 0, written in C as **'\0'**):

~~~c
char name[] = "CAT";
~~~

The array actually holds **4 bytes**: C, A, T, and NUL.

~~~text
name[]      = [ 'C' ][ 'A' ][ 'T' ][ '\0' ]
index             0      1      2       3
strlen(name) = 3
sizeof(name) = 4     (where name is a char array)
~~~

Advantage: an API only needs a pointer to the first byte and can scan until NUL. Limitations:

- **strlen** must scan up to NUL, taking **O(n)** in the number of bytes before NUL if no length metadata is available.
- A NUL byte in the middle causes traditional C string functions to treat the data as ending there, even though subsequent bytes still exist.
- If the region contains no NUL within readable bounds, calling functions that expect a properly terminated C string can cause out-of-bounds memory access and undefined behavior.
- **strlen counts bytes**, not code points or Vietnamese "letters".

~~~c
#include <stdio.h>
#include <string.h>

int main(void) {
    const char payload[] = {'A', '\0', 'B'};
    printf("sizeof = %zu\n", sizeof payload);   /* 3 bytes */
    printf("strlen = %zu\n", strlen(payload));  /* 1 byte */
    return 0;
}
~~~

**strlen(payload)** returns 1 because it hits NUL after A, whereas the entire payload has 3 bytes. Binary data should use a byte sequence paired with an **explicit length**, not `strlen`, to determine size.

### 4.2. Counted Strings (Explicit Length Storage)

Another representation explicitly records the number of logical data units:

~~~text
StringBuffer
 ├── data   ──────→ [ 'C' ][ 'A' ][ 'T' ]
 └── length = 3
~~~

Benefits: retrieving **length** in **O(1)** if metadata is maintained, ability to contain embedded NUL bytes, and convenience for APIs taking a **(pointer, length)** pair. In return, after every mutation, the metadata must continue to reflect **the exact unit being counted**.

If a buffer holds UTF-8 and `length` is measured in bytes, it does not automatically tell you the number of code points or graphemes. A library may also store **both explicit length and a trailing NUL** for compatibility across APIs; it must specify clearly whether the NUL is included in `length`.

## 5. Dynamic Strings with Buffer, Size, and Capacity

When appending data frequently, a tightly sized buffer forces a new allocation on every append. A dynamic string can apply the mechanism of a **dynamic array**:

~~~text
ByteString
  buffer   ─────→ [ H ][ e ][ l ][ l ][ o ][ -- ][ -- ][ -- ]
  size     = 5        number of valid data bytes
  capacity = 8        total allocated byte slots

Invariant: 0 ≤ size ≤ capacity
~~~

Appending one byte when **size < capacity** typically only writes into the next free slot and increments `size`, taking **O(1)**. When the buffer is full, the system allocates a larger region, copies old data, and updates metadata, which for a single call can cost **O(n)** in the existing byte count. With a geometric growth policy (such as doubling), appending byte by byte at the end has **amortized O(1)** cost over a sequence of operations.

For UTF-8 strings, appending one code point can write 1 to 4 bytes; appending a string of **m bytes** requires at least **Ω(m)** to write the new bytes into a monolithic buffer, aside from any expansion cost. One cannot conclude that "concatenating any two strings is always O(1)" merely because capacity remains.

Inserting **XY** into the middle of a buffer containing **ABCD**:

~~~text
Before: [ A ][ B ][ C ][ D ][ -- ][ -- ]
After:  [ A ][ B ][ X ][ Y ][ C ][ D ]
~~~

The suffix **CD** must be shifted right. With n bytes and insertion position i, up to **n-i** bytes may need shifting, so inserting at the front costs **Θ(n)** in the worst case. Deleting in the middle may also require shifting the suffix to preserve order. With UTF-8 text, insertion/deletion positions must lie on **valid code point boundaries**, or else one must accept that the data is no longer valid UTF-8 text.

Key invariants include **0 ≤ size ≤ capacity**, only the range **[0,size)** contains logical data, and—if the application requires valid UTF-8 strings—never exposing a public state containing bytes split mid-code-point.

## 6. Immutable Strings, Slices, and Memory Sharing

An **immutable string** does not allow modifying the content of a string value after creation. Many high-level languages use this model to simplify sharing, prevent accidental mutation, and support read-only APIs.

~~~python
s = "HELLO"
t = s
s = s + "!"

print(t)  # HELLO
print(s)  # HELLO!
~~~

Under Python semantics, concatenation produces a **new string value**; variable `t` retains its old value. Internal optimization details depend on the implementation, but in a monolithic string representation, creating a new string from two strings of lengths n and m units typically copies **Θ(n+m)** units.

### Copied Slices and View Slices

Suppose we need the segment from index l up to before r of string S, of length k = r-l. There are two families of representations for the result:

| Option | Storage | Benefit | Trade-off |
| --- | --- | --- | --- |
| **Copy** | A new memory region containing the exact selected segment | Owns its own data, independent of source lifetime | Data time and memory **Θ(k)**. |
| **Shared view** | Holds a reference to the source, offset, and length | Can be created with **O(1)** metadata | Must ensure the source remains alive; may retain a huge buffer in memory; no guarantee of a trailing NUL at the end of the view. |

~~~text
Original buffer: [ A ][ B ][ C ][ D ][ E ][ F ]
                      └───────┬───────┘
View "BCD":           offset = 1, length = 3
                      shares the original data region
~~~

A view may hold only a few metadata fields yet keep an **entire original buffer** of tens of megabytes alive as long as the view continues to reference it. When the source can be mutated or reallocated, a clear contract is required: forbid mutation while views exist, copy the data, use a lifetime management mechanism, or provide an immutable snapshot.

**String interning** is a technique that shares one stored instance across multiple equal strings (such as repeated field names or identifiers). It saves duplicate data but requires a management table, may extend object lifetimes, and does not automatically speed up every string operation.

## 7. Structures Suited for Editing Long Text

Contiguous buffers are advantageous for traversal, searching, or random byte reads; however, if you repeatedly insert/delete in the middle of long text, shifting the tail can be expensive. Several other representations accept extra metadata to reduce data movement.

### 7.1. Gap Buffer: Keeping an Empty Region at the Editing Position

A **gap buffer** maintains a gap in the middle of the buffer. The logical content is the part before the gap **followed by** the part after the gap:

~~~text
Initial logical content: "HELLOWORLD"

buffer: [ H ][ E ][ L ][ L ][ O ][ -- ][ -- ][ -- ][ W ][ O ][ R ][ L ][ D ]
                                       gap

Type "!" right at the gap:
buffer: [ H ][ E ][ L ][ L ][ O ][ ! ][ -- ][ -- ][ W ][ O ][ R ][ L ][ D ]
logic:  "HELLO!WORLD"
~~~

When the cursor stays near the gap and space remains in the gap, insertions/deletions can be very fast. To edit at a distant position, the system must **move the gap** by shifting elements, taking time proportional to the distance moved. When the gap runs out, the buffer must be expanded. Key invariant: **bytes inside the gap are not logical data**; access operations must map logical indices across the gap properly.

### 7.2. Rope: Representing a String as a Tree of Chunks

A **rope** organizes a string via a tree where each leaf typically stores a text chunk. Nodes store length or weight information to locate elements by position:

~~~text
                  [ total 11 units ]
                    /            \
               [ "HELLO" ]    [ " WORLD" ]
                   5               6
~~~

Instead of copying both strings on concatenation, a rope can create a new node joining the two subtrees. Creating the node can be **O(1)** if balancing is temporarily ignored, though keeping tree height bounded and updating metadata may require extra work. On a balanced rope, indexed lookup is typically **O(log n)**, compared to **O(1)** for fetching a byte by index in a contiguous array. Ropes suit large texts with heavy concatenation, splitting, insertion, and deletion.

A rope must also choose its weight unit: **bytes, code units, or code points**. If nodes only store byte counts while an API asks for the k-th grapheme, that metadata alone cannot directly answer the request.

### 7.3. Piece Table: Combining Immutable Data Segments

A **piece table** typically has one buffer holding the original text, one buffer holding newly added text, and a list or tree of "pieces" referencing spans within the two buffers:

~~~text
original = "HELLOWORLD"
add      = "!"

pieces:
 (original, start=0, length=5) -> "HELLO"
 (add,      start=0, length=1) -> "!"
 (original, start=5, length=5) -> "WORLD"

Logical string = "HELLO!WORLD"
~~~

On insertion, the system can simply append data to the `add` buffer and adjust the piece list rather than rewriting all of `original`. Locating the piece containing a position, merging pieces, undo, and maintaining indices still carry costs. With a simple piece list, accessing a distant position may scan many pieces; using a tree with subtree length totals reduces lookup cost at the price of added complexity.

| Representation | Typically favorable operations | Costs to consider |
| --- | --- | --- |
| **Contiguous buffer** | Fast traversal; indexed byte access | Mid-buffer insert/delete shifts many elements; reallocation on growth. |
| **Gap buffer** | Insert/delete near the current cursor | Moving the gap far can cost O(n). |
| **Rope** | Concatenating/splitting/editing long strings by chunks | Tree management, balancing, metadata; indexed access is no longer simple O(1). |
| **Piece table** | Editing, preserving original text references, supporting undo | Position lookup and managing many pieces; exporting the full string must assemble data. |

No representation dominates all others. Chunk count, balancing strategy, encoding, text size, and actual operation frequencies all affect performance.

## 8. Bit Sequences Are a Special Kind of String

When the alphabet is strictly **Σ = {0, 1}**, we have a **bit string**, such as **10110010**. A major distinction lies in the choice of representation:

- **Text** consisting of characters `'0'` and `'1'`: in ASCII/UTF-8, eight symbols occupy eight bytes of data.
- **Packed bit sequence**: each symbol is an actual bit, so eight logical bits fit into a single byte.

~~~text
8 logical symbols:  1 0 1 1 0 0 1 0

ASCII form:  [ '1' ][ '0' ][ '1' ][ '1' ][ '0' ][ '0' ][ '1' ][ '0' ]
                           8 bytes

Bit form:    [ 1 0 1 1 0 0 1 0 ]
                    1 byte
~~~

**The bit-ordering convention must be stated explicitly.** If logical bit 0 is placed at the **most significant bit (MSB)**, the sequence `10110010` yields byte `0xB2`. If logical bit 0 is placed at the **least significant bit (LSB)**, the same indexed sequence yields a different byte value.

### Example: Packing a Bit Sequence in LSB-First Order

Example convention: the logical bit at index `i` resides in byte **i // 8**, at bit position **i % 8** counted from the least significant bit.

~~~python
def pack_bits(bits):
    """Pack logical bit 0 into the least significant bit of the first byte."""
    data = bytearray((len(bits) + 7) // 8)
    for i, bit in enumerate(bits):
        if bit not in (0, 1):
            raise ValueError("Each element must be 0 or 1")
        if bit:
            data[i // 8] |= 1 << (i % 8)
    return bytes(data), len(bits)


def get_bit(data, bit_length, i):
    if not (0 <= i < bit_length):
        raise IndexError(i)
    return (data[i // 8] >> (i % 8)) & 1


bits = [1, 0, 1, 1, 0, 0, 1, 0, 1]
packed, length = pack_bits(bits)
print(packed.hex())                  # 4d01
print(length)                        # 9 logical bits
print(get_bit(packed, length, 8))    # 1
~~~

A 9-bit sequence needs **2 bytes**, totaling 16 bit positions; the last seven positions are **padding bits**, not data. Hence **bit_length** must be stored separately or conveyed via the protocol. Invariant: valid indices are **0 ≤ i < bit_length**, and read operations must never treat padding bits as real elements.

Packing saves nearly eightfold on **symbol data memory** compared to an ASCII `'0'`/`'1'` string for large sequences. In exchange, reading/writing bits requires masking and shifting; mid-sequence insertion may force shifting many bits. AND, OR, XOR, and population count can leverage machine-word operations, making packed bit sequences well suited for status flag sets, bitmaps, and certain indices.

## 9. Operation Costs Depend on Unit and Representation

Let **n** be string length in the **analyzed unit**, **m** be the length of an appended string or search pattern, and **k** be the slice length. In the contiguous-array column, units are assumed fixed-size; in UTF-8, a **byte** is fixed-size, whereas a **code point** spans 1 to 4 bytes.

| Operation | Fixed-unit buffer | Multi-chunk structure or variable-length encoding |
| --- | --- | --- |
| Read unit at index i | **O(1)** after bounds check | Balanced rope lookup is typically **O(log n)**; finding the i-th code point in UTF-8 may require scanning without an index. |
| Read separately stored length | **O(1)** | Also **O(1)** if metadata is kept accurate; does not mean grapheme count is free. |
| Traverse all n units | **Θ(n)** | Must visit n units, plus node/chunk traversal overhead. |
| Concatenate to create a new buffer | **Θ(n+m)** when data must be copied | A rope can just create a join node, plus balancing/metadata update costs. |
| Append m units to a buffer with spare capacity | **Θ(m)** to write data | May append a new chunk depending on the structure. |
| Insert/delete in the middle of buffer | **O(n+m)** in the worst case | Gap buffer is cheap near the gap; rope/piece table avoids full shifting but must locate position. |
| Slice and **copy** k units | **Θ(k)** | A shared view can be created in **O(1)** metadata; materializing it costs Θ(k). |
| Pattern search by trying every position and comparing sequentially | Can be **O(nm)** in the worst case | KMP can search in **O(n+m)** symbols; decoding or auxiliary indexing cost is separate. |

For an array of fixed-size elements of width w, element address is:

\[
\operatorname{ADDR}(A[i])=B+i\,w.
\]

In UTF-8, the i-th code point can occupy 1 to 4 bytes: **a single fixed w cannot be used for all code points**. To fetch the i-th code point, one can scan encoding boundaries from the start or maintain an offset table/auxiliary index (trading off memory and update cost). Accessing the **i-th byte** and accessing the **i-th grapheme** are two different operations.

**A function name alone does not sufficiently specify semantics.** For instance, `substring(start, count)` could count `start` by bytes, UTF-16 code units, code points, or graphemes. When designing APIs, use explicit names/types such as **byte_offset**, **code_point_index**, or **grapheme_range** to prevent position mismatches across systems.

## 10. Structural Invariants and Safety in String Handling

A correct representation must preserve **memory invariants**, **string semantics**, and **encoding** (if the data is declared to be text).

| Invariant | Example | Consequence of violation |
| --- | --- | --- |
| Storage bounds | **0 ≤ length ≤ capacity**; range [0,length) is valid | Out-of-bounds read/write. |
| Termination convention | C string has NUL within allocated bounds | `strlen` scans past the buffer boundary. |
| Length metadata | `length` accurately counts the chosen byte/code unit | Truncated processing or reading garbage data. |
| Valid encoding | Data declared as UTF-8 must form a valid UTF-8 byte sequence | Slicing mid-code-point causes decoding errors. |
| Text edit boundaries | Operation positions align with the defined editing unit | Deleting half a grapheme, splitting combining marks. |
| Sharing and lifetime | Views do not reference freed memory | Dangling pointers or unintended value mutation. |
| Rope/gap buffer | Subtree lengths are accurate; gap is skipped when assembling logical string | Wrong positions or missing text segments. |
| Bit sequence | `bit_length` is accurate; bit order is consistent | Reading padding bits or flipping the wrong bit. |

**Handling invalid data:** when receiving bytes from a network/file, a system needs a clear policy: raise an error, reject, or replace malformed sequences according to purpose. Silently altering text before using it as an identifier can produce unintended behavior.

**Normalization and comparison:** search may require NFC, NFD, case folding, or locale-specific rules. Case conversion is not always a one-to-one mapping; natural lexicographical order is not synonymous with byte order. Keep **exact data comparison** separate from **user-facing text comparison**.

## 11. Choosing a Representation by Application

| Scenario | Operations and requirements | Representation to consider |
| --- | --- | --- |
| **Network data packets** | Preserve `0x00` bytes, read/write by byte offset, know packet size | Byte buffer with length; optionally capacity if assembling packets. |
| **Usernames, product names** | Unicode display, search, comparison with normalization policy | Library Unicode string type; explicitly define code point/grapheme and normalization. |
| **Text editor** | Insert/delete at cursor, undo/redo, long documents | Gap buffer, rope, or piece table. |
| **Large status flag set** | Bit access, AND/OR, popcount | Packed bit sequence with explicit `bit_length`. |
| **Highly repeated keywords** | Store many identical copies, frequent key comparisons | Consider interning or sharing immutable strings. |

Selection process:

1. **Define the symbol:** byte, code unit, code point, grapheme, or bit? What unit does `length` count?
2. **Identify dominant operations:** random read, traversal, search, concatenation, insert/delete, creating views, or bit manipulation?
3. **Choose encoding rules:** UTF-8/UTF-16/UTF-32, ASCII, or binary; must embedded NUL bytes be supported?
4. **Choose memory layout and invariants:** contiguous buffer, length/capacity, view, rope, gap buffer, or piece table?
5. **Compare costs:** read/write time, data movement, extra memory, auxiliary indices, and decoding/normalization overhead.
6. **Test edge cases:** empty strings, very long strings, combining marks, multi-code-point emoji, embedded NUL, malformed encodings, and allocation failures.

No single string type is always optimal. A contiguous buffer can be simple and fast for small, mostly read-only strings; for large documents frequently edited in the middle, chunked structures may be more suitable. **Index unit semantics and correctness** must be clarified before measuring performance.

## 12. Self-Check Exercises

**Exercise 1 — Symbol order.** Over **Σ={0,1}**, how many strings of length 3 exist? Is `010` equal to `100`?

*Answer:* There are **2³ = 8** strings. The two strings differ because the symbols at corresponding positions differ.

**Exercise 2 — Bytes and Unicode.** In Python, what are `len("Aá")` and `len("Aá".encode("utf-8"))`?

*Answer:* **2 code points** and **3 bytes**, respectively; `A` takes 1 byte and `á` takes 2 bytes in UTF-8.

**Exercise 3 — Embedded NUL.** A byte region **['X', 0x00, 'Y']** has 3 bytes. What will C's `strlen` return? Should it be used to measure packet size?

*Answer:* It returns **1**, because it stops at NUL after `X`. To account for all three bytes, length must be stored or passed separately.

**Exercise 4 — Mid-buffer insertion.** A buffer holds 100,000 bytes and we want to insert 10 bytes right at the beginning. How many bytes might an order-preserving contiguous array have to shift? Which structures reduce cost when edits typically occur near a cursor?

*Answer:* Nearly **100,000 bytes** may need shifting, in addition to writing the 10 new bytes. A **gap buffer** makes edits near the gap efficient; a rope/piece table suits other scenarios.

**Exercise 5 — Shared views.** Why can a 10-byte view still cause a program to retain tens of MB of data?

*Answer:* A view may hold a reference to a large source buffer, preventing the entire buffer from being freed.

**Exercise 6 — Bit sequences.** How many bytes at minimum does a packed 9-bit sequence require? Why is `bit_length` needed?

*Answer:* It requires **ceil(9/8) = 2 bytes**. Two bytes provide 16 bit positions, so we must know which 9 bits are logical data and which 7 bits are padding.

**Exercise 7 — Normalization.** Why can two strings consisting of **U+00E1** and **U+0061 U+0301** look identical yet compare unequal by code point?

*Answer:* One string consists of a single code point, while the other consists of two code points. If the application needs to treat them as canonically equivalent under Unicode, both can be normalized to **NFC** before comparison.

---

**Remember:** A string is an **ordered sequence of symbols**; physical representations include **contiguous bytes, counted strings, dynamic buffers, shared views, ropes, gap buffers, piece tables, or packed bit sequences**. When analyzing, always identify the **symbol and index unit**, **encoding**, **invariants**, and **dominant operations**. Those choices determine the time cost, memory footprint, and correctness of the solution.
