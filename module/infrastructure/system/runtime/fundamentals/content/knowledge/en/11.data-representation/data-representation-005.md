# Alignment, Padding, and Data Structure Layout

## 1. Why Does the Same Data Occupy More Bytes Than Expected?

When a program stores multiple data fields side by side, we often picture those fields placed tightly together in memory. In reality, the system may insert bytes that carry no business value between fields or at the end of a structure. Those bytes are called **padding**. They commonly appear to satisfy **alignment**, enabling the CPU and runtime to access data within architectural and ABI constraints.

For example, a structure has a 1-byte field, followed by a 4-byte integer field and an 8-byte floating-point field. If the fields must be aligned to 1, 4, and 8 bytes respectively, the memory layout may require gaps between them. The total size of the structure can therefore exceed the sum of its field sizes.

This lesson belongs to the **Data Representation** chapter of the **RUNTIME_FUNDAMENTALS** module, which explores the runtime of programs and software in general, independent of programming language. We focus on how data is laid out in memory, why alignment and padding occur, their effects on performance and compatibility, and how to inspect and design suitable structures.

| Term | Meaning |
|---|---|
| **Alignment** | Requirement or property regarding the starting address of data; e.g., 8-byte alignment usually means the address is divisible by 8 |
| **Padding** | Pad bytes inserted to satisfy alignment or layout rules |
| **Member offset** | Offset measured from the start of a structure to a field's location |
| **Structure layout** | How fields and padding are arranged in a memory region |
| **Alignment requirement** | Alignment level that must be satisfied for a type or object |
| **Array stride** | Byte distance from one element to the next in an array |
| **ABI** | Binary convention specifying how data, function calls, and software components interact |

**The sum of field sizes does not necessarily equal the structure size.** Actual size and alignment depend on architecture, ABI, compiler, build options, and type properties.

## 2. What Is Alignment?

### 2.1. Aligned Addresses

A data region is aligned to `A` bytes when its starting address is a multiple of `A`. For example, if an object requires 8-byte alignment, addresses like `0x1000`, `0x1008`, and `0x1010` satisfy the requirement; `0x1004` does not.

This condition can be expressed as:

\[
address \bmod A = 0
\]

Here, `A` is typically a positive integer defined by platform conventions. Alignment does not state what value the data holds or how many bytes it spans; it specifies **the condition that the starting address of the data must satisfy**.

### 2.2. Why Does Hardware Care About Alignment?

CPUs and memory subsystems process data along specific units and datapaths. Aligned access can help:

- Simplify decoding and execution of load/store instructions.
- Avoid accesses that span two data units or two cache lines.
- Satisfy requirements of specific instructions or architectures.
- Support atomic operations within defined alignment limits.
- Improve vector/SIMD data access efficiency on platforms with corresponding requirements.

Not all CPUs handle unaligned access identically. Some architectures support unaligned loads/stores in many cases; some instructions or architectures require strict alignment and raise a fault if violated. Even when supported by the CPU, unaligned access can be slower, especially when data crosses word, cache line, or memory page boundaries.

### 2.3. Type Alignment and Object Alignment

A data type can have a default alignment specified by the ABI. When creating an object of that type, the compiler/runtime must place it at a location satisfying the required alignment. If the object is a member of a structure, the structure layout must ensure the member's position also meets its requirement.

Common examples on some 64-bit ABIs:

| Illustrative type | Typical size | Typical alignment |
|---|---:|---:|
| Byte/character | 1 byte | 1 byte |
| 32-bit integer | 4 bytes | 4 bytes |
| 64-bit integer | 8 bytes | 8 bytes |
| 64-bit float | 8 bytes | 8 bytes |

These are only common examples, **not a mandatory size/alignment table across all systems**. Some ABIs align 64-bit types differently, and vector types can require much larger alignment.

## 3. Where Does Padding Appear?

Padding usually takes two forms in structures:

1. **Internal padding:** pad bytes between two members so the next member starts at an appropriately aligned address.
2. **Tail padding:** pad bytes at the end of a structure so the total size of the structure satisfies the structure's own alignment, which is especially critical when forming arrays of structures.

### 3.1. Example with Internal Padding

Suppose an illustrative ABI specifies:

- `byte`: size 1, alignment 1.
- `int32`: size 4, alignment 4.
- `float64`: size 8, alignment 8.

For the structure:

~~~text
Record:
    byte    flag
    int32   count
    float64 value
~~~

The layout may be:

~~~text
Offset  Size        Content
0       1           flag
1..3    3           internal padding
4..7    4           count
8..15   8           value
-------------------------------
Total               16 bytes
~~~

The `count` field starts at offset 4 and `value` at offset 8, both meeting the assumed alignment. Without the 3 pad bytes after `flag`, `count` would begin at offset 1 and fail 4-byte alignment.

### 3.2. Example with Tail Padding

~~~text
SmallRecord:
    float64 value
    byte    flag
~~~

Assuming `float64` has alignment 8 and `byte` has alignment 1, the layout may be:

~~~text
Offset  Content
0..7    value
8       flag
9..15   tail padding
--------------------
sizeof(SmallRecord) = 16
alignment           = 8
~~~

The two fields occupy only 9 bytes, yet the structure can occupy 16 bytes. Tail padding ensures that when the next element in an array is placed at offset 16, its `value` field remains 8-byte aligned.

### 3.3. General Layout Calculation Rule

A simple layout algorithm can be visualized as:

1. Start at offset 0.
2. For each field in declaration order, round the current offset up to a multiple of the field's alignment.
3. Place the field at that offset.
4. Advance the offset by the field's size.
5. After the last field, round the total size up to the structure's alignment.

The round-up function:

\[
align\_up(x, A) = \left\lceil \frac{x}{A} \right\rceil \times A
\]

For ordinary structures, the structure's alignment is usually at least the largest alignment among its members, though packing attributes, ABIs, and special types can alter this rule.

**This is a conceptual model to understand padding, not a universal algorithm for every ABI.** Compilers must also consider base types, bit-fields, nested aggregates, explicit alignment, packing, and specialized rules.

## 4. Member Order Affects Structure Size

If fields have different alignments, declaration order can change the number of padding bytes. Consider two designs with the same fields:

~~~text
Layout A:
    byte    flag
    float64 value
    int32   count

Layout B:
    float64 value
    int32   count
    byte    flag
~~~

Assuming alignments of 1, 8, and 4 respectively:

| Field | Layout A: offset | Layout B: offset |
|---|---:|---:|
| `flag` | 0 | 12 |
| `value` | 8 | 0 |
| `count` | 16 | 8 |
| Hypothetical struct size | 24 bytes | 16 bytes |

Layout illustration:

~~~text
Layout A (24 bytes):
0       flag
1..7    padding
8..15   value
16..19  count
20..23  tail padding

Layout B (16 bytes):
0..7    value
8..11   count
12      flag
13..15  tail padding
~~~

With the same fields and the same assumed ABI, placing fields with larger alignments first can reduce padding. However, **you must not arbitrarily reorder fields of a structure that is already a public ABI or compatibility data format**: field order may be part of a binary contract or storage format.

### 4.1. When Should Fields Be Reordered?

Reordering may be considered when:

- The structure is internal to a module and nothing external depends on its layout.
- There are large numbers of objects, so saving a few bytes per object makes a significant difference.
- Fields have varying alignments/sizes and reordering does not alter semantics.
- Size and performance are verified on target platforms.

Do not arbitrarily reorder when:

- The structure is exchanged across ABI/FFI with independently built components.
- The structure is written/read directly from a file or sent over a network.
- Other code relies on existing offsets, binary layout, or serialization.
- Layout is dictated by a protocol standard or hardware device.

## 5. Array Stride and Tail Padding

An array of elements of the same type typically places elements consecutively by **stride**, the distance between two adjacent elements:

\[
address(element_i) = base + i \times stride
\]

For an ordinary array of structures:

\[
stride = sizeof(element)
\]

Therefore, a structure's tail padding is not useless wasted space. It ensures the alignment of subsequent elements in an array.

For example, if `SmallRecord` has size 8 bytes:

~~~text
records[0] starts at base + 0
records[1] starts at base + 8
records[2] starts at base + 16
~~~

If the structure occupied only 5 bytes without tail padding, the second element could start at `base + 5`, leaving `int32 count` inside it no longer 4-byte aligned. Layout rules normally prevent this by rounding the structure size up.

### 5.1. Impact on Array Capacity

Suppose a structure is 24 bytes instead of 16 bytes. For one million elements, the capacity difference is:

\[
(24 - 16) \times 1{,}000{,}000 = 8{,}000{,}000 \text{ bytes}
\]

That is roughly 8 MB in decimal units. For systems storing tens of millions of objects, padding can significantly impact RAM, cache footprint, and memory bandwidth.

Still, reducing `sizeof` does not always improve speed. A smaller layout might make frequently used fields harder to align or increase access counts. Evaluate **both footprint and access patterns**.

## 6. Nested Structures and Unions

### 6.1. Nested Structures

When one structure contains another structure, the alignment of the nested member must also be satisfied:

~~~text
Header:
    int32  type
    int32  length

Packet:
    byte   version
    Header header
    byte   flags
~~~

If `Header` has alignment 4 and size 8, `header` inside `Packet` must be placed at a suitable offset. Then `flags` follows the entire region of `Header`; the overall size may also need tail padding to satisfy `Packet`'s alignment.

A nested structure is usually laid out as a unit with its own size and alignment. You cannot just add the sizes of deeply nested fields while ignoring padding already present inside the sub-structure.

### 6.2. Unions

A **union** is a storage region where multiple members share the same memory area. Union size is usually large enough to hold its largest member; union alignment typically satisfies the largest alignment among its members under the ABI.

~~~text
Value:
    int32 integer_value
    float64 real_value
    byte[16] raw_bytes
~~~

If the largest member size is 16 bytes and the largest alignment is 8 under the assumed ABI, the union may have size 16 and alignment 8. If needed, size can also be rounded up to the union's alignment.

A union does not automatically track which member is currently valid. The program needs a tag/variant or another contract to know how to interpret the bytes in memory. Reading a member inconsistent with the current state can violate language or ABI rules.

## 7. Packed Structures: Reducing Padding at a Cost

### 7.1. What Is Packed Layout?

Some compilers/toolchains offer attributes or directives to **reduce or eliminate padding** between fields. This approach is commonly called a packed structure or packed layout.

Example:

~~~text
PackedRecord:
    byte    flag
    int32   count
    float64 value
~~~

With tight packing, the layout can become nearly:

~~~text
0       flag
1..4    count
5..12   value
----------------
Total 13 bytes
~~~

The integer and floating-point fields here may not be aligned to their natural requirements. Syntax and level of packing support depend on compiler/ABI; this capability is not uniform across all languages or platforms.

### 7.2. Risks of Unaligned Access

Packed layout can cause:

- **Degraded performance:** the CPU may have to split accesses into multiple operations or cross multiple cache lines.
- **Access faults:** some architectures/instructions require specific alignment and may fault on unaligned access.
- **Atomicity restrictions:** atomic operations may require natural alignment; packed fields are not guaranteed to meet this.
- **Complex code generation:** the compiler must emit specialized instructions or sequences to read/write safely on the target.
- **Pointer interoperability issues:** the address of a packed field may fail to meet the alignment expected by other code for that type.

Therefore, packed structures are often useful at boundaries of **strictly specified byte formats**, such as protocol headers or file structures, yet require careful handling. A safer approach may be reading bytes into a buffer and decoding each field into aligned variables rather than forcing the CPU to dereference an unaligned pointer directly.

### 7.3. Packed Is Not Complete Serialization

Packing only adjusts field layout; it does not automatically solve:

- Endianness (byte order).
- Type widths across platforms.
- Floating-point representations.
- Bit-field layouts.
- Versioning and backward compatibility.
- Pointers, handles, or process-dependent values.
- Validation rules for untrusted data.

An in-memory packed structure is not automatically a portable exchange format.

## 8. Cache Lines, Locality, and False Sharing

Alignment does not just matter at the word or data-type level. It can also influence how data interacts with **cache lines**.

### 8.1. Cache Lines and Adjacent Data

CPU caches typically move data in chunks called cache lines. A common size on many modern CPUs is 64 bytes, though this is not a mandatory standard across all architectures.

If a structure is smaller than or equal to a cache line, several of its fields can be loaded together when one field is accessed. This can improve spatial locality. Conversely, if frequently co-accessed fields are placed far apart, the program may need to fetch extra cache lines.

### 8.2. False Sharing

Two threads may update two distinct variables that happen to reside on the **same cache line**. Due to cache coherence mechanisms, writes from different cores can force the cache line to transfer ownership back and forth. This is called **false sharing**.

~~~text
One cache line (illustrative):
+-----------------------------------------------+
| counter_A (core 0) | counter_B (core 1)       |
+-----------------------------------------------+
      frequent writes      frequent writes
~~~

The two counters do not share the same logical variable, yet still contend at the cache line level. You may consider padding or alignment to place them on separate cache lines:

~~~text
Cache line A: counter_A + padding
Cache line B: counter_B + padding
~~~

Do not add padding by guesswork. Increasing size can expand memory and cache footprint; measure contention and confirm target cache line size/architecture first.

### 8.3. Alignment and False Sharing Are Different Issues

- **Type alignment** ensures addresses meet access requirements of the type/ABI.
- **Cache-line alignment** places data at cache-line boundaries to manage locality or avoid false sharing.
- A variable can be naturally aligned yet still share a cache line with another thread's variable.
- Padding can mitigate false sharing, but it does not replace data synchronization or atomic operations.

## 9. AoS and SoA: Laying Out Data by Access Pattern

When processing many records, two common organizational styles exist:

- **Array of Structures (AoS):** an array of structures, each element containing multiple fields.
- **Structure of Arrays (SoA):** a separate array for each field.

Example:

~~~text
AoS:
    records = [
        {x, y, velocity},
        {x, y, velocity},
        ...
    ]

SoA:
    x_values = [...]
    y_values = [...]
    velocities = [...]
~~~

| Characteristic | AoS | SoA |
|---|---|---|
| Accessing all fields of one record | Usually convenient as fields sit close together | Requires accessing multiple arrays |
| Processing only one field across many records | May load unneeded fields as well | Required data lies contiguously in one array |
| Vectorization/SIMD | May need gather or layout transforms | Usually more favorable for operations over one contiguous field |
| Allocation and management | Single region/array of records | Multiple regions/arrays per field |
| Well suited for | Processing individual objects with many attributes | Batch processing attribute by attribute |

AoS/SoA is a **data layout** choice, not a padding rule. Both must still satisfy alignment for types and platform; SoA can help reduce loading unnecessary data, while AoS can increase locality when fields of the same record are always used together.

## 10. Padding and ABI: Why Layout Affects Binary Compatibility

### 10.1. Struct Layout Is Part of the ABI

When two independently compiled modules exchange a structure via functions or shared memory, they must agree on:

- Size of each field.
- Alignment of types and structure.
- Offset of each field.
- Padding and packing rules.
- Representation of enums, bit-fields, pointers, and special types.
- Conventions for passing/returning structures across the ABI.

If both sides interpret the layout differently, one module may read the wrong field or overwrite other data. For example, module A thinks `value` is at offset 8 while module B places it at offset 4; binary communication breaks even though both agree on the field name.

### 10.2. Structure Changes Can Break the ABI

Adding fields, changing types, reordering fields, altering packing, or changing alignment can alter:

- `sizeof` of the structure.
- Field offsets.
- Structure alignment.
- How parameters/return values are passed.
- Element sizes and strides in arrays.

If a structure is a public binary API, such changes may require **bumping the ABI version**, providing a new API, or using an extensible structure with compatibility rules.

### 10.3. Struct Versioning

One API design approach is to include a size or version field at the beginning of the structure:

~~~text
PublicRequest:
    uint32 size
    uint32 version
    ...
~~~

The receiver can inspect the size provided by the caller before accessing newer fields. This approach is effective only when the **ABI contract clearly defines how shorter/longer structures, default fields, and alignment are handled**; adding a `size` field alone without a versioning contract is insufficient.

## 11. In-Memory Layout Does Not Equal Storage/Exchange Format

A common design mistake is writing raw bytes of an in-memory struct to a file or sending them over a network and treating that as a stable data format.

This is risky because:

- Padding may contain indeterminate bytes or stale data in memory.
- Endianness varies across platforms.
- Type sizes and alignments may differ.
- Pointers and handles only have meaning inside a single environment/process.
- Compilers or ABIs may alter layout across builds.
- Structure versions may be incompatible with older data.

### 11.1. Padding Bytes and Information Leakage

Padding normally carries no business value. If a program copies the entire object representation externally, pad bytes may hold values uninitialized in the manner the application expects. In some cases, they can leak stale memory contents or render byte comparisons unstable.

Therefore, when serializing, write **each field according to a defined format**, rather than sending a structure's raw memory region if the format does not specify every byte. Do not assume padding is always zero simply because fields were initialized.

### 11.2. Explicit Serialization

An exchange format should specify:

- Field order and type/width of each field.
- Endianness for multi-byte numbers.
- String encoding and length representation.
- Versioning rules and optional fields.
- Size limits, input validation, and behavior for invalid data.

Example:

~~~text
Packet format version 1:
    byte[4] magic
    uint16  version (big-endian)
    uint32  payload_length (big-endian)
    byte[]  payload
~~~

This is an illustrative format. Fields are written according to a defined order and byte rules; they do not depend on `sizeof` or padding of an in-memory struct.

## 12. Bit-Fields and Implementation-Dependent Layout Details

Some data models allow multiple small flags to share a single storage unit:

~~~text
Flags:
    enabled: 1 bit
    visible: 1 bit
    mode:    3 bits
~~~

Bit-fields can save memory, yet **bit order, allocation unit, alignment, and whether a field straddles a unit boundary** often depend on the ABI/compiler. Accesses may also require read-modify-write, impacting concurrency if multiple threads update different bits within the same unit.

If bit layout is a protocol/hardware contract, use mask/shift operations on fixed-width numeric types and explicitly specify endianness/bit order rather than relying on bit-fields with implementation-defined layout.

Similarly, `enum`, `bool`, long integer types, and vector types can have differing size/alignment rules depending on ABI or compiler flags. **Type names in source code are not enough to deduce binary layout across all platforms.**

## 13. Inspecting Alignment, Offsets, and Sizes

When layout matters for performance or ABI, inspect the actual build output.

### 13.1. Quantities to Check

| Quantity | Question |
|---|---|
| **Size** | How many bytes does the whole object occupy? |
| **Alignment** | Which multiple must the starting address satisfy? |
| **Offset** | Where is a specific field located relative to the start of the struct? |
| **Stride** | How many bytes apart are array elements? |
| **Padding** | Are there gaps in the middle or at the end? |
| **Cache-line placement** | Which fields reside together on a cache line? |

### 13.2. Example Inspection Using C-Style Tools

In environments supporting the corresponding operators, you can inspect:

~~~c
printf("size=%zu\n", sizeof(Record));
printf("align=%zu\n", _Alignof(Record));
printf("flag offset=%zu\n", offsetof(Record, flag));
printf("count offset=%zu\n", offsetof(Record, count));
printf("value offset=%zu\n", offsetof(Record, value));
~~~

This is a **C** example, meant only to illustrate checking the layout actually generated by a compiler. Other languages/runtimes have reflection, metadata, debuggers, or dedicated tools. Do not take measurements from one machine and assume they match every target identically.

### 13.3. Checking ABI Contracts

If a structure is a binary API, you can add compile-time assertions or build tests to verify expected sizes/offsets on each target. This helps catch changes in compiler, ABI, or packing flags that alter layout.

However, assertions only verify **one build configuration**. To support multiple platforms, per-target test suites and a clear ABI specification are needed.

## 14. How to Optimize Data Structure Layout

### 14.1. Start from Access Patterns

Before altering a layout, determine:

- Does the program typically read all fields of an object or only a few?
- Are objects stored in large arrays?
- Do multiple threads update neighboring fields?
- Does data cross ABI, FFI, or serialization boundaries?
- Is the current bottleneck memory, cache, CPU, or I/O?

A good layout is one matched to **how the program uses the data**, not merely the one with the smallest `sizeof`.

### 14.2. Improvement Directions

- **Reorder internal fields:** group high-alignment fields and frequently co-used fields, if it does not break ABI.
- **Separate hot/cold data:** place frequently accessed fields in a small region and rarely used fields in an auxiliary region to shrink cache footprint.
- **AoS/SoA:** choose based on record-wise vs. field-wise access patterns.
- **Reduce false sharing:** align or pad variables updated independently by different threads once profiling confirms contention.
- **Use appropriate field widths:** avoid carrying wider data than needed while still satisfying range and ABI requirements.
- **Avoid unnecessary packing:** use only when byte formats demand it and a safe read/write strategy exists.

### 14.3. Hot/Cold Data Separation Example

Suppose each object has `id`, `status`, `last_access`, `large_description`, and `debug_metadata`. If a loop processing millions of objects reads only `id` and `status`, placing rarely used fields next to them can increase the number of cache lines loaded.

A design could split them:

~~~text
HotRecord:
    id
    status

ColdRecord:
    large_description
    debug_metadata
    last_access
~~~

In return, when full details are needed, the program must access an additional memory region or follow a pointer. Hot/cold separation can increase pointer dereferences and management complexity. Measure under realistic workloads.

## 15. Comprehensive Example: A Large Array of Records

Suppose an application stores 10 million records, each containing:

~~~text
Record:
    byte    state
    int32   owner_id
    float64 amount
    byte    category
~~~

With an assumed ABI of `byte` alignment 1, `int32` alignment 4, `float64` alignment 8:

~~~text
Offset  Content
0       state
1..3    padding
4..7    owner_id
8..15   amount
16      category
17..23  tail padding
----------------------
sizeof = 24 bytes
~~~

If internal ordering is changed (and the structure is not a public ABI):

~~~text
CompactRecord:
    float64 amount
    int32   owner_id
    byte    state
    byte    category
~~~

The layout may be:

~~~text
Offset  Content
0..7    amount
8..11   owner_id
12      state
13      category
14..15  tail padding
----------------------
sizeof = 16 bytes
~~~

The assumed difference is 8 bytes per record; across 10 million records, that saves roughly 80 MB in decimal units. Yet consider:

- This can break ABI if the structure is used externally.
- If the application only processes `state` across the entire array, AoS still steps over each record's stride; SoA may be more effective.
- If different threads update adjacent records, check for false sharing.
- If serializing directly, define a byte format independent of in-memory layout.

This example shows that **optimizing padding can yield substantial gains at scale**, while access patterns, synchronization, and compatibility contracts must also be accounted for.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "Alignment 8 means the data has a size of 8 bytes." | Alignment is an address constraint; size can differ. |
| "The sum of field sizes equals sizeof struct." | Internal and tail padding can make the structure larger. |
| "Padding is always at the end of a struct." | Padding can appear between members and at the end. |
| "Tail padding is wasted bytes with no purpose." | It ensures size/stride satisfies alignment of the next element. |
| "Reordering fields is always safe." | It can break public ABIs or data formats. |
| "A packed struct is always faster because it is smaller." | Unaligned access can be slower, fault, or lack atomic support. |
| "Every CPU handles unaligned access the same way." | Behavior depends on ISA, instruction type, and access conditions. |
| "A packed structure is a portable file format." | Endianness, data types, versioning, padding, and encoding rules still matter. |
| "Two distinct variables cannot contend for cache." | False sharing occurs when they share the same cache line. |
| "Padding solves race conditions." | Padding can reduce false sharing, but does not replace data synchronization. |
| "All bit-fields have the same layout." | Bit-field layout is typically implementation/ABI-dependent. |
| "One sizeof measurement proves compatibility on all platforms." | Every target and ABI contract must be verified. |

## 17. How to Reason About Alignment and Data Layout

~~~text
          DATA TYPE / ABI
                 |
      Alignment of each field
                 |
    Place members at valid offsets
                 |
     Internal padding if needed
                 |
         End of all fields
                 |
     Tail padding of the struct
                 |
       sizeof and array stride
                 |
   Cache locality / ABI / performance
~~~

**Alignment** determines what condition a starting address must meet; **padding** fills the necessary gaps so fields and structures satisfy that condition. Field arrangement impacts size, stride, cache locality, and ABI contracts. Packed layouts can shrink size at the expense of harder access; AoS/SoA and hot/cold separation should be chosen based on data usage patterns.

When optimizing or designing a structure, identify **where the data lives, how it is accessed, who relies on its layout for compatibility, and whether the exchange format is independent of memory**. Measuring sizes/offsets per target, benchmarking performance, and keeping serialization explicit will prevent compatibility bugs, alignment faults, and unnecessary memory overhead in software runtimes in general.
