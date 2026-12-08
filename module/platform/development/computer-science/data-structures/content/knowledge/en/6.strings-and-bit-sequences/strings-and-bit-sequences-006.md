# Substrings: Copying Versus Sharing Storage

> **Module:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Scope:** Building data-structure foundations through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. Learning invariants, operations, and time/space complexity to choose the right structure for each problem.  
> **Chapter:** Strings and Bit Sequences

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **substring that owns a copy** from a **view/slice sharing underlying storage**, and determine the time and memory costs of extracting a substring.
2. Explain **ownership**, **lifetime**, **aliasing**, and the retention of a large buffer due to a tiny substring.
3. Read practical examples in **Python str/bytes/memoryview** and **C++ std::string/std::string_view**, and understand why semantics differ across languages.
4. Distinguish **byte positions, code points, UTF-16 code units, and user-perceived characters**, avoiding bad cuts across Unicode boundaries.
5. Apply the same reasoning to **packed bit sequences**, including slices starting mid-byte, and choose the right storage strategy for the problem.

## 1. A 20-Byte Substring Can Keep a 10 MiB Buffer Alive

Suppose a system reads a 10 MiB log file and only needs to keep a 20-byte session ID from the middle of the file. There are at least two ways to represent the result:

- **Copying:** Allocate new storage containing the 20 bytes; the session ID can outlive the original file buffer after the latter is freed.
- **Sharing:** Store descriptors pointing into a subrange of the original buffer (such as a reference, offset, and length); no 20-byte copy is needed, yet the original buffer must remain valid for the entire lifetime of the view.

~~~text
                     ORIGINAL 10 MiB BUFFER
              +------------------------------------+
              |  ...  | 20 B session ID |  ...     |
              +------------------------------------+
                        /             \
                       /               \
                    COPY               SHARE
                       |                 |
                       v                 v
             +----------------+   +--------------------+
             | 20 owned bytes |   | source, offset,    |
             |                |   | length = 20        |
             +----------------+   +--------------------+
                owns its data       references source buffer
~~~

If you keep very many substrings for fast lookup, **copying** can cost substantial time and memory. Conversely, if you retain only a few tiny substrings long-term, a **view** can prevent a huge buffer from being reclaimed. Same logical result, yet the representation dictates costs and risks.

**Core question:** When writing **substring**, **slice**, or **subview**, does the result actually **own new bytes**, or does it merely **point into existing data**?

## 2. Two Models: Copy and View

### 2.1. Copied Substring

Suppose a source string has n storage units and the substring has k units.

~~~text
Source: [ A B C D E F G H ]
            |-----|
          range [2, 5)

Copy:      [ C D E ]
~~~

In the copy model:

- The result has **independent storage** for the extracted units, barring special API-permitted optimizations.
- Copy creation typically costs **O(k) time** to copy k units and **O(k) space** for result data.
- Freeing or altering management of the source afterward does not invalidate the copied data.
- In return, creating many copies consumes memory and copy bandwidth; for small objects, allocation overhead also matters.

If the copied elements are **object references** rather than raw bytes, slicing a container does not deep-copy the inner objects. This lesson focuses on strings and byte buffers.

### 2.2. Substring as a View

A view can be modeled as a tuple **(source, start, length)** or **(pointer, length)**, depending on the environment:

~~~text
source: [ A B C D E F G H ]
                ^     ^
view:      start=2, length=3

Read view[0] -> source[2] -> C
Read view[1] -> source[3] -> D
Read view[2] -> source[4] -> E
~~~

Once offset and length are known in the API's index unit, creating a view typically takes **O(1) time** and **O(1) metadata**, independent of k. The k units stay in the source; the view **does not own a copy of them**.

However, **O(1) to construct a view does not mean actual memory is O(1)**. Because the view requires the source to stay alive, the entire original container can be retained. In systems without automatic lifetime management, a view pointing into freed memory can also become an invalid reference.

### 2.3. Direct Comparison

| Aspect | Copied substring | Shared storage (view) |
| --- | --- | --- |
| New data for k-unit segment | Typically allocates k new units | Does not copy payload when creating view |
| Creation time | Typically **O(k)** | Typically **O(1)** when only setting offset/length |
| Direct extra memory | **O(k)** | **O(1)** metadata |
| Post-creation dependency on source | Typically independent | Source must remain valid |
| Mutable source | Copied bytes do not change with source | View over mutable memory observes mutations |
| Risk of retaining large source | Typically no | Yes, if the view keeps the source alive |
| Risk of dangling reference | Low for a properly owned copy | Present in environments with non-owning views/unchecked lifetimes |
| Best suited when | Keeping small pieces long-term, independent data needed | Processing many short-lived slices, avoiding copies, source outlives views |

Complexities reflect typical models; specific APIs may apply optimizations such as returning the same object for full-string slices or special representations for empty strings.

## 3. Invariants to Uphold When Representing Substrings

For a slice specified by **start** and **length** over a source of n units:

~~~text
0 <= start <= n
0 <= length <= n - start
end_exclusive = start + length
0 <= start <= end_exclusive <= n
~~~

Writing `length <= n - start` is safer than checking **start + length <= n**, especially in fixed-width integer languages where addition could overflow before comparison.

**Content invariant:** For any j in **0 ≤ j < length**, the j-th element of the view is **source[start + j]** in the declared index unit.

**Lifetime invariant:** If a view points directly into source memory, all reads via the view must occur while that memory remains allocated, accessible, and not invalidated by a reallocation.

**Mutability invariant:** For writable views, updates must obey sharing rules; if an API promises immutability, no mutation through another access path may break that promise.

**Specification must name the index unit:** `start = 3` could mean the **4th byte**, **4th code point**, **4th UTF-16 code unit**, or **4th bit**. These do not always coincide.

## 4. Python str: Slicing Yields a New String Value Under Immutable Semantics

In Python, **str** is an immutable Unicode string. Slicing **text[left:right]** produces a string corresponding to that character range in Python indices:

~~~python
text = "cau truc du lieu"
part = text[4:8]

assert part == "truc"
assert len(part) == 4
assert text == "cau truc du lieu"
~~~

In standard CPython, slicing a proper shorter range allocates substring data, so cost is typically **O(k)** for k code points. Special optimizations exist for certain cases such as full slices or empty strings. **Never use `id` comparisons or `is` to infer memory ownership contracts of `str` slices.**

Because **str is immutable**, users cannot mutate a character at a known index to observe aliasing. The value semantics of `str` keep results independent by content: concatenation, replacement, and slicing yield appropriate string values without mutating the source string.

### Length and Index Units of str

For Python **str**, **len** counts **Unicode code points**, not UTF-8 bytes directly and not necessarily user-perceived characters:

~~~python
composed = "\u00e9"          # é: one code point
decomposed = "e\u0301"       # e + combining acute accent: two code points

assert len(composed) == 1
assert len(decomposed) == 2
assert composed != decomposed  # Not Unicode-normalized

assert len(composed.encode("utf-8")) == 2
assert len(decomposed.encode("utf-8")) == 3
~~~

Thus, when stating length k and copy cost O(k), clarify which unit is being counted; actual Unicode storage bytes depend on runtime representation.

## 5. Python bytes and memoryview: Copy Versus Byte View

For binary data, Python provides two interfaces that highlight the difference directly:

- **bytes** is an immutable byte sequence. Slicing **raw[left:right]** normally yields a `bytes` object holding a copy of the segment (some special cases may be optimized).
- **memoryview** creates a **view** over a buffer supporting the buffer protocol; slicing a 1D unit-stride view typically creates a subview without copying the payload.

~~~python
raw = b"header=OK;tail"

owned = raw[7:9]                    # bytes of b"OK"
view = memoryview(raw)[7:9]         # View over the same two bytes from raw

assert owned == b"OK"
assert view.tobytes() == b"OK"
assert len(view) == 2

# Explicitly create an owned copy from the view when needed:
snapshot = view.tobytes()
assert snapshot == b"OK"
view.release()
~~~

**Key difference:** **owned** already holds the sliced byte sequence; **view** still references the original storage. **view.tobytes()** explicitly creates a `bytes` copy of the view's data in O(k) time and memory.

### Views Over a Mutable Source: Mutations Are Visible

~~~python
buffer = bytearray(b"header=OK;tail")
view = memoryview(buffer)[7:9]

assert view.tobytes() == b"OK"

buffer[8] = ord("X")
assert view.tobytes() == b"OX"  # View sees the same buffer

view.release()
buffer.extend(b"!")            # View released, resizing now allowed
~~~

While a **memoryview** exports memory from a **bytearray**, operations that resize the bytearray (such as `append`/`extend`) are rejected with **BufferError**. This guard prevents buffer reallocation while views still reference it. Not every language provides a similar runtime safeguard.

**Note:** A view sharing a mutable buffer is a case of **aliasing**: two different names can observe or mutate the same underlying data. A `bytes` copy taken before mutation preserves the copied bytes.

### Keeping a Tiny Substring Can Retain a Huge Source

~~~python
def retain_view(payload):
    # Returns a view of the first 16 bytes; keeps payload alive via the view.
    return memoryview(payload)[:16]


def retain_copy(payload):
    # For bytes, slicing a subrange normally creates a result bytes object.
    return payload[:16]


huge = b"x" * (10 * 1024 * 1024)
small_view = retain_view(huge)
small_copy = retain_copy(huge)
~~~

If you delete `huge` while keeping `small_view`, the underlying data referenced by the view must stay alive. Switching to a copy when retaining small slices long-term lets the large source be reclaimed once other references drop.

Do not measure **sys.getsizeof(small_view)** to judge total memory footprint: it does not include the full source buffer kept alive via reference.

## 6. C++: std::string::substr Copies, std::string_view::substr Shares

C++ offers two nearly identically named APIs with contrasting memory contracts:

- **std::string::substr(pos, count)** returns an owning **std::string** containing the substring content; constructing it scales linearly with copied length.
- **std::string_view::substr(pos, count)** returns a non-owning **std::string_view**, typically adjusting only a pointer and length in O(1).

~~~cpp
#include <cassert>
#include <string>
#include <string_view>

int main() {
    std::string source = "abcdef";

    std::string owned = source.substr(1, 3);
    std::string_view whole(source);
    std::string_view shared = whole.substr(1, 3);

    assert(owned == "bcd");
    assert(shared == "bcd");

    source[2] = 'X';          // Mutate one char without changing source length.
    assert(owned == "bcd"); // Owned copy is unchanged.
    assert(shared == "bXd"); // View observes original data.
}
~~~

**std::string_view** does not extend the lifetime of the source **std::string**. The programmer must ensure the source stays alive and its buffer is not invalidated. If the source is destroyed, or a capacity-growing operation reallocates the buffer, an existing view becomes a **dangling view**.

### Bug: Returning a View to a Local Variable

~~~cpp
#include <string>
#include <string_view>

// WRONG: source is destroyed as soon as the function returns.
std::string_view broken() {
    std::string source = "temporary text";
    return std::string_view(source).substr(0, 9);
}

// RIGHT: return an owning copy.
std::string safe() {
    std::string source = "temporary text";
    return source.substr(0, 9);
}
~~~

Never read through the result of **broken()**: it points to memory no longer belonging to a live string. Lifetime checks in other languages, such as Rust's borrow checker, are designed to catch similar errors at compile time.

### When to Use string_view?

String views work well for **read-only parameters**, parsers scanning within a still-live source buffer, or splitting many temporary segments. A `string_view` does not append a trailing **NUL** terminator; therefore, never assume **view.data()** is a C-string ending at **view.size()**. When a C API requires a NUL-terminated string, allocate proper storage and validate contents.

## 7. Go and Rust: The Same Concept Under Different Lifetime Models

### Go: String Slices Often Share Underlying Data

In Go, **string** is an immutable byte sequence, and slice indices in **s[i:j]** are **byte indices**, not automatically Unicode character boundaries. In common Go implementations, a substring can **share backing byte storage** with a large string.

~~~go
package main

import (
    "fmt"
    "strings"
)

func main() {
    large := strings.Repeat("a", 1<<20) // Roughly 1 MiB of bytes.
    sub := large[:10]

    // Explicitly clone when retaining a tiny substring long-term.
    owned := strings.Clone(sub)
    fmt.Println(sub, owned)
}
~~~

**strings.Clone** lets you request an independent string copy (with special cases like empty strings handled per library contract). When keeping a short substring from a huge source, cloning avoids keeping the massive backing array alive solely for that small slice.

Do not assume every slice operation across every runtime version guarantees identical internal layout. What matters is the **contract and implementation behavior of your target environment**.

### Rust: &str Is a Borrowed View

Rust separates **String**, which owns UTF-8 data, from **&str**, which borrows a valid UTF-8 slice. The borrow checker prevents a view from outliving the data it borrows.

~~~rust
fn main() {
    let text = String::from("Xin chào");
    let first: &str = &text[0..3]; // "Xin", valid byte boundary.
    assert_eq!(first, "Xin");

    let owned: String = first.to_owned(); // Copies into an owned String.
    assert_eq!(owned, "Xin");
}
~~~

Slice indices on **&str** in Rust are measured in **bytes** and must lie on valid UTF-8 character boundaries. Slicing mid-code-point panics at runtime; Unicode algorithms must respect this constraint.

## 8. API Comparison: Similar Names Do Not Guarantee Identical Storage

| Language/API | Basic slice unit | Common model |
| --- | --- | --- |
| **Python str[a:b]** | Unicode code point | Immutable `str` value; slicing a subrange normally creates substring content |
| **Python bytes[a:b]** | Byte | Subrange normally copied into new `bytes` |
| **Python memoryview(buf)[a:b]** | Buffer element; typically byte for `B` format | Shared buffer view; must manage source lifetime and mutability |
| **C++ std::string::substr** | `char` element; typically byte of UTF-8 data | Returns owning **std::string** |
| **C++ std::string_view::substr** | `char` element | Non-owning view; caller guarantees lifetime |
| **Go string[a:b]** | Byte | Typically shares backing data in common runtimes; immutable string |
| **Rust &str[a..b]** | Byte at UTF-8 boundary | Borrowed slice; lifetime and UTF-8 boundary checked |
| **Java String.substring** | UTF-16 code unit | Modern Java typically creates an independent substring representation; exact allocation is an implementation detail |
| **JavaScript String.slice** | UTF-16 code unit | Copy vs. share is engine-dependent; do not infer ownership from the name `slice` |

This table guides API selection, **not byte-for-byte allocation guarantees** across every library version. Under tight memory budgets, verify your target runtime's documentation and profile actual code paths.

## 9. Unicode Boundaries: A Substring Can Cut Valid Bytes Yet Break Characters

For Unicode text, distinguish at least four ways to measure positions:

| Unit | Short definition | Consequence |
| --- | --- | --- |
| **Byte** | 8-bit storage unit | UTF-8 characters span multiple bytes; arbitrary cuts invalidate encoding |
| **UTF-16 code unit** | 16-bit unit | Non-BMP characters typically take two code units; cutting inside a surrogate pair leaves an incomplete character |
| **Unicode code point** | One Unicode code value | A user-perceived character can comprise multiple code points |
| **Grapheme cluster** | User-perceived character cluster | Requires Unicode segmentation rules; does not always match code points |

Example:

~~~text
Displayed char:       é
Form 1: U+00E9        -> 1 code point, 2 UTF-8 bytes
Form 2: U+0065 U+0301 -> 2 code points, 3 UTF-8 bytes

Both can appear identical to the user.
~~~

A view measuring offsets in **bytes** must ensure cuts do not land inside a UTF-8 sequence when intended as valid text. An API indexing by code point cannot apply those indices directly to a byte buffer without conversion.

### Example: Slicing Across a UTF-8 Boundary Using Python bytes

~~~python
utf8 = "Việt".encode("utf-8")

# Taking a single byte inside a multi-byte character produces invalid UTF-8.
half = utf8[2:3]
try:
    half.decode("utf-8")
except UnicodeDecodeError:
    pass
else:
    raise AssertionError("Expected invalid UTF-8 segment")

# Slicing by str index does not split code points:
assert "Việt"[2:3] == "ệ"
~~~

Substring correctness goes beyond bounds safety: it requires the right **index unit** and intended **text semantics**.

## 10. Bit Sequences: A View Can Start Mid-Byte

Bit sequences are typically **packed**: one byte holds 8 bits. Thus slicing bits **differs** from slicing bytes.

Assume **left-to-right, MSB-first** bit numbering:

~~~text
Source byte:        1 0 1 1 0 0 1 0     = 0b10110010
Bit index:          0 1 2 3 4 5 6 7

Bit slice [3, 7):         1 0 0 1        = four bits "1001"
~~~

The result **[3, 7)** has four bits. The start position is bit 3, which **does not lie on a byte boundary**. A bit view needs at least:

~~~text
(buffer, start_bit, bit_length, bit_order)

Read bit j:
absolute_bit = start_bit + j
byte_index   = absolute_bit // 8
shift        = 7 - (absolute_bit % 8)    # If MSB-first
result       = (buffer[byte_index] >> shift) & 1
~~~

Keeping the slice as a distinct bit view avoids copying, yet requires tracking **offset and bit order**. Creating a tightly packed byte-aligned copy requires shifting/masking to realign the first bit to offset 0; copying k bits takes **O(k)** bit operations in a bit-by-bit model.

### Python Example: Logical View Over a Packed Bit Sequence

~~~python
class BitView:
    def __init__(self, data, start_bit, bit_length):
        self._bytes = memoryview(data)
        total_bits = len(self._bytes) * 8
        if not (0 <= start_bit <= total_bits
                and 0 <= bit_length <= total_bits - start_bit):
            self._bytes.release()
            raise ValueError("invalid bit range")
        self._start = start_bit
        self._length = bit_length

    def __len__(self):
        return self._length

    def bit_at(self, index):
        if not (0 <= index < self._length):
            raise IndexError("bit index out of range")
        position = self._start + index
        byte_index = position // 8
        shift = 7 - position % 8  # MSB-first.
        return (self._bytes[byte_index] >> shift) & 1

    def release(self):
        self._bytes.release()


source = bytes([0b10110010])
view = BitView(source, 3, 4)
assert [view.bit_at(i) for i in range(len(view))] == [1, 0, 0, 1]
view.release()
~~~

This is a **logical view** with **O(1)** creation cost beyond metadata and `memoryview`; it copies no bits. Each **bit_at** call takes **O(1)**. If the source is a `bytearray` mutated while the view is active, reads through the view reflect the mutations.

**In practice**, bit-sequence libraries may choose LSB-first order, store bits in 32/64-bit machine words, compress runs, or support word-wide operations. API designs must clearly document bit order, trailing-byte padding rules, mutability, and buffer lifetime.

## 11. Risks of Sharing Storage

### 11.1. Unintended Retention of Large Sources

If a view object holds a reference to its source, keeping a tiny substring can **keep the entire source alive**. This is **memory retention**, not necessarily a leak in the sense of unreachable memory: a valid reference path still exists, keeping memory alive longer than intended.

**Mitigation:** When a small result must outlive a large source, explicitly copy the needed segment and drop unused references. Distinguish creating a copy from merely deleting a variable name: the source is only reclaimed once all references or owners are gone.

### 11.2. Dangling Views and Reallocated Buffers

A **non-owning view** such as `std::string_view` does not keep source data alive. Returning a view to a local variable or holding a view across reallocation causes lifetime bugs. In C++, reading a dangling view is **undefined behavior**.

**Mitigation:** Clarify ownership, bound view scopes, and never retain views across operations that invalidate buffers. When lifetimes are complex, prefer returning an owning copy.

### 11.3. Aliasing Over Mutable Sources

Two views pointing into the same `bytearray` observe each other's changes. If one consumer assumes immutable input while another mutates the source, results become timing-dependent.

**Mitigation:** Document read-only vs. writable contracts, copy when a stable snapshot is required, and synchronize concurrent writes.

### 11.4. Sensitive Data Retained Longer Than Expected

Keeping a small view into a large buffer can keep bytes **outside the slice** resident in memory. In applications handling sensitive data, evaluate the lifetime of the entire **original buffer**, not just the sliced substring.

### 11.5. Copying Is Not Always a Deep Snapshot of Complex Objects

For immutable bytes, a byte copy is independent in content. Yet for a container holding **references to mutable objects**, slicing the list copies the outer container while element objects remain shared. Do not transfer "byte slice independence" blindly to every data type named `slice`.

## 12. Choosing Copy or View by Workload

| Scenario | Option to consider | Why |
| --- | --- | --- |
| Parsing a packet within one function while source stays alive | **View** | Avoids allocations and copying temporary slices |
| Storing a 20-byte ID extracted from a 10 MiB file for hours | **Copy** | Prevents retaining a huge buffer for a tiny ID |
| Returning a result out of a scope owning a local C++ buffer | **Copy** or ownership-transfer API | Non-owning views can dangle |
| Viewing a byte region to observe controlled source mutations | **Writable view** | Intentional aliasing with clear synchronization rules |
| Splitting an immutable record into many slices that share the record's lifetime | **View** | Safe sharing when lifetime is bounded |
| Extracting many slices from Unicode text | Depends on index unit and lifetime | Avoid unintended cuts inside code points/graphemes |
| Packed bit sequence needing non-byte-aligned reads | **Bit view** or copy with bit-shift/mask | Plain byte slices cannot express bit offsets |

**Ordered decision checklist:**

1. **Determine the API contract:** Copy or view? What is the index unit? Is immutability guaranteed?
2. **Determine lifetimes:** Does the source remain valid throughout the result's lifetime?
3. **Estimate length ratios:** Source size n versus substring k and retention duration. If k is tiny and n is huge, keeping a view long-term can be costly.
4. **Check mutability and aliasing:** Need a snapshot? Concurrent writes? Operations that reallocate the source?
5. **Evaluate real costs:** Many O(k) copies pressure allocators; many O(1) views can pin large sources and pressure memory.

### Two Costs Not to Conflate

For a k-unit substring from an n-unit source:

~~~text
Copy:
  creation time:    typically O(k)
  new payload data: typically O(k)
  large source:     can be freed once other refs disappear

View:
  creation time:    typically O(1)
  metadata:         typically O(1)
  source kept alive: potentially O(n)
~~~

**The O(1) of a view describes creating the slice descriptor**, not a guarantee that total memory pinned by the reference graph is constant.

## 13. API Design Example: Extracting a Field from a Record

Consider a binary record containing ASCII **user=linh;status=ok**. We want the value **linh** between **user=** and **;**.

~~~python
def user_range(record):
    prefix = b"user="
    start = record.find(prefix)
    if start < 0:
        raise ValueError("missing user field")

    left = start + len(prefix)
    right = record.find(b";", left)
    if right < 0:
        raise ValueError("missing field delimiter")
    return left, right


def extract_user_view(record):
    left, right = user_range(record)
    return memoryview(record)[left:right]


def extract_user_copy(record):
    left, right = user_range(record)
    return bytes(memoryview(record)[left:right])


record = b"user=linh;status=ok"
shared = extract_user_view(record)
owned = extract_user_copy(record)

assert shared.tobytes() == b"linh"
assert owned == b"linh"
shared.release()
~~~

Both functions return the same **byte contents** under different contracts:

- **extract_user_view** returns a view; callers must know the source must outlive the view and mutations (if mutable) affect reads.
- **extract_user_copy** produces an owning `bytes` value; useful when keeping the short string after discarding the original record.

**Locating delimiter boundaries** with `find` may scan the data, so total extraction time **is not automatically O(1)** just because the result is a view. For a record of length n, locating boundaries can take **O(n)**; **constructing the view** once both bounds are known is **O(1)**. Copying adds **O(k)** for k output bytes.

This is a key lesson in data-structure analysis: **separate the cost of locating boundaries from the cost of constructing the substring representation**.

## 14. Common Misconceptions

1. **"Anything named `substring` must copy."** No. APIs may return copies, views, or apply special optimizations; read the contract.
2. **"Slicing is always O(1)."** No. Python list/bytes slicing normally copies; C++ `string_view` slicing returns a view.
3. **"An O(1) view always saves RAM."** No. A tiny view can retain a massive source buffer.
4. **"Immutable strings guarantee substrings are copied."** No. Some runtimes share immutable backing storage.
5. **"Two views with identical contents are independent."** Not necessarily. If both point into a mutable buffer, mutating the source changes both.
6. **"A view is always safe because it carries a length."** No. Length does not guarantee lifetime or pointer validity.
7. **"Character position and byte position are the same."** Only for specific subsets; UTF-8 has multi-byte code points, UTF-16 has surrogate pairs.
8. **"Slicing a bit sequence is like slicing a byte array."** Not when start or end falls mid-byte; you need bit offsets and bit order.
9. **"Shared buffers are always better than copying."** No. Avoiding copies trades off lifetime, aliasing, and memory retention constraints.

## 15. Self-Check

**Question 1.** Given a 10 MiB source file and a 20-byte substring retained long-term, what are the pros and cons of creating a view versus a copy?

**Question 2.** Given `source = b"abcdefgh"` and `view = memoryview(source)[2:5]`, what is the view's content? What relationship does the view retain with `source`?

**Question 3.** Why is returning a `std::string_view` to a local `std::string` inside a function dangerous?

**Question 4.** While a `bytearray` has an active `memoryview`, why are certain operations resizing the `bytearray` rejected?

**Question 5.** An algorithm spends O(n) finding boundaries and then O(1) creating a view. Can the entire algorithm be called O(1)?

**Question 6.** In UTF-8, why can slicing at an arbitrary byte offset produce invalid text? Do Python `str` and Rust `&str` use the same slice unit?

**Question 7.** Given byte `0b10110010` numbered MSB-first from 0 to 7, which bits are in slice `[3, 7)`?

**Question 8.** Give one scenario where you should explicitly copy data out of a view even though copying costs O(k).

**Question 9.** In C++, how do `std::string::substr` and `std::string_view::substr` differ in ownership?

**Question 10.** Suppose two views point into a `bytearray` and one task mutates the third byte. What happens if that byte lies in both views? How can a task needing a stable snapshot avoid interference?

<details>
<summary>Answer Hints</summary>

1. A view avoids copying 20 bytes and is typically O(1) to create, yet can keep the entire 10 MiB source alive. A copy costs O(20) data operations and separate bytes, letting the source be freed once other references disappear.
2. Content is **b"cde"**. The view references `source`'s byte region, so `source` must remain valid while the view is used.
3. The local string is destroyed when the function returns; the non-owning view ends up pointing to invalidated memory.
4. An active view still uses the current buffer address; resizing could move the buffer in memory, so Python rejects the resize.
5. No. Total cost can still be O(n) due to boundary scanning; O(1) applies only to creating the view after boundaries are known.
6. A UTF-8 code point can span multiple bytes; cutting mid-code-point creates an invalid byte sequence. Python `str` indexes by **code point**, whereas Rust `&str` uses **byte offsets at UTF-8 boundaries**.
7. Bits at indices 3, 4, 5, and 6 are **1, 0, 0, 1**.
8. When retaining a tiny ID long-term from a huge buffer, or needing independent data before a mutable source is modified or freed.
9. `std::string::substr` returns an owning string containing the substring; `std::string_view::substr` returns a non-owning view tied to source lifetime.
10. Both observe the mutated byte if both cover that position. Create a `bytes` copy or enforce immutability/synchronization to obtain a stable snapshot.

</details>

## Takeaways

**Substrings with identical content can be represented either as an independent copy or as a view sharing backing data.** Copying typically costs **O(k)** time and space for k extracted units; creating a view is typically **O(1)** yet requires keeping the source valid and can retain an entire n-unit region.

When choosing string and bit-sequence representations, always clarify **index unit**, **boundary invariants**, **ownership**, **lifetime**, **aliasing**, and **memory retention**. Those factors govern time, space, and correctness just like the trade-offs behind arrays, linked lists, hash tables, trees, heaps, and graphs.
