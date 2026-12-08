# Field Packing and Decoding Cost Trade-offs

In the **COMPUTER_SCIENCE_DATA_STRUCTURES** module, we build a foundation in data structures through arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs. When choosing a structure, we usually start from the operations to support and their time complexity. However, how individual fields are stored inside the structure also directly affects memory usage, access speed, and update cost.

**Data packing** is the practice of arranging or encoding multiple fields into a smaller memory region. We can eliminate unnecessary padding, combine flags into bits, use variable-length byte counts, or store values in columnar form. In return, the program may have to perform bit shifts, read multiple bytes, decode values, or handle edge cases. Good design balances space, speed, and simplicity of data invariants.

## 1. From Logical Fields to Physical Layout

A logical record describes data according to the application's semantics. For example, a cell on a map might consist of an x coordinate, a y coordinate, and a state. At the logical level, we care about what each field represents and which values are valid.

The physical layout describes how those fields occupy bytes in memory or in a file. Two records with the same logical fields can still have different physical layouts:

- **Separate-field record:** each field is stored in a data type convenient for the CPU and language.
- **Packed record:** small fields are combined into a machine word or a byte sequence.
- **Serialized representation:** data is converted into a byte format with explicit rules for writing to disk or sending over the network.

Three concepts should be distinguished:

- **Field width:** the number of bits or bytes needed to represent the field's value domain.
- **Type size:** the size that the language and platform allocate for that type.
- **Record size:** the total footprint after accounting for alignment, padding, and metadata.

For instance, a status with only four values requires at least two bits informationally. Yet if stored as `uint8_t`, that field occupies one byte; if stored as `uint32_t`, it occupies four bytes. Choosing a wider type can make manipulation convenient, but across millions of records the difference becomes substantial.

## 2. Alignment and Padding in Structures

CPUs generally access data more efficiently when a field sits at an address matching the alignment requirement of its data type. Compilers may insert **padding** bytes between fields or at the end of a struct to satisfy this requirement.

Consider the following C example:

~~~c
#include <stdint.h>

struct RecordA {
    uint8_t  status;
    uint64_t timestamp;
    uint32_t user_id;
    uint8_t  flags;
};

struct RecordB {
    uint64_t timestamp;
    uint32_t user_id;
    uint8_t  status;
    uint8_t  flags;
};
~~~

On a common ABI with 8-byte alignment for `uint64_t`, `RecordA` typically has the following layout:

| Component | Typical Byte Offsets |
|---|---:|
| status | 0 |
| padding | 1–7 |
| timestamp | 8–15 |
| user_id | 16–19 |
| flags | 20 |
| trailing padding | 21–23 |

The size is typically 24 bytes. When ordering larger fields first, `RecordB` typically has this layout:

| Component | Typical Byte Offsets |
|---|---:|
| timestamp | 0–7 |
| user_id | 8–11 |
| status | 12 |
| flags | 13 |
| trailing padding | 14–15 |

The size is typically 16 bytes. Across one million records, this illustrative difference amounts to about 8 MB of memory, excluding container and allocation overhead.

These numbers depend on the ABI, compiler, and compiler options; they are not guaranteed by the C standard across all platforms. Check `sizeof`, `_Alignof` (or `alignof` in C++), and `offsetof` on the exact deployment environment when size is a critical requirement.

~~~c
#include <stddef.h>
#include <stdio.h>

printf("size = %zu\n", sizeof(struct RecordB));
printf("timestamp offset = %zu\n",
       offsetof(struct RecordB, timestamp));
printf("status offset = %zu\n",
       offsetof(struct RecordB, status));
~~~

Ordering fields by decreasing size often reduces padding, though it is not always the best design. Field order may be part of a binary protocol or application binary interface (ABI). If data is written to a file, transmitted over a network, or shared across program versions, define a serialization format independent of in-memory struct layout.

Do not indiscriminately use `#pragma pack` to strip all padding. Unaligned fields can slow down accesses, cause multiple memory reads, or be invalid on some architectures. Measure and check platform requirements before applying it.

## 3. Packing Multiple Flags into a Bit Field

A group of true/false values is often stored as multiple boolean variables. If the number of records is large, we can represent each flag with one bit in an integer. This is **bit packing**.

For example, a document has three flags: active, deleted, and pinned. We assign bits 0, 1, and 2 to the three flags:

~~~c
#include <stdint.h>

enum {
    FLAG_ACTIVE  = 1u << 0,
    FLAG_DELETED = 1u << 1,
    FLAG_PINNED  = 1u << 2
};

uint8_t flags = 0;

/* Set flags */
flags |= FLAG_ACTIVE;
flags |= FLAG_PINNED;

/* Test flag */
if ((flags & FLAG_ACTIVE) != 0) {
    /* Document is active */
}

/* Clear flag */
flags &= (uint8_t)~FLAG_PINNED;
~~~

Key operations:

- `flags | mask`: set selected bits.
- `flags & mask`: check selected bits.
- `flags & ~mask`: clear selected bits.
- `flags ^ mask`: toggle selected bits.

With one byte, we can hold up to eight independent flags. With a 32-bit word, we can store up to 32 flags. Reading or updating a flag typically takes only a few constant-cost bit operations.

However, bit packing introduces several invariants that must be protected:

1. Each bit position must have a consistent meaning throughout the entire program.
2. Reserved bits must follow a convention, typically 0 when creating new data.
3. Reading code and writing code must use the same bit masks.
4. Concurrent updates to multiple flags need proper synchronization; ordinary read-modify-write operations do not automatically become atomic.

A bitmask works well when flags have small domains, are independent, and are frequently read together. If a field has mutually exclusive states, using a small enum field can be clearer than multiple boolean bits.

## 4. Packing Numeric Fields with Fixed Value Domains

If the bounds of each field are known, we can allocate the exact number of bits required for each field. Suppose a map cell has:

- x: from 0 to 1023, needing 10 bits.
- y: from 0 to 1023, needing 10 bits.
- state: from 0 to 15, needing 4 bits.

The total is 24 bits, or three bytes. We can place `state` in the high 4 bits, `y` in the middle 10 bits, and `x` in the low 10 bits:

~~~c
#include <stdint.h>
#include <stdbool.h>

bool encode_cell(uint16_t x, uint16_t y, uint8_t state,
                 uint8_t out[3]) {
    if (x > 1023 || y > 1023 || state > 15) {
        return false;
    }

    uint32_t packed =
        ((uint32_t)state << 20) |
        ((uint32_t)y << 10) |
        (uint32_t)x;

    /* Explicit byte order: big-endian */
    out[0] = (uint8_t)(packed >> 16);
    out[1] = (uint8_t)(packed >> 8);
    out[2] = (uint8_t)packed;
    return true;
}

void decode_cell(const uint8_t in[3],
                 uint16_t *x, uint16_t *y, uint8_t *state) {
    uint32_t packed =
        ((uint32_t)in[0] << 16) |
        ((uint32_t)in[1] << 8) |
        (uint32_t)in[2];

    *x = (uint16_t)(packed & 0x3FFu);
    *y = (uint16_t)((packed >> 10) & 0x3FFu);
    *state = (uint8_t)((packed >> 20) & 0x0Fu);
}
~~~

Both encoding and decoding perform a fixed number of shifts and AND operations, so they have `O(1)` time complexity per cell. Each cell uses three bytes if we actually write three bytes as in the example. If the value is simply held in a `uint32_t` variable in memory, that variable still usually occupies four bytes; one cannot automatically assume it uses only three bytes.

A critical point is **validating the value domain before encoding**. If `x` exceeds 1023, its bits can overflow into the `y` or `state` fields. During decoding, the program cannot tell that bits bled across fields if the format lacks error detection.

When defining a storage format, specify byte order (endianness), the bit width of each field, how negative numbers are represented, format versioning, and how invalid values are handled. Do not write a `struct` directly to a file and treat its in-memory layout as a stable format.

## 5. Variable-Length Numeric Representations

Fixed bit packing is very effective when value domains are known. However, if integer magnitudes vary widely, allocating a fixed number of bytes for every value can be wasteful.

**Varint** (variable-length integer) uses a variable number of bytes for an integer. Each byte typically reserves a group of bits for data and one bit indicating whether another byte follows. Small numbers usually use fewer bytes; large numbers use more.

For example, with unsigned LEB128 encoding:

- The value 5 is stored in one byte because it fits within 7 data bits.
- The value 300 requires two bytes because it does not fit in 7 bits.
- The decoder reads byte by byte, extracts the 7 data bits, shifts them into position, and stops when the continuation bit is 0.

Varint saves memory when most values are small, such as IDs, lengths, or index deltas. The cost is that the decoder must read an unknown number of bytes, perform shifts, and check termination conditions. Large values may require more branches; direct access to the `i`-th element in a varint stream is also harder without an index table or known starting offsets.

A safe decoder must verify at least:

- Whether the stream has enough bytes or is truncated.
- That the byte count does not exceed the target type's limit.
- That high bits do not cause integer overflow.
- That the resulting value falls within the domain allowed by the application.

For arrays requiring frequent random access, fixed-width integer types may be more suitable despite using slightly more memory. Varint is typically well suited for sequential streams or data where most values are small.

## 6. Common Compact Representation Techniques

Besides bit packing and varint, several other techniques reduce size by exploiting characteristics of the data.

| Technique | How It Saves Space | Cost or Limitation |
|---|---|---|
| Bitmap | One bit represents the presence or state of an element in a small index domain | Requires mapping indices to bits; very sparse domains can be wasteful |
| Run-length encoding (RLE) | Stores a value together with its consecutive repetition count | Continuously changing data may not shrink |
| Delta encoding | Stores differences between consecutive values instead of each full value | Decoding a distant element may require decoding from an earlier checkpoint |
| Dictionary encoding | Replaces repeated strings or values with short numeric IDs | Requires a dictionary table and code lifecycle management rules |
| Varint | Uses fewer bytes for small integers | Variable length complicates decoding and random access |

Bitmaps are especially useful for representing sets of integers in a small domain. If the domain has `U` elements, a bitmap requires about `U` bits regardless of how many elements are present. Thus, it works well when the set is relatively dense; for very sparse sets over huge domains, a hash set or list of indices may be more economical.

Delta encoding suits sorted sequences or values close to each other. For instance, instead of storing positions 1000, 1004, 1009, 1010, we store the initial value 1000 followed by the differences 4, 5, 1. If the differences are small, they can be combined with varint to save even more space. However, decoding a position in the middle of the sequence can depend on earlier values. Inserting an element can also alter neighboring differences.

Data compression usually optimizes the size of a large data block and can incur extra processing time. Field packing usually keeps the field structure explicit and focuses on how each record is represented. The two approaches can be combined, though encoding, decoding, and access costs must be measured separately.

## 7. Record Layout: Row-Oriented vs. Columnar

When storing many records in an array, we can choose **array of structures (AoS)** or **structure of arrays (SoA)**.

AoS stores all fields of a single record adjacent to each other:

~~~c
struct Particle {
    float x;
    float y;
    float z;
    float mass;
};

struct Particle particles[1000];
~~~

SoA stores each field separately in its own array:

~~~c
struct ParticleArrays {
    float x[1000];
    float y[1000];
    float z[1000];
    float mass[1000];
};
~~~

If each processing step needs all fields of an object, AoS is often convenient because the fields are close together in memory. If a computation only scans the `x` coordinates of thousands of objects, SoA can be better: the CPU reads a contiguous region of data without loading unneeded `y`, `z`, and `mass` fields. SoA can also facilitate vectorization.

Neither layout always wins. AoS favors per-record operations; SoA favors per-field operations. Hybrid layouts can also be used, such as partitioning data into small blocks where each block holds a group of records. The decision should be based on common access patterns and measurements on real data.

## 8. Connection to Data Structures

Compact representation is often a decision layer sitting beneath a data structure's operational interface.

- **Arrays and linked lists:** arrays can store elements contiguously with low pointer overhead and fast indexed access. Linked lists need extra pointers per node; in return, splicing or unlinking nodes once positioned can be simple. If each element is small, pointer and node-allocation overhead can exceed the actual data.
- **Stacks and queues:** if capacity or element bounds are known, a circular buffer stores elements in one contiguous region using head/tail indices. It avoids per-element node allocation, though it requires managing wrap-around indices and distinguishing full/empty states.
- **Hash tables:** a table can use a small metadata array to mark empty, occupied, or deleted slots. Scanning compact metadata can reduce loads of keys and values, though slot states and corresponding data must be kept consistent.
- **Heaps:** binary heaps are commonly stored in arrays. With 0-based indexing, the left child of node `i` is at `2i + 1`, the right child is at `2i + 2`, and the parent is at `(i - 1) / 2` for `i > 0`. This avoids storing left/right pointers per node and leverages array contiguity.
- **Graphs:** for sparse, largely static graphs, `CSR` (compressed sparse row) stores `offsets` alongside a contiguous `neighbors` array. Neighbors of vertex `v` lie in `neighbors[offsets[v] ... offsets[v+1])`. This reduces pointer overhead and supports good sequential traversal; adding or removing edges is typically harder because arrays may have to be rebuilt.

For example, `CSR` for an undirected graph must store each edge in the adjacency lists of both endpoints. The total number of elements in `neighbors` is therefore `2E`, while `offsets` has `V + 1` elements. Traversing all adjacency lists still has `O(V + E)` complexity, but the contiguous layout can improve memory locality and reduce allocation overhead.

These examples show that reducing memory is not just about changing integer types. We must consider the surrounding structure, metadata cost, allocation counts, and the types of operations the application performs.

## 9. Modeling Space and Time Trade-offs

The storage size of a collection of records can be estimated by:

`M ≈ N × (B_payload + B_padding + B_overhead) + M_aux`

Where:

- N is the number of records.
- B_payload is the average number of useful data bytes.
- B_padding is the padding caused by alignment.
- B_overhead is per-record overhead, such as pointers or headers.
- M_aux is auxiliary memory such as index tables, dictionaries, or buffers.

For encoded representations, also count the size of auxiliary information needed for decoding and access. For example, delta encoding may need periodic checkpoints; dictionary encoding needs a dictionary table; CSR needs an offset array.

Processing time should also be broken down into components:

`T_total = T_encode + T_decode + T_access + T_update`

Depending on the workload, one component may dominate the others. If data is written once and read thousands of times, slightly higher encoding cost may be worthwhile if decoding is fast. If data is updated continuously, a compact representation requiring decoding and re-encoding the whole record just to edit one field may not fit.

Packing generally does not change the asymptotic complexity of operations: reading a field with a bitmask is still `O(1)`, and scanning an array is still `O(N)`. However, it changes constant factors, bytes moved, cache utilization, and sometimes random access patterns. On large datasets, these factors can noticeably affect performance.

## 10. Process for Choosing a Packing Approach

When designing a compact representation, follow these steps:

1. **Determine the value domain.** Document the minimum, maximum, number of states, and likelihood of domain growth in the future. Only allocate narrow bit widths when the bound is a guaranteed part of the data model.
2. **Identify primary operations.** Distinguish random access, sequential traversal, per-field updates, search, and data transfer. Operation frequencies determine which costs to prioritize.
3. **Choose the simplest representation that meets requirements.** Try reordering fields to reduce padding, using appropriately sized numeric types, or packing flags before adopting complex encoding formats.
4. **Define invariants and format.** Specify bit positions, byte order, reserved values, signed representations, versioning, and rules for handling malformed data.
5. **Measure on a representative workload.** Compare actual size, read/write speed, decode time, cache usage, and update cost. Measure both small and large datasets if both occur.
6. **Keep the decode path verifiable.** Validate input length, overflow, indices, and value domains before using data. Write tests for boundary values and truncated inputs.

A smaller format is not automatically a better format. If decoding makes the code hard to understand, increases data bugs, or hinders updates, the memory savings may not be worth it. For long-lived stored data, cross-version compatibility is often as important as size.

## 11. Conclusion

Field packing reduces padding, combines flags, represents small value domains with fewer bits, and exploits repetition or difference patterns. In exchange, the program must adhere to encoding rules and pay the cost of decoding, domain validation, or auxiliary index management.

When selecting a data structure, consider the operational interface, invariants, storage size, and access patterns together. Arrays, hash tables, heaps, and graphs can use different physical representations depending on the workload. A sound design is one that can be explained clearly, verified, fits within memory limits, and maintains reasonable time costs for real operations.
