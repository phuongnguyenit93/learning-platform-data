# Sentinel Termination Versus Explicit Length Storage

Suppose a program receives the byte sequence `A 00 B`. Is that three bytes of data, or merely a one-character string `A` followed by a terminator? The answer depends on the **representation convention**. If `00` marks end-of-string, anything after it no longer belongs to the string. If length is stored separately as `3`, all three bytes belong to the data, including the `0` byte.

These two boundary conventions appear across nearly all systems processing **strings, buffers, bit sequences, and network packets**. **Sentinel-terminated** representation reserves a special value to signal "end of data"; **explicit-length** representation directly records the number of valid data units. They differ in representable data, length-lookup cost, extra memory, safety checks, and streaming behavior.

This lesson belongs to the **Strings and Bit Sequences** chapter of the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations across arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, focusing on invariants, operations, and time/space complexity to choose suitable structures. Here we examine **the two ways of representing length**, how they govern string and bit-sequence algorithms, and the bugs that arise when mixing the two conventions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how sentinel symbols and explicit length fields mark sequence boundaries.
2. Distinguish a **NUL byte**, the digit character `'0'`, and lengths measured in **bytes**, **Unicode code points**, and **user-perceived characters**.
3. Compute storage memory and complexity for obtaining length, iterating, concatenating, copying, or comparing under each convention.
4. Explain why pure bit sequences cannot use a single `0` or `1` bit as a sentinel if both values are allowed freely in data.
5. Read and write binary buffers using `pointer + length`, length prefixes, or delimited protocols with escaping.
6. Apply length limits and bounds checks to prevent out-of-bounds reads, data truncation, or trusting invalid length fields.

## 2. Core Problem: Knowing Where Data Ends

A **sequence** is an ordered collection of elements: bytes, bits, or text units. For algorithms to traverse the right number of elements, the representation must define its **boundaries**.

Imagine an 8-byte buffer where only the first 5 bytes are valid data:

```text
byte index:      0    1    2    3    4    5    6    7
               ┌────┬────┬────┬────┬────┬────┬────┐
buffer:        │ A  │ B  │ C  │ D  │ E  │ ?? │ ?? │ ?? │
               └────┴────┴────┴────┴────┴────┴────┘
                 └──── 5 bytes of data ────┘
```

You cannot look at allocated capacity `8` and conclude the data has eight elements. **Allocated capacity** differs from **logical length**. A rule is needed to tell where the sequence ends.

Two primary rules:

- **Sentinel-terminated:** place a special value `S` after the last element. Reading from the start stops at the first occurrence of `S`.
- **Explicit-length:** store `n` in a separate field and treat exactly the first `n` elements as data; element values themselves need not serve as termination markers.

Another rule is **protocol-fixed length**, e.g., records are always 16 bytes; length is known from an external specification without a terminator or per-record length field.

## 3. Sentinel-Terminated Representation

A **sentinel** is a reserved value marking the end of a sequence. The classic example is C strings using the **NUL = `0x00`** byte, usually written `'\0'`. If the text is `"CAT"`, memory holds:

```text
index:             0       1       2       3
               ┌───────┬───────┬───────┬───────┐
byte:          │ 0x43  │ 0x41  │ 0x54  │ 0x00  │
               └───────┴───────┴───────┴───────┘
symbol:           C       A       T       \0
                 └ 3 bytes ┘     └ sentinel ┘
```

**Logical length is 3**; minimum storage bytes for this string are **4**. Calling `strlen` on a valid C string counts the bytes **before the first NUL**, excluding the terminating NUL byte.

### Sentinel Representation Invariants

If a buffer has capacity `C` and a string has length `n` bytes, we require:

\[
0 \le n < C,\qquad \text{data}[n]=S,
\]

and no position `0 ≤ i < n` **contains sentinel `S`** if the convention defines the first sentinel as the end. Anything after the sentinel, if present, is not part of the sequence under this interpretation.

This creates an essential requirement: **the sentinel must be excluded from the valid data domain, or every occurrence of it in data must be encoded/escaped**. If a value can both appear in data and signify termination without a disambiguation rule, the representation becomes ambiguous.

### NUL Differs from Digit Character `'0'`

- `'\0'` in C is the character with numeric value **0**, typically stored as byte `0x00`.
- `'0'` is the zero digit character; in ASCII/UTF-8, its byte is **`0x30`**.
- `"0"` is a string containing one `0x30` byte followed by one `0x00` terminator byte.

Thus, the ordinary digit `'0'` **does not** terminate a C string.

## 4. Explicit-Length Representation

Instead of reserving a data value, we store **length `n`** in metadata. Two common forms exist:

1. **`pointer + length` / slice / view:** a pair consisting of starting address and valid element count. Metadata can live outside the buffer.
2. **Length-prefixed record:** a length field written immediately before the payload in a record or packet.

Example with three bytes `41 00 42` (hexadecimal):

```text
Length field adjacent to data:
        length = 3           payload (3 bytes)
       ┌──────────┐      ┌──────┬──────┬──────┐
       │    3     │  +   │ 0x41 │ 0x00 │ 0x42 │
       └──────────┘      └──────┴──────┴──────┘
                              A    NUL    B

Interpretation: the embedded NUL byte remains valid data.
```

A standard invariant:

\[
0 \le \text{length} \le \text{capacity}.
\]

Given buffer capacity `C` and metadata `n`, reading `data[i]` checks `0 ≤ i < n`. No scan for a terminator in the payload is required. Even an empty sequence (`n = 0`) is unambiguously represented, provided the API handles null pointers or empty buffers consistently per its rules.

**Length must always have a unit.** For UTF-8 strings or binary data, the length field typically counts **bytes**. For packed bit sequences, it may count **bits**, distinct from container byte count. For a multi-object structure, length may count **elements**.

## 5. Direct Comparison of the Two Conventions

| Criterion | Sentinel-terminated | Explicit length |
|---|---|---|
| Sequence boundary | First sentinel encountered | Reads exactly `n` elements |
| Minimal metadata | One slot for terminator; end discovered by scanning | Length field or `pointer + length` pair |
| Valid payload values | Cannot match sentinel unless escaped | Can hold any value of the element type |
| Get length given **only start pointer** | Typically `O(n)` to scan for sentinel | `O(1)` if length field is already stored |
| Full traversal | `O(n)`, checking sentinel each step | `O(n)`, using known iteration count |
| Append at end | May need to scan to sentinel: `O(n)` | End offset known: `O(1)` to locate write position |
| Streaming over a channel | Can read until delimiter | Must transmit or know length before reading payload |
| Primary risks | Missing sentinel; sentinel inside payload | Wrong, oversized, or buffer-mismatched length field |
| Arbitrary binary data | Requires escaping or a different protocol | Directly representable |

The `O(1)` entries in the table **apply only to locating length or position**, excluding copying data, expanding buffers, or allocating memory. If a sentinel structure caches a pointer to the end, appending avoids the `O(n)` scan; at that point, the structure maintains extra metadata equivalent to recording position/length.

### Does It Actually Use Less Memory?

Suppose a payload has `n` bytes and the sentinel takes one byte; basic sentinel representation needs at least **`n + 1` bytes**. A length-prefixed record with a `b`-byte length field needs **`b + n` bytes** (excluding alignment, allocator overhead, or spare capacity).

However, comparing `1` against `b` overlooks cases where metadata lives in an object header, a pointer/length pair, or a dynamic array already tracking `size` and `capacity`. Many libraries store **both length and a trailing NUL** to support fast operations and C interoperability. Analyze the **specific representation** rather than assuming a single universal layout.

## 6. Operation Complexity

Let `n` be sequence length and assume fixed-size elements with `O(1)` per-element checks/comparisons.

| Operation | Sentinel with start pointer only | Explicit length |
|---|---|---|
| Get length | `O(n)` | `O(1)` |
| Search for an element or short pattern | Typically `O(n)` scan | Typically `O(n)` scan without an index |
| Compare two sequences of lengths `n` and `m` | At most `O(\min(n,m)+1)` checks to detect mismatch or end | At most `O(\min(n,m))` data comparisons, plus length check |
| Copy all `n` elements | `\Theta(n)` | `\Theta(n)` |
| Find append position at end | `O(n)` if scanning for sentinel | `O(1)` if length is available |
| Append `m` elements when capacity suffices | `O(n+m)` if scanning to end first | `O(m)` to write new data |
| Access known-valid `i`-th element | `O(1)` in contiguous storage | `O(1)` in contiguous storage |

**Validating `i`** must be separated: with a sentinel and only a start pointer, proving `i` lies **before the sentinel** can require scanning up to `i` or the sentinel; blind direct indexing risks reading out of bounds. With explicit length, checking `i < n` takes `O(1)`.

Repeated string concatenation also depends on memory strategy. If every append allocates and copies the entire prefix, total work can reach `O(n^2)`. Using a buffer with `capacity` and exponential growth reduces reallocation overhead regardless of how length is tracked.

## 7. C Example: NUL-Terminated Strings Versus Arbitrary Byte Regions

In C, standard library functions such as `strlen` and `strcmp` expect **NUL-terminated strings**. They take no separate length and rely on encountering a valid NUL byte. Conversely, functions like `memcpy`, `memcmp`, and `fwrite` take an **explicit byte length**; the caller must supply accurate byte counts and valid memory bounds.

```c
#include <stdio.h>
#include <string.h>
#include <stddef.h>

typedef struct {
    const unsigned char *data;
    size_t length;
} ByteView;

size_t count_zero_bytes(ByteView view) {
    size_t count = 0;
    for (size_t i = 0; i < view.length; ++i) {
        if (view.data[i] == 0) {
            ++count;
        }
    }
    return count;
}

int main(void) {
    const char text[] = "CAT";
    const unsigned char binary[] = { 'A', 0x00, 'B' };

    printf("sizeof(text) = %zu\n", sizeof text);   // 4: includes NUL
    printf("strlen(text) = %zu\n", strlen(text));  // 3: excludes NUL

    ByteView view = { binary, sizeof binary };
    printf("binary bytes = %zu\n", view.length);  // 3
    printf("zero bytes = %zu\n", count_zero_bytes(view)); // 1

    // The binary buffer still holds byte 'B' after the zero byte.
    printf("last = %c\n", view.data[2]);          // B
    return 0;
}
```

Attempting `strlen((const char *)binary)` on this array returns **1**, because the second byte is `0`; `strlen` misses the full three-byte payload. If `binary` contained no NUL byte within valid bounds, calling `strlen` would be **unsafe**: it could keep reading past allocated memory.

### Finding NUL Within Known Bounds

When given a byte region of known `capacity`, you can search for a sentinel **without reading past the region** using `memchr`:

```c
#include <stdbool.h>
#include <stddef.h>
#include <string.h>

bool terminated_length(const char *buffer,
                       size_t capacity,
                       size_t *out_length) {
    // Precondition: buffer points to capacity readable bytes;
    // out_length is a valid pointer.
    const char *end = memchr(buffer, '\0', capacity);
    if (end == NULL) {
        return false;  // No terminator found within allowed region.
    }
    *out_length = (size_t)(end - buffer);
    return true;
}
```

The function returns `false` when no NUL exists within valid bounds instead of scanning indefinitely. This is a **bounded scan** with worst-case complexity `O(capacity)`. It assumes `buffer` truly points to `capacity` readable bytes; `memchr` itself cannot verify that an external pointer is valid.

## 8. A Sentinel Cannot Be an Ordinary Data Value

Suppose the data is an arbitrary byte sequence:

```text
payload: 0x41 0x00 0x42   (3 bytes)
           A    0    B
```

If `0x00` is used as a sentinel, the decoder stops after `0x41` and cannot know `0x42` follows. This is **not a data error**; it is an incompatibility between the **representation convention** and the data domain.

Three design options exist:

1. **Forbid the sentinel in payloads.** Suitable when the domain naturally excludes that value.
2. **Escape/transform the payload.** When encountering the reserved byte, encode it as a distinguishable sequence; the decoder reverses the transform to restore original data.
3. **Store explicit length.** No payload value need be reserved for termination; the length field must be validated.

For example, a protocol using newline to terminate text records needs a rule if record contents can contain newlines: forbid them, escape them, quote them, or use a different framing. Techniques such as **byte stuffing**, **bit stuffing**, or **COBS** solve delimiting in their respective protocols, carrying their own encoding/decoding cost and overhead.

### Why Adding a Terminator Cannot "Expand" the Valid Byte Set

A byte has 256 values from `0x00` to `0xFF`. If **every** value can occur in the payload, no unused byte value remains to serve as a sentinel. To allow all byte values while delimiting with a special marker, you must add metadata or an encoding rule (such as escaping) that can lengthen encoded data beyond the raw payload.

If you only need text guaranteed free of NUL bytes, NUL termination can remain completely reasonable. The choice depends on the **valid data domain**, not mere stylistic preference.

## 9. Bit Sequences: Why Explicit Length Is Especially Crucial

A **bit** has only two values: `0` and `1`. An arbitrary bit sequence can contain both values at any position, including the end.

Suppose a sender wants to transmit:

```text
sequence A = 1
sequence B = 10
sequence C = 100
```

If bit `0` is chosen as a sentinel, sequences B and C contain `0` as **valid data**, so the receiver cannot tell a "payload `0` bit" apart from "end of sequence". Choosing `1` creates the same problem for sequences containing `1`. **There is no third bit value outside `{0,1}`**.

To represent arbitrary bit sequences, we can:

- Store the **valid bit count `n`** alongside the buffer of packed bytes.
- Use a **fixed length** agreed upon beforehand.
- Use a framing scheme with a **multi-bit delimiter** paired with **bit stuffing or escaping** so the delimiter never appears accidentally in encoded payloads.

Simply appending one or more `0` bits at the end to "pad to a full byte" **is not self-delimiting** when real payloads may end with `0` bits.

### Packing 10 Bits into 2 Bytes

Suppose logical bit length is `n = 10`:

```text
10-bit payload:       1 0 1 1 0 0 1 0  1 1
byte 0:             [1 0 1 1 0 0 1 0] = 0xB2
byte 1:             [1 1 0 0 0 0 0 0] = 0xC0
                         └── 6 padding bits ──┘

buffer = B2 C0, bit_length = 10
```

The number of bytes to allocate is:

\[
\boxed{\text{byte\_count}=\left\lceil\frac{n}{8}\right\rceil}.
\]

When `n = 10`, byte count is `2`; there are `16 - 10 = 6` bits not belonging to the payload. Without storing length `10` or another convention determining it, the reader cannot tell that the trailing six `0` bits are merely padding.

## 10. Python Example: Packing Bits and Storing bit_length

The code below uses the **MSB-first** convention within each byte. Both writer and reader must agree on this ordering.

```python
def pack_bits(bit_string):
    if any(bit not in "01" for bit in bit_string):
        raise ValueError("Sequence may only contain '0' and '1' characters")

    bit_length = len(bit_string)
    buffer = bytearray((bit_length + 7) // 8)

    for i, bit in enumerate(bit_string):
        if bit == "1":
            buffer[i // 8] |= 1 << (7 - (i % 8))

    return bytes(buffer), bit_length


def unpack_bits(buffer, bit_length):
    if not (0 <= bit_length <= 8 * len(buffer)):
        raise ValueError("Invalid bit length")

    return "".join(
        "1" if buffer[i // 8] & (1 << (7 - (i % 8))) else "0"
        for i in range(bit_length)
    )


packed, count = pack_bits("1011001011")
print(packed.hex(), count)          # b2c0 10
print(unpack_bits(packed, count))    # 1011001011

empty, empty_length = pack_bits("")
print(empty, empty_length)          # b'' 0
```

Given `bit_length`, accessing the `i`-th bit requires:

1. Checking `0 ≤ i < bit_length`.
2. Finding the corresponding byte at `i // 8`.
3. Extracting the bit at position `7 - (i % 8)` under MSB-first order.

In a machine-word integer model, these steps cost `O(1)`. Packing or unpacking all `n` bits performs `\Theta(n)` bit operations. Converting all bits into a `'0'`/`'1'` text string produces `n` characters and takes `\Theta(n)` extra memory; the packed bit buffer needs only about `n/8` bytes plus metadata.

**Invariant:** every bit from `0` to `bit_length - 1` is payload; remaining bits in the last byte must never automatically be treated as data. This lesson zeroes padding bits for deterministic output, though another protocol might specify different padding or leave padding unspecified.

## 11. Byte Length Differs from Character Length

When dealing with **text strings**, "length" can refer to several different quantities:

| Unit | What is counted? | Related example |
|---|---|---|
| **Byte** | Number of bytes in the encoded region | `strlen` counts bytes before NUL in a C string |
| **Code unit** | Storage unit of an encoding such as UTF-16 | Java `String.length` counts UTF-16 code units |
| **Unicode code point** | A Unicode scalar/code value | Python `str` `len` generally counts code points |
| **Grapheme cluster** | Character cluster users typically perceive as one character | A letter with combining marks may span multiple code points |

For example, the text string `"é"` can be represented in two Unicode ways:

- Precomposed character `U+00E9`: one code point, encoded in UTF-8 as **2 bytes**.
- Letter `e` (U+0065) plus combining acute accent (U+0301): two code points, encoded in UTF-8 as **3 bytes**, yet typically displayed as one user-perceived character.

For a UTF-8 C string, `strlen` counts **bytes before NUL**, not code points or grapheme clusters. Valid UTF-8 can use NUL as a terminator if code point U+0000 is disallowed inside strings that must be preserved intact; however, "a text string of length `n`" must always state whether `n` is bytes or another unit.

### Ecosystem Comparison

| API/data type | Representation / constraint to remember |
|---|---|
| C `char*` used as C string | Requires NUL within valid bounds; `strlen` scans to NUL, `O(n)` in bytes |
| C++ `std::string` | Has `size()` and `length()` returning stored byte/`char` count in `O(1)`; can hold embedded NUL; `c_str()` exposes NUL-terminated form for C APIs |
| Rust `&str` and `String` | Holds valid UTF-8; `len()` returns **byte count**, not code point count |
| Python `str` | Unicode text object; `len()` gives code point count, not necessarily perceived characters |
| Python `bytes` | Counted byte sequence; can contain `0x00` at any position |
| Go `string` | Immutable byte string; `len(s)` is byte count; runes require separate iteration/decoding |

C++ `std::string` **combines** both ideas: the object tracks length for fast `size()` while also keeping a trailing NUL after contents for C-API compatibility. If contents contain embedded NULs, `size()` still accounts for trailing bytes, whereas C functions stop at the first NUL. Never use `strlen(s.c_str())` instead of `s.size()` when embedded NULs must be preserved.

## 12. Packets and Records: Length Prefix Versus Delimiter

Suppose multiple records are sent over a **byte stream**. A stream only guarantees byte order; the receiver needs a **framing rule** to know where each record ends.

Two simple approaches:

```text
Length-prefixed:
[len=3][A][0][B] [len=2][C][D]
   │    └ 3 B ┘   │    └ 2 B ┘
   └── read length field first, then read exact payload

Sentinel-delimited:
[A][B][DELIM] [C][D][DELIM]
         │              │
         └ terminator   └ terminator
```

With **length-prefix**, the receiver typically reads all bytes of the length field first to learn how many payload bytes follow. With **delimiter**, the receiver scans until the chosen delimiter, requiring a rule whenever that delimiter can appear in data.

**Streams can deliver data in arbitrary chunks.** A single `read` does not necessarily yield a full header or payload. Over sockets or pipes, code must buffer incoming bytes until a full frame per the protocol has arrived, while enforcing maximum record limits to prevent resource exhaustion.

### Python Example: Records with a 4-Byte Length Prefix

The sample below defines a format: **4-byte unsigned big-endian integer**, followed by that exact number of payload bytes. It processes **one complete frame** already in `bytes`, without reading directly from a socket.

```python
import struct

MAX_PAYLOAD = 1_000_000


def encode_frame(payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("Payload exceeds limit")
    return struct.pack(">I", len(payload)) + payload


def decode_frame(frame: bytes) -> bytes:
    if len(frame) < 4:
        raise ValueError("Missing 4-byte length field")

    payload_length = struct.unpack(">I", frame[:4])[0]
    if payload_length > MAX_PAYLOAD:
        raise ValueError("Payload length exceeds limit")
    if payload_length != len(frame) - 4:
        raise ValueError("Length does not match frame size")

    return frame[4:]


raw = b"A\x00B"
frame = encode_frame(raw)
print(frame.hex())            # 00000003410042
print(decode_frame(frame))    # b'A\x00B'
```

Because length fields come from external inputs, **validate them before allocating or reading large amounts**. In fixed-width integer languages, also check for overflow when computing `header_length + payload_length` or `element_count × element_size`. When multiple frames arrive back-to-back, a stream decoder must retain leftover trailing bytes as the start of the next frame instead of treating them as errors.

### Delimiters and Escaping

A delimited format can choose `0x00` as the record terminator if payloads are **transformed so `0x00` never appears in the encoded output**. The decoder inverts the transform to recover the original payload. This is the idea behind byte-stuffing schemes such as COBS.

When using escaping, specify clearly: what the escape byte is, which bytes may follow an escape, how truncated escapes are handled, and max encoded/payload sizes. **Sentinel + escape** can represent arbitrary binary data at the cost of conversion work and encoding overhead. **Explicit length** does not eliminate integrity checks either: missing bytes, forged lengths, or mid-frame truncation must still be handled.

## 13. Common Bugs and Safety Rules

| Bug | Cause | Mitigation |
|---|---|---|
| Reading past buffer end with `strlen` | No NUL in readable memory | Uphold NUL-terminated invariant; when region size is known, use bounded scan |
| Truncating binary data | Passing `0x00` bytes to an API treating them as terminator | Use `pointer + length` APIs, or an explicit escaping protocol |
| Confusing `'0'` with `'\0'` | Failing to distinguish digit zero from NUL byte | Check byte `0x30` vs. `0x00` |
| Storing length without checking capacity | Length may exceed allocated buffer | Enforce `0 ≤ length ≤ capacity`; check before access |
| Trusting length from network input | Can trigger huge reads/allocations or integer overflow | Cap sizes, check additions/multiplications, verify full frame bytes |
| Miscounting Unicode characters | Bytes, code points, and graphemes are not equivalent | State length unit explicitly; use proper Unicode decoders/algorithms |
| Treating padding bits as payload | Exact bit length unknown | Store `bit_length` or framing specifying useful bits |
| Miscomparing sequences with embedded NUL | `strcmp` stops at first NUL | Compare using both lengths and full contents |
| Using a delimiter without escaping | Delimiter appears in payload | Forbid that value, escape it, or switch to length-prefix |
| Valid pointer whose lifetime expired | Memory freed or reallocated | Track ownership, lifetime, and reference validity |

### Note on Validating Text Inputs

Never **validate a path/name/ID as a counted byte sequence**, and then **pass the raw buffer** to an API expecting a C string if the buffer might contain embedded NULs. The two APIs can see **two different strings**. For example, the validator checks all of `b"safe\x00extra"` while the C API sees only `"safe"`. The safe rule is to **align format and length interpretation across layers**, rejecting or encoding invalid bytes before conversion.

## 14. Choosing a Representation in Practice

When designing a string/buffer type, answer in order:

**Step 1 — Can data contain arbitrary values?** If payloads are arbitrary bytes/bits, reserving `0` or `1` as a terminator fails without escaping. If the domain naturally excludes the sentinel, sentinel termination can be simple.

**Step 2 — Do readers need fast length queries?** If code frequently checks `length`, slices by index, checks bounds, or appends repeatedly, storing length avoids full-sequence scans. If readers only scan sequentially until end-of-record, a sentinel may suffice.

**Step 3 — Where does the sequence live?** An in-memory C string, a fixed-size record, a length-prefixed packet, and a delimited stream are distinct contracts. Do not treat them as interchangeable just because they hold letters.

**Step 4 — Is metadata overhead significant?** Across millions of tiny strings, metadata, pointer, alignment, and allocator overheads can dwarf payloads. For one large buffer, a few bytes for length are negligible.

**Step 5 — What unit is length measured in?** Bytes, bits, code units, code points, and graphemes mean different things. Over the wire, fix encoding and bit/byte order where needed.

**Step 6 — Check errors at trust boundaries.** Verify a sentinel appears before capacity ends, or verify length lies within bounds, full payload bytes arrived, no overflow occurred, and no references are dangling.

### Generally Sound Choices

| Problem | Suggested representation | Why |
|---|---|---|
| Passing strings to a C API expecting `const char *` | Valid NUL-terminated C string | Matches API contract; ensure no embedded NULs in data to preserve |
| Processing images, binary files, compressed data | Byte buffer + byte length | Every byte value, including `0x00`, can be payload |
| Packed bit sequences, bitmaps not divisible by 8 | Byte buffer + `bit_length` | Distinguishes useful bits from padding |
| Records on a socket | Bounded length-prefix or delimiter + escape | Defines frame bounds and handles partial reads |
| Strings frequently queried for size and appended | String type storing `size`/`capacity` | Fast length access, controlled capacity growth |
| Fixed 16-byte record format | Specification-fixed length | No per-record length metadata needed if contract is clear |

A **hybrid** representation can work well: maintain `length` and `capacity` for fast operations while keeping a trailing NUL for C-API compatibility. The price is extra metadata and maintaining the invariant on every update. No single option wins on every metric.

## 15. Practice Exercises

**Exercise 1 — C strings.** Memory contains four bytes `0x41, 0x00, 0x42, 0x00`. Treated as a valid C string from the first byte, what does `strlen` return? Treated as a 4-byte binary buffer, how many payload bytes are there?

**Hint:** `strlen` returns **1** because it stops at the first `0x00`. If the caller specifies length **4**, all four bytes are payload under the binary buffer convention.

**Exercise 2 — Storage overhead.** You must store `n = 100` bytes containing no NULs. What is the minimum byte count for NUL-terminated storage? With a 4-byte length prefix and no terminator, how many bytes does the record take?

**Hint:** `100 + 1 = 101` bytes with NUL; `4 + 100 = 104` bytes with a 4-byte length prefix, excluding external overhead.

**Exercise 3 — Append cost.** A C string holds `n` bytes with only a start pointer known and enough spare capacity. What work is needed to append `m` bytes? If the object already tracks `length = n`, which step is skipped?

**Hint:** Must find the trailing NUL (`O(n)`), then write `m` bytes and the new NUL (`O(m)`). With pre-stored length, position `n` is known immediately so the `O(n)` scan is skipped; copying `m` bytes is still required.

**Exercise 4 — Bit sequences.** How many bits are in `1011001011` and how many bytes are needed when packed? If unused bits in the last byte are 0-filled, write the two bytes in hex. Can `bit_length` be omitted?

**Hint:** `10` bits, `ceil(10/8)=2` bytes, bytes `B2 C0`; six padding bits remain. Without another length agreement, payload length 10 cannot be deduced from those two bytes alone.

**Exercise 5 — Framing.** A packet starts with four bytes `00 00 00 03` (big-endian) followed by `41 00 42`. How long is the payload? Does the middle `00` byte terminate the packet?

**Hint:** The length field indicates **3 bytes** of payload; the middle NUL is just data. The full packet is `4 + 3 = 7` bytes.

**Exercise 6 — Safety.** A C function takes `char *` and calls `strlen`; the caller only guarantees a 512-byte region containing arbitrary data. Is calling it directly safe? How should the API contract be fixed?

**Hint:** You cannot assume those 512 bytes contain a valid NUL. Pass length alongside the pointer, or perform a bounded scan for NUL within 512 bytes and handle missing-sentinel errors.

**Exercise 7 — Unicode.** Why can a string showing two characters on screen occupy more than two UTF-8 bytes? Must `strlen`, Python `len`, and grapheme count always be equal?

**Hint:** Unicode has code points taking multiple UTF-8 bytes, and one grapheme can contain multiple code points. The three counts measure different units, so they need not match.

## 16. Summary

**Sentinel termination** signals the end using a special value placed after data. It is simple for domains free of the sentinel, yet getting length generally requires an `O(n)` scan and a missing sentinel risks out-of-bounds reads. **Explicit length storage** allows arbitrary payload values and `O(1)` length lookup when metadata is present, at the cost of storing/updating length accurately and bounds-checking every access.

For **arbitrary bit sequences**, neither `0` nor `1` can serve as a sentinel without escaping or framing; you must store the useful bit count or rely on an external length rule. For **text strings**, also clarify whether length is measured in bytes, code points, or graphemes. In transmission, a length field does not eliminate size validation and full-frame reads; a delimiter does not eliminate escaping and bounds checks.

When selecting string and bit-sequence representations, start from **valid value domain, frequent operations, performance needs, memory limits, and safety contracts**. Good data structures consistently uphold **data boundaries and representation invariants** so algorithms read valid elements, never drop data, and never overrun allocated resources.
