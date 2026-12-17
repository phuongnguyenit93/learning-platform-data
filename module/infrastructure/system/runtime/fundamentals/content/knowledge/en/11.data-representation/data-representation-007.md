# Contiguous Arrays, Strings, and Variable-Size Data

## 1. How Is Data Organized While a Program Runs?

A program frequently processes many values of the same kind, text, data received from a network, or content whose length is only known at runtime. How such data is organized in memory directly affects address calculation, access speed, allocation cost, safety, and data lifetime.

A **contiguous array** places elements in a continuous memory region in sequence. A **string** represents text as a sequence of characters or bytes under an encoding convention. **Variable-size data** is data whose required storage can grow, shrink, or only be known while the program is running.

This lesson belongs to the **Data Representation** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-independent runtimes** module. Runtime here means the runtime of programs and software in general, not belonging to any single programming language. Consequently, the lesson focuses on memory layout and general execution mechanisms; concrete type names, allocation APIs, and memory management rules can vary across platforms.

After this lesson, learners will be able to:

- Explain how contiguous arrays map onto memory addresses.
- Calculate element addresses from base address, index, and stride.
- Distinguish one-dimensional, multi-dimensional, and non-contiguous storage layouts.
- Compare common string representations.
- Distinguish length, capacity, and allocated size of buffers/dynamic arrays.
- Understand capacity growth, reallocation, and their impact on element addresses.
- Identify risks involving bounds, overflow, ownership, lifetime, and fragmentation.

## 2. What Is a Contiguous Array?

A contiguous array is a collection of elements placed in a continuous address region, where elements share the same storage size under the chosen layout. If the first element starts at base address `base`, the second element lies one stride after the first, the third lies two strides after, and so on.

~~~text
Increasing address  ---->

base
  |
  v
+---------+---------+---------+---------+
| element | element | element | element |
|    0    |    1    |    2    |    3    |
+---------+---------+---------+---------+
     stride    stride    stride
~~~

Stride is the byte distance from the start of one element to the start of the next. For fixed-size data types with standard layout, stride usually equals the storage size of an element, including any padding.

### 2.1. Address Calculation Formula

For a 0-indexed array, the address of the element at index `i` can be computed as:

\[
address(i) = base + i \times stride
\]

If the array starts indexing at `L` instead of 0, the general formula is:

\[
address(i) = base + (i-L) \times stride
\]

Example: an integer array has base address `0x1000` and each element occupies 4 bytes. The address of element 3 under 0-based indexing is:

\[
0x1000 + 3 \times 4 = 0x100C
\]

This calculation explains why indexed array access can typically run in constant time: the system computes the address directly from index and stride without traversing preceding elements.

### 2.2. Memory Region Size

With `N` elements and stride `S`, the basic element region capacity is:

\[
size = N \times S
\]

This multiplication must be checked for overflow whenever `N` or `S` comes from input or mutable data. If the result overflows, the program may allocate a region smaller than required and then write out of bounds.

Actual memory consumption may also be affected by alignment, allocator metadata, leading/trailing padding, and allocation mechanisms. The formula above describes the array payload under a simple contiguous layout.

## 3. Why Can Contiguous Arrays Be Fast to Access?

Contiguous arrays have several useful properties:

- **Direct indexed access:** addresses are computed from base, index, and stride.
- **Spatial locality:** when accessing one element, neighboring elements typically sit nearby in memory.
- **Low per-element tracking overhead:** no per-element pointer links are needed as in linked lists.
- **Easy block transfer:** a contiguous region fits copy, read/write, or batch operations well.

CPUs typically bring data into cache in cache lines. If a program iterates sequentially over an array, several subsequent elements may already reside in cache after the first fetch, reducing slower memory accesses.

However, **contiguity does not guarantee every access is fast**. Random access over a massive array can trigger cache misses; multiple threads accessing the same region can contend; large strides or unsuitable layouts can degrade cache efficiency. Performance depends on data size, access pattern, CPU, and memory subsystem.

### 3.1. Contiguous Arrays vs. Linked Lists

| Property | Contiguous array | Linked list |
| --- | --- | --- |
| Layout | Elements lie contiguously by stride. | Each node can sit at a different location and contain links to others. |
| Accessing the i-th element | Typically computed directly from index. | Typically requires traversing preceding nodes. |
| Inserting/deleting in the middle | May require shifting many elements. | May only require updating links once the position is found. |
| Cache locality | Usually good for sequential scans. | Often poorer due to scattered nodes. |
| Overhead | May have reserved capacity and region growth cost. | Extra link fields and per-node allocation overhead. |

No single structure is best for every situation. If random indexed access and sequential scans are needed, arrays generally fit well. If frequent insertions/deletions occur at many positions and node references are already held, linked structures may be more convenient.

## 4. Element Stride, Alignment, and Padding

Element size in an array does not always equal the sum of logical field sizes. A structure may include padding to satisfy alignment. In that case, stride is the distance between two consecutive elements, which can exceed the sum of field payload bytes.

Illustrative example: an element has a 1-byte field and a 4-byte field, where the second field requires 4-byte alignment:

~~~text
Offsets within one element:
0       : field A (1 byte)
1..3    : padding (3 bytes)
4..7    : field B (4 bytes)

Illustrative total size / stride: 8 bytes
~~~

If the array holds 10 elements, the basic data region needs `10 × 8 = 80` bytes. The address of element `i` is computed using an 8-byte stride, not 5 bytes.

In some systems, arrays can have custom strides—such as a region holding cache-line-aligned records or a sliced matrix. Therefore, when handling binary data, use the exact stride specified by the format or API.

## 5. Multi-Dimensional Arrays

A two-dimensional array can be thought of as rows and columns, yet when placed in linear memory, the system must define a storage order.

### 5.1. Row-Major

In **row-major** layout, elements of the same row lie contiguously, followed by the next row. This is a common convention:

~~~text
2 x 3 Matrix:

[ a00  a01  a02 ]
[ a10  a11  a12 ]

Memory:
a00, a01, a02, a10, a11, a12
~~~

With 0-based indexing, column count `C`, and element stride `S`, the address at row `r` and column `c` is:

\[
address(r,c) = base + (r \times C + c) \times S
\]

### 5.2. Column-Major

In **column-major** layout, elements of the same column lie contiguously before moving to the next column:

~~~text
2 x 3 Matrix:

[ a00  a01  a02 ]
[ a10  a11  a12 ]

Memory:
a00, a10, a01, a11, a02, a12
~~~

With `R` as the row count:

\[
address(r,c) = base + (c \times R + r) \times S
\]

### 5.3. Traversal Patterns Affect Performance

If data is stored row-major, traversing row by row usually exploits locality better than traversing column by column. For column-major, the opposite generally holds.

| Layout | Usually favorable sequential traversal |
| --- | --- |
| Row-major | Advance column first, then move to the next row. |
| Column-major | Advance row first, then move to the next column. |

This is why algorithms with identical asymptotic complexity can perform differently when loop order is swapped. Furthermore, a "multi-dimensional array" in a given runtime might be a single contiguous block, or an array of references to separate row/sub-regions. Physical layout cannot be deduced solely from 2D indexing syntax.

## 6. Fixed-Size Arrays and Resizable Arrays

A fixed-size array has an element count determined when creating the container or defining the data structure. A dynamic array allows the element count to change at runtime.

| Property | Fixed-size array | Dynamic array |
| --- | --- | --- |
| Element count | Constant over the container's lifetime. | Can grow or shrink. |
| Capacity | Determined upon creation. | Can grow according to allocation policy. |
| Adding past available space | Cannot add without creating a new region. | May need to allocate a larger region and move data. |
| Element addresses | Usually stable over container lifetime. | Can change upon reallocation. |
| Management overhead | Simpler when size is known. | Must track length/capacity and growth policy. |

Dynamic arrays are commonly implemented using a contiguous region with spare capacity. When the element count exceeds capacity, the runtime or library allocates a new region, copies/moves elements, and updates the base address.

## 7. Length, Capacity, and Allocated Size

These three concepts are often confused:

- **Length:** the number of valid elements currently held by the structure.
- **Capacity:** the number of elements that can fit in the allocated region before needing expansion.
- **Allocated size:** the actual number of bytes reserved for the data region, which may include spare space and overhead depending on how it is measured.

Example:

~~~text
Dynamic array:

Length   = 5 elements
Capacity = 8 elements

+----+----+----+----+----+----+----+----+
| 10 | 20 | 30 | 40 | 50 | -- | -- | -- |
+----+----+----+----+----+----+----+----+
  <---- elements in use ---->
  <----------- capacity region ---------->
~~~

The first five slots hold valid elements; the remaining three slots are spare capacity. They do not necessarily hold meaningful data and must not be treated as valid elements while length remains 5.

When appending a sixth element, the structure can use the spare slot without reallocating. When appending a ninth element, expansion is required if current capacity is 8.

## 8. Dynamic Array Expansion and Reallocation

When a dynamic array runs out of capacity, the system can:

1. Compute a new capacity per the growth policy.
2. Request the allocator for a sufficiently large new region.
3. Copy or move active elements into the new region.
4. Update the base address and capacity.
5. Free the old region if permitted by the allocator and ownership model.

~~~mermaid
flowchart TD
    A["Current array<br/>length = capacity"]
    B["Request to add element"]
    C["Compute new capacity"]
    D["Allocate new memory region"]
    E["Move existing data"]
    F["Update base and capacity"]
    G["Continue adding element"]
    A --> B --> C --> D --> E --> F --> G
~~~

Not every expansion strictly requires moving data: an allocator may grow a region in-place if adjacent space is available. Nevertheless, programs must assume addresses can change unless the API guarantees address stability.

### 8.1. Capacity Growth Strategies

A common strategy is multiplicative growth, such as roughly doubling the old capacity. When capacity grows geometrically, appending one element usually has small cost, while rarer expansions copy many elements.

Under geometric growth, appending at the end typically achieves **amortized O(1)** cost over a long sequence of operations, even though an individual append may take O(n) when moving `n` elements. The exact growth factor is not fixed; it is a runtime/library decision balancing spare memory against allocation frequency.

### 8.2. Addresses and References Can Be Invalidated

If an array moves to a new region, pointers/references to elements in the old region may become invalid. This is especially important when:

- A component holds an element address across an array expansion.
- A buffer is shared with a device or external API.
- A slice/view points into the old data region.
- Another thread is reading data while a first thread alters capacity.

After any operation capable of reallocating, obtain fresh addresses/references per the API contract. Do not cache an element address assuming it lasts forever.

## 9. What Kind of Data Is a String?

Strings represent text, yet in memory they can be organized in various ways. Distinguish:

- **Byte:** unit of storage.
- **Code unit:** encoding unit of a character encoding.
- **Code point:** Unicode code point representing a value in the code space.
- **Grapheme cluster:** sequence of characters a reader usually perceives as a single visible character.

In UTF-8, a single code point can be encoded using 1 to 4 bytes. Thus, a string's byte count does not necessarily equal its code point count or visible character count. One displayed character can also consist of multiple combining code points.

For example, a string with 5 code points is not necessarily 5 bytes long in UTF-8. When computing offsets, network payloads, or buffer sizes, clarify whether you are measuring bytes, code units, code points, or graphemes.

## 10. Common String Representations

### 10.1. Sentinel-Terminated Strings

A common representation stores a contiguous sequence of bytes and uses a special value to mark the end, such as byte 0 (NUL):

~~~text
'C'  'a'  't'  NUL
43   61   74   00   (illustrative hex)
~~~

With this approach, length is usually found by scanning up to the sentinel. An advantage is needing no separate length field when the sentinel convention holds; disadvantages are O(n) length lookup and the fact that binary data can contain the sentinel value itself.

If byte 0 can appear inside content, NUL-terminated strings cannot directly represent arbitrary data without escaping or another framing layer. This is why **text strings** must be distinguished from **general byte buffers**.

### 10.2. Length-Prefixed Strings

Another approach stores explicit length alongside the content:

~~~text
+--------+-----------------------------+
| length | bytes                       |
+--------+-----------------------------+
|   3    | 43 61 74                    |
+--------+-----------------------------+
~~~

Length can reside in a header, object metadata, or a dedicated field. This allows content to include byte 0 and provides constant-time length lookup when the length field is readily available.

In return, any content modification must keep `length` accurate; when receiving external data, verify that `length` does not exceed actual capacity and does not overflow offset calculations.

### 10.3. Pointer, Length, and Capacity

A mutable string or dynamic buffer descriptor may consist of:

~~~text
descriptor:
    data_pointer -> byte region
    length       -> bytes in use
    capacity     -> allocated region size in bytes
~~~

This is a common conceptual representation for mutable strings/buffers. The descriptor can live separately from the byte region. When the byte region is reallocated, `data_pointer` must be updated; `length` and `capacity` invariants must also be maintained.

### 10.4. Slices or Views

A slice/view describes a segment of an underlying data region, typically comprising a starting address and length, sometimes with stride or extra metadata. It avoids copying content when only inspecting part of a string or array.

In return, a view normally depends on the lifetime of the underlying data region. If the original region is freed, mutated, or reallocated, the view may become invalid or observe changed content. A view does not inherently own the data it references.

## 11. Text Strings and Encoding

A byte sequence can only be decoded accurately into text when the encoding is known. If the sender encodes UTF-8 while the receiver decodes under another encoding, content can be garbled even though every byte arrived intact.

### 11.1. Byte Length Differs from Character Count

Conceptual examples:

| Content | Code points | UTF-8 bytes |
| --- | ---: | ---: |
| A | 1 | 1 |
| é (single code point form) | 1 | 2 |
| € | 1 | 3 |
| A symbol outside BMP | 1 | 4 |

An accented character can also be represented by a base character plus combining marks, i.e., multiple code points. Therefore, even code point count does not always equal visible character count.

When slicing strings by byte offset, avoid cutting in the middle of a multi-byte encoded sequence if the goal is preserving valid text. When enforcing input length limits, specify clearly whether the limit applies to bytes or visible characters.

### 11.2. Null Bytes and Binary Data

A byte buffer can contain any value from 0 to 255. If you pass a binary buffer to a NUL-terminated string API, a 0 byte in the middle of the data will be mistaken for the end marker. Use APIs taking explicit lengths for binary data.

An image file, network packet, or encrypted region should not be treated as a text string merely because it resides in a contiguous byte region. **Logical data type and byte storage layout are two distinct concepts.**

## 12. Variable-Size Data

Many kinds of data have sizes known only after receiving input or processing:

- Variable-length file contents.
- User-entered strings.
- Network packets and payloads.
- Query result lists.
- Decompression or decoding buffers.
- Images whose dimensions come from input metadata.
- Nested structures with varying element counts.

A program can allocate memory dynamically on demand, use pre-sized pools/arenas, or process data incrementally (streaming) without holding the entire content in RAM.

### 12.1. Heap and Allocators

In heap-based models, the runtime or memory-management library requests an appropriately sized region from an allocator. The allocator tracks allocated and free regions, fulfills allocation/deallocation requests, and may maintain its own metadata.

The size requested by the application does not necessarily equal the exact physical footprint reserved by the allocator. Allocators may round up to size classes, alignment, or metadata; large allocations may use separate mechanisms. Thus, payload byte count and actual memory usage can differ.

### 12.2. Arenas, Pools, and Lifetime-Scoped Regions

Beyond per-object allocation, some runtimes use:

- **Arena/region:** allocate many objects from one region; free the entire region when a phase finishes.
- **Object pool:** reuse similarly sized blocks to reduce repeated allocation cost.
- **Ring buffer:** a contiguous region used circularly, suited to sequential data streams with producer/consumer rules.
- **Streaming/chunking:** process data in small chunks, avoiding holding huge payloads in memory simultaneously.

These techniques can reduce overhead and fragmentation in suitable workloads, yet require precise lifetime and capacity bounds management. For instance, data allocated in an arena normally cannot be freed individually if the arena only supports bulk release.

## 13. Growing Buffers and Stream Processing

A buffer receiving network data may not know the total size upfront. Several strategies exist:

| Strategy | How it works | Trade-offs |
| --- | --- | --- |
| **Pre-allocate to limit** | Allocate a region with known max capacity. | Simple, yet can waste memory or reject data exceeding the limit. |
| **Incremental growth** | When nearly full, allocate a larger region and move data. | Flexible, yet incurs reallocation cost and can invalidate pointers/views. |
| **Chunked buffer** | Store data across multiple separate blocks. | Avoids moving all data, yet sequential access/reassembly is more complex. |
| **Streaming** | Process pieces and release or forward them. | Reduces RAM usage, yet algorithms must support streaming and partial state. |

Do not let buffers grow unboundedly based on external sender input. Enforce size limits, length checks, timeouts, and overflow policies to prevent memory exhaustion.

### 13.1. Ring Buffers

A ring buffer uses a fixed region and two logical positions typically called head/tail. When a pointer reaches the end of the region, it wraps back to the beginning if space remains per queue rules.

~~~text
Ring buffer region:
+----+----+----+----+----+----+
| A  | B  | C  |    |    |    |
+----+----+----+----+----+----+
  ^              ^
 tail           head

Upon reaching the end, the next position wraps to the start of the region.
~~~

Ring buffers are useful for sequential streams such as packet reception, audio, or events. With multiple producers/consumers or multiple threads, synchronization and full/empty disambiguation rules are required; having `head` and `tail` indices alone does not guarantee concurrency safety.

## 14. Ownership, Lifetime, and Data Addresses

When data is dynamically allocated or referenced by multiple components, you must know **who is responsible for managing the memory region** and **how long the memory region remains valid**.

- **Ownership:** which component is responsible for owning and freeing the data.
- **Lifetime:** the duration during which the data region remains valid to access.
- **Borrow/reference/view:** referencing data without necessarily owning it.
- **Reallocation:** replacing the storage region, which can change the base address.

Common issues:

| Bug | Meaning |
| --- | --- |
| **Memory leak** | Memory region no longer needed is never freed or reclaimed. |
| **Use-after-free** | Accessing a memory region after it has been freed/reused. |
| **Dangling pointer/view** | Reference persists while the target region is no longer valid. |
| **Double free** | Same region is freed multiple times in a model requiring freeing once. |
| **Buffer overrun/underrun** | Writing or reading past the valid data region boundaries. |
| **Data race** | Multiple threads access shared data without proper synchronization, with at least one write. |

An API returning a view into a dynamic array can be very efficient by avoiding copies. However, if an append triggers reallocation, the old view may become invalid. API contracts must clearly state when references are invalidated.

## 15. Overflow and Bounds Checking for Variable Data

When calculating buffer sizes, offsets, or element counts, verify both multiplication and addition:

~~~text
bytes = element_count * element_size
end   = start_offset + bytes
~~~

Both operations can overflow. If `bytes` wraps to a smaller value, allocation under-allocates; if `end` overflows, a naive check `end <= buffer_size` can produce the wrong answer.

A general check pattern:

~~~text
if element_size != 0 and element_count > MAX / element_size:
    reject because size exceeds limit
else:
    bytes = element_count * element_size

if start_offset > buffer_size or bytes > buffer_size - start_offset:
    reject because access region exceeds bounds
~~~

This is language-independent pseudocode. Use appropriate numeric types, handle negative values if applicable, and determine `MAX` from the actual storage type.

For external strings and payloads, check:

- Whether declared length matches the actual bytes received.
- Whether resource or protocol limits are exceeded.
- Whether any byte/code point conversions skew offsets.
- Whether a required sentinel terminator is present.
- Whether empty data, huge data, or mid-stream truncation is handled.

## 16. Memory Fragmentation and Allocation Impact

**External fragmentation** occurs when total free memory is large enough, yet split into scattered small gaps with no single contiguous gap large enough for a contiguous allocation request. **Internal fragmentation** is unused capacity inside an allocated region, e.g., due to size-class rounding or alignment.

A contiguous array requires one sufficiently large region at a single point in time. If the heap is fragmented, the allocator may fail to find a suitable contiguous region even when total free memory looks plentiful. A dynamic array may need to allocate a new region and move data; if no new region can be allocated, expansion fails.

Risk mitigation depending on workload:

- Use pools/arenas for objects with similar lifetimes.
- Reuse buffers instead of repeatedly allocating and freeing.
- Use chunked storage if a single contiguous region is not required.
- Limit sizes and counts of concurrently live data.
- Stream data rather than holding huge payloads in RAM.
- Measure fragmentation and allocation latency in the actual environment.

Not all allocators are affected identically; allocators use size classes, slabs, arenas, or dedicated large-region mechanisms. Fragmentation depends on allocation/free patterns and the memory management implementation.

## 17. End-to-End Example: Receiving and Processing a Message

Suppose a service receives variable-length messages over a network:

1. The receiver reads the header to obtain the declared payload length.
2. The system verifies whether length fits within allowed limits and size calculations do not overflow.
3. A buffer with adequate capacity is allocated or acquired from a pool.
4. Data is read into the buffer; with streaming, individual chunks can be processed immediately.
5. Text sections are decoded per the agreed encoding; binary sections are processed per the byte format.
6. If data must outlive the current buffer lifetime, the application copies or transfers ownership per contract.
7. After processing, the buffer is reused or freed appropriately.

~~~mermaid
flowchart TD
    A["Receive header and length"]
    B["Check bounds / overflow"]
    C["Allocate or acquire buffer"]
    D["Read payload in bytes/chunks"]
    E["Validate format and encoding"]
    F["Process data"]
    G["Transfer ownership / retain result if needed"]
    H["Reuse or free buffer"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

If the length declared by the sender exceeds limits, the service should reject or handle it per policy rather than allocating unboundedly. If the payload is UTF-8, string slicing must respect encoding boundaries; if the payload is binary data, byte 0 is not an end marker unless specified by the format.

## 18. Common Misconceptions

**"Multi-dimensional arrays are always one contiguous region."** No. Some runtimes represent them as a contiguous block, while others use arrays of references to separate rows/sub-regions.

**"A dynamic array has length equal to capacity."** No. Length is the count of valid elements; capacity is how many elements can be held before needing expansion.

**"Append never changes addresses."** No. When reallocation is needed, the data region may move to a new address.

**"One character is always one byte."** No. Encodings like UTF-8 use variable byte counts; one visible character can also comprise multiple code points.

**"NUL-terminated strings can hold any arbitrary bytes."** No. Byte 0 typically marks termination, so embedded NULs cannot be represented directly without another convention.

**"If there is enough total RAM, a large contiguous array can always be allocated."** No. Fragmentation, address space limits, quotas, and allocator policies can cause requests to fail.

**"A view/slice owns the data it references."** Not necessarily. Views can depend on the original region's lifetime and become invalid once freed or reallocated.

**"Checking `length <= buffer_size` is enough."** Insufficient if `length` was computed from overflowing multiplication/addition or if offsets fall outside valid bounds.

## 19. Self-Check Scenarios

**Scenario A — Address calculation.** An array starts at `0x2000` with stride 8 bytes and 0-based indexing. Where is element at index 5? **0x2000 + 5 × 8 = 0x2028.**

**Scenario B — Length and capacity.** A buffer has length 120 bytes and capacity 256 bytes. How many bytes hold valid data and how many are spare? **120 bytes in use, 136 bytes spare.**

**Scenario C — Dynamic array expansion.** A component holds a pointer to the second element. After an append triggers reallocation, is the old pointer guaranteed to stay valid? **No.** Follow the API contract and re-acquire the address/reference after expansion.

**Scenario D — UTF-8.** A string has 4 code points yet uses 9 bytes. Is there a contradiction? **No.** UTF-8 uses 1–4 bytes per code point; byte count differs from code point count.

**Scenario E — Network buffer.** A header declares 4 billion elements of 8 bytes each. Why should you not immediately multiply and allocate? **Multiplication can overflow or exceed resource limits; validate domain and limits first.**

**Scenario F — Two-dimensional array.** A row-major matrix has 4 columns. When scanning sequentially, which element is typically adjacent in memory: the next element along the row or along the column? **The next element by column within the same row.**

**Scenario G — Fragmentation.** Total free memory is 100 MiB, yet no contiguous gap exceeds 4 MiB. Can a 20 MiB contiguous array request fail? **Yes.** Total free space does not guarantee a sufficiently large contiguous region.

## 20. Key Takeaways

**Contiguous arrays** use a base address and stride to locate elements; contiguous layout supports indexed access and data locality. **Strings** are text data with representation and encoding rules; byte length does not necessarily equal code point or visible character count. **Variable-size data** requires managing length, capacity, allocation, reallocation, and lifetime.

When designing or analyzing a runtime, check address formulas, stride, alignment, bounds, overflow, encoding, ownership, and lifetime. When data is large or changes frequently, consider pools, chunked buffers, ring buffers, or streaming. These principles apply to programs and software in general, independent of programming language.
