# Cost of Repeated Concatenation and the Role of Growing Buffers

When generating a report, writing logs, assembling HTML, or receiving data chunks over a network, programs frequently need to **concatenate multiple segments** into a single string or byte/bit sequence. Concatenation syntax is very concise, yet its cost depends on **how data is stored**. With immutable strings where each concatenation copies the entire prefix, repeatedly appending one character at a time can cost **Θ(n²)** time. With a **growing buffer**, we keep spare space to append directly and only expand occasionally: n single-unit appends can take **O(n)** total time, corresponding to **amortized O(1)** per append.

This lesson sits in the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across **arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs**, emphasizing invariants, operations, and time/space complexity to choose the right structure. Here, the central question is: *why do two ways of producing the exact same final result have drastically different total costs?*

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the cost of concatenating two flat immutable strings and how it differs when repeated many times.
2. Distinguish **size/length** from **capacity**, and state the buffer invariant `0 ≤ length ≤ capacity`.
3. Describe the append path when space remains versus when reallocation is needed, along with the conditions for amortized O(1) per appended unit.
4. Compute total copied data using arithmetic and geometric series; distinguish single-operation complexity from complexity across a sequence of operations.
5. Use `"".join(...)`, `io.StringIO`, `StringBuilder`, `std::string`, and `bytearray` appropriately for each language's model.
6. Distinguish a `"0"/"1"` character string from bits packed into bytes, specifying valid bit count and bit order.
7. Evaluate spare RAM overhead, reallocation time, Unicode, and streaming needs before selecting a representation.

## 2. Know the "Data Unit" You Are Concatenating

**Text strings** store an ordered sequence of elements, yet each language defines length differently. Python `str` handles Unicode text and is **immutable**; Java `String` is also **immutable**, while `String.length()` counts UTF-16 code units. C++ `std::string` is a **mutable** sequence of `char`, usually representing bytes, and can grow its capacity.

Do not equate a "perceived character" with a byte. In UTF-8, Vietnamese letters and emojis can span multiple bytes; a perceived character can also consist of multiple code points. For any concatenation algorithm, specify whether n is the number of **bytes**, **code units**, **code points**, or **elements** that the structure actually stores. When an operation processes one unit in constant time, analysis can be performed in terms of those n units.

A **bit sequence** is a sequence of 0s and 1s, for example:

~~~text
Position: 0 1 2 3 4 5 6 7 8
Bit:      1 0 1 1 0 0 1 0 1
~~~

We can store this sequence as the text string `"101100101"` or as bits packed inside bytes. The first stores **characters** `'0'` and `'1'`; the second uses at least \(\lceil n/8 \rceil\) data bytes for n bits, excluding metadata and spare capacity. Both representations are ordered, yet their access, concatenation, and memory costs differ.

## 3. Cost of One Immutable String Concatenation

### 3.1. Joining Two Segments When a New Flat String Must Be Created

Consider two immutable strings `left = "ABC"` and `right = "XY"`. If concatenation creates a new flat storage region:

~~~text
left:       [A][B][C]
right:      [X][Y]

Result:     [A][B][C][X][Y]
             ^-----------^
              5 new units
~~~

The new content has length a + b when the left string has length a and the right has length b. If each unit must be copied, concatenation takes **O(a + b)** time; the result string requires **O(a + b)** data memory. The old strings remain alive at least until construction of the result finishes. When old data is reclaimed promptly, **peak** memory of a single concatenation remains O(a+b), though many temporary buffers can pressure the allocator and garbage collector.

This is the **flat, copy-on-concat immutable string model**. Some languages or libraries use ropes, shared representations, or custom optimizations; we cannot claim every `+` on every string type copies everything.

### 3.2. Appending Character by Character Causes Repeated Prefix Copying

Syntactic Python example:

~~~python
letters = ["A", "B", "C", "D", "E"]
text = ""

for letter in letters:
    text = text + letter

assert text == "ABCDE"
~~~

In a model where each concatenation creates a new flat copy, the total units created are:

| Append step | String after append | Units created |
| --- | --- | ---: |
| 1 | `"A"` | 1 |
| 2 | `"AB"` | 2 |
| 3 | `"ABC"` | 3 |
| 4 | `"ABCD"` | 4 |
| 5 | `"ABCDE"` | 5 |
| **Total** | | **15** |

For n characters:

\[
1 + 2 + \cdots + n = \frac{n(n+1)}{2} = \Theta(n^2).
\]

Reason: each character near the start of the string can be re-copied across very many subsequent concatenations. The final result has length n, yet **total copy work** grows as n².

Keep distinct:

- **Time for one concatenation** given an existing prefix of length i: O(i) in this model.
- **Time for n concatenations** adding one character each time: Θ(n²).
- **Data memory of the final result**: Θ(n), not n².
- **Memory retaining all intermediate versions**: can be Θ(n²) if the program intentionally stores every copy; if old versions are reclaimed, peak memory is typically O(n).

Some **CPython** versions apply conditional optimizations for certain `s += part` patterns; thus one cannot use the Θ(n²) model to reliably predict measured timings of **every** `+=` loop in Python. Nonetheless, when writing code with predictable performance at scale, use fragment-collecting APIs or buffers instead of relying on special-case optimizations.

### 3.3. Concatenating k Segments Instead of k Characters

If segments have lengths `m_1, ..., m_k`, final length is `L = m_1 + ... + m_k`. Creating a new flat result each time constructs strings whose lengths equal the cumulative prefix up to that point:

\[
T \propto m_1 + (m_1+m_2) + \cdots + (m_1+\cdots+m_k).
\]

When each segment has m units, `L = km` and total work is:

\[
m(1+2+\cdots+k)=\Theta(mk^2)=\Theta(kL).
\]

If k is just two or three, the difference is minor; with hundreds of thousands of segments, prefix re-copying becomes a bottleneck. A single string addition is fine: it is the **repeated usage pattern**, accumulated length, and representation model that create the issue.

## 4. Growing Buffers: Size Differs from Capacity

A **growing buffer** maintains a contiguous data region with two quantities:

- `length` or `size`: number of units **currently belonging to logical data**.
- `capacity`: number of units **currently reserved** in storage.

~~~text
length = 5, capacity = 8

Index:   0   1   2   3   4   5   6   7
       +---+---+---+---+---+---+---+---+
       | A | B | C | D | E |   |   |   |
       +---+---+---+---+---+---+---+---+
       <---- in use ------->
       <----------- reserved -------------->
~~~

Minimal invariant:

\[
0 \le \text{length} \le \text{capacity}.
\]

Slots from `length` to `capacity - 1` are not logical elements yet. Never read a spare slot as a meaningful character just because space was allocated. When using C-style NUL-terminated strings, reserve space for `'\0'` per the API contract; that terminator must also not be confused with logical content.

### 4.1. Appending When Sufficient Space Remains

If appending a segment of length m and `length + m ≤ capacity`:

~~~text
Before:  [A][B][C][ ][ ][ ][ ]  length=3, capacity=7
Segment: [X][Y]                 m=2
After:   [A][B][C][X][Y][ ][ ]  length=5, capacity=7
~~~

The algorithm simply copies m new units into the unused region and increments `length` by m. A, B, C are not copied. Assuming O(1) per unit written, the cost is **O(m)**, and appending one character or byte is **O(1)**.

### 4.2. Appending When Out of Space

If `length + m > capacity`, the buffer needs more room:

~~~text
Before: [A][B][C][D]        length=4, capacity=4
Append: [E][F]              m=2

Illustrative new storage (capacity=8):
        [A][B][C][D][E][F][ ][ ]
~~~

A typical implementation:

1. Compute new capacity **at least** `length + m`, checking size bounds and integer overflow.
2. Allocate new memory; if needed, copy/move the `length` old units.
3. Copy the m new units and update `length` and `capacity`.
4. Free the old region and publish the new state only after allocation succeeds.

Single-append cost in this case is **O(length + m)** if all old data must be moved. An allocator may extend in place in some situations, but that should not be relied upon as a general guarantee.

| Situation | Primary work | Time |
| --- | --- | --- |
| Room for m units | Write m units at the end | **O(m)** |
| Expansion required | May move `length` old units and append m new units | **O(length + m)** worst case |
| Repeated appends with a proper growth policy | Most appends avoid copying the prefix | **O(L + k)** total under assumptions below |

In the last row, k is the number of calls and L is total units appended. Each call may carry constant overhead, so writing O(L+k) is clearer than O(L) when empty-segment calls occur.

## 5. Explaining Amortized O(1) via Geometric Series

### 5.1. Capacity-Doubling Policy

Suppose an array starts empty, initially allocates capacity 1, and **doubles** whenever full:

~~~text
Capacity after expansion: 1, 2, 4, 8, 16, ...
Old elements copied:      0, 1, 2, 4,  8, ...
~~~

To append nine characters, old elements copied across expansions total 0 + 1 + 2 + 4 + 8 = **15**. Plus nine writes of new characters: 24 writes/moves in total in the model. A few appends trigger moving many characters, while most merely write one character.

Over n single-unit appends, total old elements moved are bounded above by a geometric sum less than 2n:

\[
1+2+4+\cdots+2^j < 2n.
\]

Adding n writes of the new elements:

\[
T(n)=O(n)+O(n)=O(n).
\]

The **amortized** cost is \(\frac{T(n)}{n}=O(1)\) per single-unit append.

Amortization is a bound **over the entire sequence of operations**, not an O(1) guarantee on **any single append**. A single expansion can still take O(n). Amortization also does not necessarily involve probability; the O(n) total follows deterministically from the growth strategy.

### 5.2. If Capacity Only Grows by a Fixed Increment

By contrast, if the buffer grows by only one slot whenever full:

~~~text
Capacity:   1, 2, 3, 4, 5, ...
Old copied: 0, 1, 2, 3, 4, ...
~~~

Total old units moved across n appends are:

\[
0+1+2+\cdots+(n-1)=\Theta(n^2).
\]

Therefore, **arithmetic capacity growth with a fixed step** does not yield amortized O(1) in a model that moves contents on expansion. Growing **by a fixed factor greater than 1** bounds total moved elements to O(n), trading off spare reserved space.

### 5.3. Appending Segments of Varying Sizes

When calling append with k segments totaling L units, copying **the new segments themselves** already costs at least O(L). A proportional capacity growth policy that always allocates **at least enough** for the newly appended segment keeps total moved old elements at O(L). Including per-call overhead gives **O(L+k)** total in a unit-cost model.

Do not phrase this as "appending a million-character segment is amortized O(1)": writing a million characters alone takes work proportional to segment size. Amortized O(1) applies **per appended unit** under an appropriate growth policy, not per arbitrary-length segment.

### 5.4. Conditions Under Which the Conclusion Holds

- The buffer maintains `0 ≤ length ≤ capacity` and stays within maximum allocatable size limits.
- Capacity when insufficient expands by a large enough factor; external code does not force repeated shrinking and re-growing after each append.
- Copying/moving one data unit costs O(1) in the model. For objects whose copy costs k, factor k in.
- Allocations can fail. A sound design keeps the old state valid if the new segment cannot be added.
- A runtime may use a growth factor other than 2; doubling is an analytical model, **not** a claim that every library multiplies capacity by exactly 2.

## 6. Python: Collect Segments, Then Join

Python `str` is immutable, while `list` is a dynamic array. To construct a large string from many chunks, collect chunks and join **once**:

~~~python
def build_report(items):
    parts = []

    for index, name in enumerate(items, start=1):
        parts.append(str(index))
        parts.append(". ")
        parts.append(name)
        parts.append("\n")

    return "".join(parts)


result = build_report(["Array", "Stack", "Heap"])
assert result == "1. Array\n2. Stack\n3. Heap\n"
~~~

Analysis in terms of k chunks and total length L:

1. Each `parts.append(fragment)` appends one reference to the list, **amortized O(1)**.
2. `"".join(parts)` builds the output string from the chunks in work proportional to chunk count and total content, **O(k+L)**.
3. Additional memory covers k references in the list and the L-length result region, alongside the memory of the chunks themselves.

When a delimiter goes between elements, `",".join(parts)` or `" ".join(parts)` is cleaner than manually appending delimiters:

~~~python
names = ["Array", "Stack", "Queue"]
assert ", ".join(names) == "Array, Stack, Queue"

numbers = [1, 2, 3]
assert ",".join(str(number) for number in numbers) == "1,2,3"
~~~

`str.join` requires elements to be strings, so convert numbers to strings when needed. We cannot assert the loop below is always O(n²) across all CPython versions due to special optimizations, yet for large n, `join` clearly avoids repeatedly recreating prefixes:

~~~python
# Algorithmically, risks recreating the prefix on every iteration
# when a runtime uses flat immutable string representations.
result = ""
for part in ["A", "B", "C", "D"]:
    result = result + part
~~~

### 6.1. io.StringIO for Sequential Write Interfaces

When processing via write calls, `io.StringIO` is an alternative:

~~~python
from io import StringIO

output = StringIO()

for label, value in [("A", 8), ("B", 10)]:
    output.write(label)
    output.write(": ")
    output.write(str(value))
    output.write("\n")

text = output.getvalue()
assert text == "A: 8\nB: 10\n"
~~~

Call `write` repeatedly and `getvalue()` when the result is needed, rather than calling `getvalue()` after every write and concatenating materialized strings. Internal memory details of `StringIO` are implementation-dependent; do not assume a fixed growth factor from the illustrative model.

### 6.2. You Do Not Always Need to Hold the Entire Result in RAM

If output is huge and consumed sequentially, consider **writing directly to a file or buffered stream**. The program may then avoid holding the entire L-length string in RAM. Total bytes written still carry at least O(L) complexity, yet application buffer memory can stay bounded depending on architecture and API.

## 7. Java: StringBuilder and String

In Java, `String` is immutable; `StringBuilder` allows repeated concatenation over a growing buffer:

~~~java
import java.util.List;

public class TextDemo {
    public static String render(List<String> names) {
        StringBuilder builder = new StringBuilder();

        for (String name : names) {
            builder.append("[");
            builder.append(name);
            builder.append("]");
        }

        return builder.toString();
    }

    public static void main(String[] args) {
        String actual = render(List.of("Array", "Heap"));
        if (!actual.equals("[Array][Heap]")) {
            throw new AssertionError(actual);
        }
    }
}
~~~

Key points:

- `builder.append(part)` writes into spare buffer capacity; when insufficient, it expands.
- `builder.length()` is the number of UTF-16 code units used per the API; `builder.capacity()` is the reserved capacity.
- When expected size is known, `new StringBuilder(estimatedCapacity)` or `ensureCapacity` reduces reallocations. Reserving capacity does not create logical content.
- `toString()` yields the output `String` per the API; avoid calling it after every append just to reassemble from scratch.

Initial reservation example:

~~~java
StringBuilder builder = new StringBuilder(100);
builder.append("Growing");
builder.append(' ');
builder.append("string");

String result = builder.toString();
~~~

Capacity 100 does not mean the initial string contains 100 characters. It simply specifies how many units can fit before expansion must be considered under the implementation's rules.

Some `String` concatenation expressions can be compiled or optimized at runtime by Java into builder calls or equivalent operations. Therefore, when evaluating performance, consider **loop patterns, runtime version, and data types**, rather than drawing conclusions from the mere presence of `+`.

## 8. C++: Mutable std::string

In C++, `std::string` manages a mutable sequence of `char`. Operations `append` and `push_back` add data onto the string object itself. When total length is known ahead of time, `reserve` can be used:

~~~cpp
#include <cassert>
#include <string>
#include <vector>

std::string join_parts(const std::vector<std::string>& parts) {
    std::size_t total = 0;
    for (const auto& part : parts) {
        total += part.size();
    }

    std::string result;
    result.reserve(total);

    for (const auto& part : parts) {
        result.append(part);
    }

    return result;
}

int main() {
    assert(join_parts({"ab", "cd", "ef"}) == "abcdef");
}
~~~

In production code, summing capacities must be checked against integer overflow and `string::max_size()`, especially if segments originate from user input.

Do not confuse:

| C++ std::string | Meaning |
| --- | --- |
| `size()` / `length()` | Number of `char` elements currently in the string |
| `capacity()` | Number of elements the buffer can hold before reallocation |
| `reserve(k)` | Requests capacity for at least k elements; does not increase length |
| `append(part)` | Appends `part` at the end, increasing length |
| `resize(k)` | Changes logical element count to k |

Some C++ standard libraries employ **small string optimization (SSO)** for short strings; capacity growth and allocation policies are not fixed to a single factor across all implementations. When an append triggers reallocation, **old pointers, iterators, or references into the buffer can be invalidated**; never cache `data()` across expansions without respecting invalidation rules.

Language contrast: Python `str` and Java `String` are semantically immutable, whereas C++ `std::string` mutates directly. Identical `+=` syntax does not guarantee identical costs across string types.

## 9. Bytes and Bits: bytearray Instead of Repeated bytes Concatenation

### 9.1. Immutable bytes, Mutable bytearray

In Python, `bytes` is an immutable byte sequence. Looping `packet = packet + chunk` suffers the same prefix-copying problem as immutable strings. When receiving many binary chunks, `bytearray` supports `append` and `extend`:

~~~python
chunks = [b"\x01\x02", b"\x03", b"\x04\x05"]

packet_buffer = bytearray()

for chunk in chunks:
    packet_buffer.extend(chunk)

packet = bytes(packet_buffer)

assert packet == b"\x01\x02\x03\x04\x05"
~~~

Each `extend` of an m-byte chunk must write at least m bytes, taking O(m) time when capacity suffices; total across many appends under proper growth is O(L+k). Call `bytes(buffer)` once when an immutable result is required to avoid taking a full snapshot after every chunk.

### 9.2. Appending Bits Can Be Interpreted Two Ways

For the sequence `1,0,1,1,0,0,1,0,1`:

- Joining characters for display: `"".join("1" if b else "0" for b in bits)` produces `"101100101"`.
- Packing into bytes: the first bit can go into the highest bit of the first byte, giving `10110010` for the first eight bits; the ninth bit goes into the second byte `10000000` with 0 padding.

Packing n bits uses \(\lceil n/8\rceil\) data bytes; a string of n ASCII `'0'`/`'1'` characters occupies n bytes in UTF-8, excluding in-RAM object overhead. Saying "n bits take n bytes" holds only for the *ASCII character representation*, not for packed bits.

### 9.3. Implementing a Growing Bit Buffer in Python

Example using the **MSB-first** convention: the first new bit of each byte has weight \(2^7\), the next \(2^6\), ..., and the last \(2^0\).

~~~python
class BitBuffer:
    def __init__(self):
        self.data = bytearray()
        self.size_bits = 0

    def append(self, bit):
        if bit not in (0, 1):
            raise ValueError("Bit must be 0 or 1")

        offset = self.size_bits % 8
        if offset == 0:
            self.data.append(0)

        if bit == 1:
            self.data[-1] |= 1 << (7 - offset)

        self.size_bits += 1

    def get(self, index):
        if not (0 <= index < self.size_bits):
            raise IndexError("Invalid bit index")

        byte_index = index // 8
        offset = index % 8
        return (self.data[byte_index] >> (7 - offset)) & 1


bits = BitBuffer()
for bit in [1, 0, 1, 1, 0, 0, 1, 0, 1]:
    bits.append(bit)

assert bits.size_bits == 9
assert bits.data == bytearray([0b10110010, 0b10000000])
assert [bits.get(i) for i in range(9)] == [
    1, 0, 1, 1, 0, 0, 1, 0, 1
]
~~~

Appending one bit performs a constant number of shift/mask operations and **at most one byte append**. Backed by a growing `bytearray`, this costs **amortized O(1) per bit** under the standard indexing size model; when `bytearray` expands its storage, a single step may move many existing bytes.

Representation invariants:

1. `size_bits` is the number of **valid** bits, distinct from the maximum bit capacity of allocated bytes.
2. `len(data) == ceil(size_bits/8)` in this model that reserves no empty trailing logical bytes.
3. Every bit from 0 to `size_bits-1` is readable via `get`; padding bits in the final byte are 0.
4. **Bit order** within each byte must be agreed upon by writer and reader.

If you transmit only the two bytes `10110010 10000000` without sending the length, the receiver cannot tell whether there are 9 valid bits or more. Hence **bit-length metadata** or an equivalent framing rule is necessary. **Bit order** within a byte and **byte order** when interpreting multi-byte integers are two separate conventions.

## 10. Complexity Comparison

Let L be the final total data units, k be the number of appends, m be the length of a new segment, and n be the length before appending. The table assumes copying one unit costs O(1).

| Approach | Condition | Time | Memory and notes |
| --- | --- | --- | --- |
| Concatenating n immutable chars, copying prefix each time | 1 char/step, new flat string | **Θ(n²)** total | Result Θ(n); many temporary copies |
| Concatenating k equal segments of length m, copying prefix | L = km | **Θ(kL)** total | Cost grows with iteration count |
| Collecting k segments in a list then `join` | Result built once | **O(k+L)** | O(k) refs and O(L) result, beyond existing chunks |
| Appending m-unit segment to buffer with spare capacity | n + m ≤ capacity | **O(m)** | Does not copy the n existing units |
| Appending m-unit segment when expansion is needed | n + m > capacity | **O(n+m)** worst case | May reallocate and increase peak RAM |
| Appending L units to a proportionally growing buffer | Including expansions | **O(L)** total, **amortized O(1)/unit** | Buffer holds spare slots; total moves O(L) |
| Appending bytes to `bytearray` | k segments, L total bytes | **O(k+L)** | May move buffer on expansion |
| Writing n packed bits | 8 bits/byte, with metadata | **O(n)** total | \(\lceil n/8\rceil\) data bytes, excluding overhead |

These conclusions are algorithmic bounds under the stated models. If each unit is an object with an expensive copy operation, or the program also encodes/decodes and performs I/O, account for those costs separately. Amortized O(1) **does not** guarantee that every individual write is fast.

## 11. Spare Memory, Unicode, and Real-World Latency

### 11.1. Growing Buffers Use Spare RAM

To reduce data movement, buffers typically maintain `capacity > length`. This increases RAM consumption relative to current logical content. Under proportional growth with appends only, capacity stays O(length) during normal growth; if a huge `reserve` is requested or many items are deleted without shrinking, capacity can far exceed length.

During expansion, **old and new regions** may coexist before the old region is reclaimed. Thus peak RAM usage can significantly exceed the final data size. For memory-constrained applications or strict per-write latency budgets, evaluate the O(n) reallocation spike, not just amortized O(1).

### 11.2. Pre-Reserving When Size Is Known

If L units are known upfront, several APIs let you reserve enough space to avoid repeated reallocations:

- Java: `new StringBuilder(estimatedCapacity)` or `ensureCapacity`.
- C++: `std::string::reserve(L)`.
- Python `list`: no standard `list.reserve()`; collect fragments and `join`.
- Python `bytearray`: no general API guarantee that `append` uses a fixed growth factor.

Reserving **does not** create L logical elements. Nor does it make appending L data units O(1): writing L units still takes at least O(L) time.

### 11.3. Unicode Makes Length Units Easy to Misinterpret

For instance, "10 characters long" can differ from UTF-8 byte count or UTF-16 code unit count, especially with combining marks and emojis. If a protocol caps bytes, measure bytes **after encoding**; if truncating text by visible characters, segment Unicode by grapheme cluster instead of slicing bytes arbitrarily.

A growing byte buffer does not automatically ensure concatenated chunks form valid UTF-8. Splitting a multi-byte character mid-sequence leaves individual chunks invalid UTF-8; maintain encoding rules and use a proper streaming decoder/encoder.

### 11.4. Sometimes You Do Not Need to Keep the Whole String

If data is generated for file output, network transmission, or streaming, consider a buffered writer/stream and **emit chunks as they become ready**. This bounds application memory instead of holding the full L-byte string in RAM. I/O time and slow consumers are separate concerns, yet you avoid rebuilding prefixes every step as in flat immutable concatenation.

## 12. Practical Scenarios and How to Choose

### 12.1. Generating a Long Report

A system exports hundreds of thousands of `id,name,score` lines. If a single string result is needed in Python, use list + join or `StringIO`. If writing to a file, prefer sequential writes through a buffered writer.

~~~python
def render_rows(rows):
    pieces = []
    for item_id, name, score in rows:
        pieces.append(f"{item_id},{name},{score}\n")
    return "".join(pieces)


assert render_rows([
    ("001", "An", 8),
    ("002", "Bình", 9),
]) == "001,An,8\n002,Bình,9\n"
~~~

This illustrates basic text assembly. For CSV fields containing commas, quotes, or newlines, use the `csv` library for proper escaping; format correctness is separate from concatenation cost.

### 12.2. Receiving Binary Packet Chunks

When receiving separate data chunks that must form one final `bytes` packet:

~~~python
chunks = [b"\xAA", b"\xBB\xCC", b"\xDD"]
buffer = bytearray()

for chunk in chunks:
    buffer.extend(chunk)

packet = bytes(buffer)
assert packet == b"\xAA\xBB\xCC\xDD"
~~~

`bytearray` acts as the growing buffer, and `bytes(buffer)` takes one immutable snapshot. If the protocol supports streaming, you do not always need to assemble the entire packet before decoding.

### 12.3. Concatenating One Million Characters in the Flat-Copy Model

With n = 1,000,000 characters where each concatenation copies the newly constructed prefix, total copied units are:

\[
\frac{1\,000\,000 \times 1\,000\,001}{2}
= 500\,000\,500\,000
\]

That is over **500 billion unit copies in the model**, even though the final result is only one million characters long. This is a **theoretical analysis**, not a measurement of a specific runtime version. With a doubling growing buffer, total old units moved are under 2n, plus n new units: work scales as **O(n)**.

### 12.4. Switching Requirements to Mid-Text Insertion

If the workload mainly **appends at the end**, a growing buffer is a strong fit. If it **inserts/deletes at the front or middle** of a long string repeatedly, a flat representation must shift O(n) data even with spare capacity. Structures like **ropes** or **piece tables** suit text editors better, trading off metadata, complex operations, and potential flat materialization on export.

Connection to other structures: stacks use dynamic arrays well for push/pop at the end; FIFO queues usually use a deque/ring buffer when popping from the front; binary heaps sit on dynamic arrays yet still need O(log n) sift-up; hash tables rehash in batches; trees and graphs serve relationships quite distinct from text building. **Structure choice begins with the operations to optimize**, not merely the fact that data forms a sequence.

## 13. Common Misconceptions

**Misconception 1 — "It's one `+` operator, so string concatenation is O(1)."** With flat immutable strings, creating the result can copy a+b units, costing O(a+b).

**Misconception 2 — "Every `+=` in Python is guaranteed Θ(n²)."** Some execution paths have optimizations. The Θ(n²) bound applies to the full-prefix-copy model, not as a universal timing prediction for all CPython builds.

**Misconception 3 — "A growing buffer has O(1) append, even for long segments."** Appending m units requires at least O(m). Amortized O(1) applies **per appended unit** under a proper growth policy.

**Misconception 4 — "Amortized O(1) means every single append takes O(1)."** Individual expansion steps can move O(n) existing elements.

**Misconception 5 — "Growing capacity one slot at a time saves space so it's fast."** When every expansion copies all data, +1 growth causes Θ(n²) total work; proportional growth yields O(n), trading spare capacity.

**Misconception 6 — "`join` also loops over many chunks, so it must be Θ(n²)."** `join` can build the output in one pass with work proportional to chunk count and total length.

**Misconception 7 — "`reserve(100)` gives the string 100 characters."** `reserve` preallocates capacity; it adds no logical elements.

**Misconception 8 — "The string `"0101"` stores four bits."** It holds four characters; packed bits in bytes follow separate rules and save storage.

**Misconception 9 — "Two bytes automatically tell you how many valid bits they hold."** The final byte may hold padding; you must store the real bit count or equivalent metadata.

**Misconception 10 — "A character is always one byte."** UTF-8 is variable-length; byte, code point, code unit, and grapheme are not synonymous.

**Misconception 11 — "Once it's O(n), benchmarking isn't needed."** Cache behavior, allocations, peak RAM, encoding, and I/O still heavily impact runtime.

## 14. Applied Exercises with Suggested Answers

### Exercise 1. Counting Total Copied Elements

Append `"A"`, `"B"`, `"C"`, `"D"` sequentially to an empty flat immutable string, creating a full copy each time. How many total units are created? What about n single-character appends?

**Answer:** 1 + 2 + 3 + 4 = **10**. For n appends, total is \(\frac{n(n+1)}{2}=\Theta(n^2)\).

### Exercise 2. Computing Growth Under Doubling

An empty buffer starts at `capacity=0`, initially allocates 1, and doubles when full. After 10 single-character appends, what are `size`/`capacity` and total old elements moved?

**Answer:** `size=10`, `capacity=16`. Expansions occur on appends 1, 2, 3, 5, and 9; total old elements moved are **0+1+2+4+8=15**.

### Exercise 3. Rewriting with join

Given:

~~~python
words = ["growing", "dynamic", "array"]
result = ""
for word in words:
    result += word + " "
~~~

Produce `"growing dynamic array "` with a single `join`.

**Suggested answer:**

~~~python
words = ["growing", "dynamic", "array"]
result = " ".join(words) + " "
assert result == "growing dynamic array "
~~~

### Exercise 4. Analyzing reserve

After `std::string text; text.reserve(1000);`, is the string's logical size 1000? If we need to append 1000 bytes, must we still do O(1000) work to write those bytes?

**Answer:** `size` is still **0**. `reserve` only reserves capacity; writing 1000 bytes still takes O(1000) work, while avoiding reallocations within the reserved range.

### Exercise 5. Choosing Between bytes and bytearray

A program receives thousands of `bytes` chunks and needs one final `bytes` object. Why is accumulating via `bytearray.extend` followed by `bytes(buffer)` typically preferable to looping `result = result + chunk`?

**Hint:** `bytearray` maintains a growing spare buffer so it avoids recopying the entire prefix on each chunk while capacity suffices; `bytes` is materialized only once.

### Exercise 6. Appending Bit Sequences with Padding

Pack `1,0,1,1,0,0,1,0,1` MSB-first with unused bits set to 0. What are the two bytes? What metadata is needed to unpack accurately?

**Answer:** `10110010` and `10000000`. You need the **actual length of 9 bits** and the **MSB-first** convention; the trailing seven `0` bits are padding.

### Exercise 7. Checking Available Capacity

A buffer has `length=6`, `capacity=8`, and must append a 4-unit segment. Is checking `length < capacity` enough before writing?

**Answer:** No. Only two slots remain while four are needed. You must check `length + m ≤ capacity` after checking overflow; here expansion is required before copying.

### Exercise 8. Designing Unbounded Logging

A service continuously generates logs, does not need to keep all of them in RAM, and can write sequentially to a file. Would you use an ever-growing string or a bounded-buffer writer? State key costs.

**Hint:** A bounded-buffer writer avoids RAM growing with total log volume. Still consider I/O throughput, flushing, write errors, and backpressure if the consumer is slow.

## 15. Summary

**Repeated concatenation** is only efficient when data representation matches the access pattern:

- **Flat immutable strings copying the prefix each step:** appending n characters one by one can take **Θ(n²)** total time, even though the final result has length n.
- **Growing buffers:** maintain invariant `0 ≤ length ≤ capacity`; when capacity suffices, appending m units costs O(m); on expansion, worst-case O(length+m). With proportional growth, n unit appends total **O(n)**, or **amortized O(1) per unit**.
- **Language-specific APIs:** use `join` or `StringIO` in Python, `StringBuilder` in Java, `std::string::append` and `reserve` in C++, and `bytearray` for many byte chunks.
- **Packed bit sequences:** a growing byte buffer can store n bits in \(\lceil n/8\rceil\) data bytes, provided bit length is tracked and bit order is agreed upon.

Before choosing a concatenation method, identify the **number of appends**, **segment sizes**, **whether final length is known upfront**, **whether mid-string edits occur**, **whether the unit is bytes or characters**, and **whether the entire output must live in RAM**. Buffer invariants, amortized costs, and memory bounds form the basis of the right choice.
