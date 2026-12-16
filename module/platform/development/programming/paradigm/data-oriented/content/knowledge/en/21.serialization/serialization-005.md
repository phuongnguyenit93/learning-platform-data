# Byte Order, Field Width, and Cross-Platform Compatibility

**Serialization** turns logical data into a byte sequence for storage or transmission across process, language, operating system, or hardware boundaries. Inside an application's memory, a field may be a `number`, `long`, `uint32_t`, or object property; once written to a file or binary message, the receiver sees only **bytes and byte-interpretation rules**. If two sides disagree on byte order, field width, and alignment, they can decode the exact same bytes into completely different values.

In **Data Oriented Programming (DOP)**, data contracts must remain decoupled from internal memory layouts. We can store learning progress as an array of structures (**AoS**), contiguous numeric columns (**SoA**), **AoSoA** blocks, or **ECS** components; yet data written to files or sent over the network should follow **an explicitly specified format**. Changing internal data structures must never force consumers to know `struct` sizes, default numeric types, or server byte order.

This lesson belongs to the **Serialization** chapter and focuses on three foundational factors: **byte order** (*endianness*), **field width and signedness**, and **cross-platform compatibility**. The main example uses a 28-byte binary progress record encoded with TypeScript `DataView` and read equivalently in Java. From there we examine padding, large integers, UTF-8 strings, protocol versioning, size limits, and cross-language testing.

> **Core idea:** Never treat an in-memory snapshot of an object as a serialization protocol. Define *which fields exist, how many bits wide, signed or unsigned, in what byte order, in what units, and at which offsets*. Then use adapters at boundaries to keep the contract stable while internal storage evolves.

## 1. Logical Data, In-RAM Representation, and Byte Sequences Are Three Distinct Layers

Consider a learning-progress record:

```ts
type LessonProgress = Readonly<{
  learnerId: number;
  lessonId: number;
  secondsSpent: number;
  completed: boolean;
  updatedAtMs: bigint;
}>;
```

This is only the **logical model**. `secondsSpent` is measured in seconds, `completed` is completion status, and `updatedAtMs` is milliseconds since the Unix epoch (UTC). The example identifiers are non-negative integers; real systems may use strings, UUIDs, or other keys.

This model can be stored in multiple forms:

| Layer | Example | Responsibility |
|---|---|---|
| **Logical data** | `secondsSpent = 300`, `completed = true` | Defines meaning, units, value ranges, and invariants. |
| **Internal layout** | TypeScript object, C++ `struct`, SoA, or ECS chunk | Optimizes access patterns, cache, allocations, and memory lifecycle. |
| **Exchange representation** | Byte sequence with `secondsSpent` at offset 16, 4 bytes, big-endian | Lets every receiver decode identical information per contract. |

Taking raw bytes from a C++ object and sending them intact can leak padding, ABI quirks, and CPU byte order. Sending `Float32Array.buffer` directly in JavaScript forces receivers to know element type, byte order, offset, and slice length. **Layer separation** enables internal optimization without leaking physical layout constraints externally.

## 2. Endianness: One Number, Multiple Byte Arrangements

One byte has 8 bits. A 32-bit integer holds **4 bytes**; when placing those four bytes into memory or a transmission stream, we must decide whether the most significant byte appears first or last.

For example, `0x12345678` has four bytes in descending significance: `12`, `34`, `56`, `78` (in hexadecimal):

```text
Numeric value: 0x12345678

Big-endian (most significant byte first):
    offset:       0    1    2    3
    byte (hex):  12   34   56   78

Little-endian (least significant byte first):
    offset:       0    1    2    3
    byte (hex):  78   56   34   12
```

In **big-endian**, bytes are ordered left to right from most significant to least significant. In **little-endian**, the least significant byte sits at the lowest offset. Both encode the **exact same value**; bugs occur when the receiver *uses a different rule* than the sender.

For instance, `12 34 56 78` decodes to `0x12345678` as big-endian, but `0x78563412` as little-endian. This is not “network data corruption”; it is a **decoding contract mismatch**.

| Term | Meaning | What to Remember |
|---|---|---|
| **Host byte order** | How the CPU/runtime represents multi-byte values in physical memory. | Can differ across architectures; never infer from programming language alone. |
| **Wire byte order** | Byte order mandated by the protocol/file specification. | Must be explicitly published and kept stable. |
| **Network byte order** | Historical convention across many network protocols, typically big-endian. | Does not mean every new protocol or payload must be big-endian. |

Many common CPUs run little-endian, yet a storage format has no reason to depend implicitly on host order. A protocol may mandate **big-endian** for all multi-byte numbers, or **little-endian** as many binary formats do. **Picking one rule, documenting it explicitly, and testing it** matters far more than arguing which order is inherently “right.”

## 3. Field Width: `int` Is Not an Exchange Contract

For platforms to interpret the same record identically, specify **bit width**, **signedness**, and **value range** per field. Never write merely “an integer” in a spec, because `int` in one language does not necessarily match the width or representation in another.

| Wire Type | Bytes | Value Range | Usage Notes |
|---|---:|---|---|
| `u8` | 1 | 0 to 255 | Flags, status codes, versions; unaffected by byte order. |
| `u16` | 2 | 0 to 65,535 | Must specify big- or little-endian. |
| `u32` | 4 | 0 to 4,294,967,295 | Can be read accurately as JavaScript `number`. |
| `i32` | 4 | −2,147,483,648 to 2,147,483,647 | Specify signed representation; this protocol assumes two's complement. |
| `u64` | 8 | 0 to 2⁶⁴ − 1 | JavaScript should use `bigint` to preserve all values; Java needs unsigned handling. |
| `f32` IEEE 754 | 4 | Single-precision floating-point | Specify byte order and policy for `NaN`, `Infinity`, `−0` if applicable. |
| `f64` IEEE 754 | 8 | Double-precision floating-point | Do not use for arbitrary exact integers above 2⁵³ − 1. |

JavaScript's `number` is **IEEE 754 binary64**. It represents integers accurately only from `−(2⁵³ − 1)` to `2⁵³ − 1`; thus an arbitrary `u64` **cannot always be safely converted to `number`**. `BigInt` fits 64-bit integers, yet `JSON.stringify()` does not encode `bigint` directly as a JSON number; JSON APIs must typically choose decimal strings or another schema convention.

In Java, `byte` and `long` are signed; `ByteBuffer.getInt()` returns signed `int` and `getLong()` returns signed `long`. For wire `u32`, extract unsigned values via `Integer.toUnsignedLong(...)`. For `u64`, 64 bits can live in `long` using `Long.toUnsignedString(...)` or `BigInteger` when full unsigned arithmetic is needed. Never assume a positive Java `long` covers all `u64` values.

### Value Ranges and Units Must Also Be Agreed

A `secondsSpent` wire field of type `u32` only holds 0 to `2³² − 1` seconds. **Reject or migrate to a wider-typed version** when values exceed range rather than letting casts silently truncate bits. Similarly, `timestamp` must state **seconds vs. milliseconds**, the epoch, and time zone for display formatting. An integer with the right byte order is still wrong by 1000× if one side uses seconds and the other uses milliseconds.

## 4. Padding, Alignment, and ABI: Never Send a Raw `struct`

A very common compatibility bug is assuming in-RAM structure size equals the sum of its field sizes:

```cpp
#include <cstdint>

struct RecordInMemory {
    std::uint8_t status;   // 1 byte payload
    std::uint32_t seconds; // 4 byte payload
};
```

Total payload is **5 bytes**, yet on many ABIs `sizeof(RecordInMemory)` is **8 bytes** because the compiler inserts padding before `seconds` to satisfy alignment. Exact layout depends on compiler, ABI, packing directives, and alignment rules; never hardcode it as always 8 bytes.

```text
One possible memory layout:

offset:  0        1    2    3      4    5    6    7
field:   status  padding padding padding  seconds (4 bytes)

A 5-byte wire contract can specify:
offset:  0       1    2    3    4
field:   status  seconds (big-endian)
```

In a protocol, **offsets are part of the contract**. If one program writes `sizeof(struct)` raw bytes, another program can misread padding or meaningless bytes. Padding regions should also not be transmitted as trusted data, since padding contents need not be initialized deterministically from field values.

Beyond padding, many other differences exist:

- **ABI and alignment:** object sizes, bit-field packing, and alignment rules do not automatically match across compilers/platforms.
- **Pointers and references:** RAM addresses in a sending process have no meaning in a receiving process.
- **Vtables, object headers, GC metadata:** runtime structures are not business data and not an exchange format.
- **Floating-point encoding:** besides size and byte order, consider IEEE 754 format, `NaN`, and rounding rules.
- **Strings:** a `String`/`std::string` object is not directly a length-delimited UTF-8 byte sequence.

A safe choice is **writing each field via explicit conversion operations**; never `reinterpret_cast` an entire `struct` into a long-lived byte format, even if initial tests on two current machines happen to agree.

## 5. Designing a 28-Byte Binary Contract

We construct an illustrative format for **one learning-progress record**. To focus on byte order and width, `learnerId` and `lessonId` are unsigned 32-bit integers. If the business domain uses UUIDs or strings, a different schema or explicit ID mapping table is required.

**Version 1 conventions:** multi-byte fields use **big-endian**, offsets count from byte 0 of the record, zero padding, exact size **28 bytes**.

| Offset (bytes) | Size | Field | Wire Type | Rules |
|---:|---:|---|---|---|
| 0–3 | 4 | `magic` | Four fixed bytes | ASCII `DOP1`, corresponding to `44 4F 50 31` (hex). |
| 4 | 1 | `version` | `u8` | Exact `1`. |
| 5 | 1 | `flags` | `u8` | Bit 0 represents `completed`; bits 1–7 must be 0 in V1. |
| 6–7 | 2 | `reserved` | `u16` BE | Must be 0 in V1. |
| 8–11 | 4 | `learnerId` | `u32` BE | Learner identifier. |
| 12–15 | 4 | `lessonId` | `u32` BE | Lesson identifier. |
| 16–19 | 4 | `secondsSpent` | `u32` BE | Study duration, in **seconds**. |
| 20–27 | 8 | `updatedAtMs` | `u64` BE | Milliseconds since Unix epoch UTC. |

Total length: `4 + 1 + 1 + 2 + 4 + 4 + 4 + 8 = 28 bytes`. Unused fields reserved for future versions are zeroed out and must never be silently repurposed to carry new data under V1.

```text
       0        4   5   6   8       12      16      20        28
       |--------|---|---|---|-------|-------|-------|---------|
       | MAGIC  |ver|flag|res|learner| lesson|seconds|timestamp|
       | 4 bytes| 1 | 1 | 2 | 4 bytes| 4 bytes| 4 bytes| 8 bytes |
       |--------|---|---|---|-------|-------|-------|---------|

All multi-byte integers are big-endian; no native padding.
```

**Contract rules outside individual fields:** each message contains **exactly one 28-byte record**; when transmitting over TCP or multi-record files, the transport layer must frame/accumulate the exact byte count before decoding. TCP is a byte stream; a single `read()` call must never be assumed to return all 28 bytes. Future versions changing record length require framing and compatible version checks.

### A Byte-for-Byte Test Vector

With `learnerId = 1`, `lessonId = 0x12345678`, `secondsSpent = 300`, `completed = true`, `updatedAtMs = 0`, V1 must produce:

```text
44 4f 50 31    // magic DOP1
01             // version 1
01             // flags: completed = true
00 00          // reserved
00 00 00 01    // learnerId = 1
12 34 56 78    // lessonId = 0x12345678 (big-endian)
00 00 01 2c    // secondsSpent = 300
00 00 00 00 00 00 00 00  // updatedAtMs = 0
```

This is a **golden vector** for independently verifying programs in different languages. If an implementation emits `78 56 34 12` for `lessonId`, it is using little-endian against the contract, even though its own self-round-trip might still pass.

## 6. TypeScript: Explicit Encoding with DataView

`DataView` reads/writes numeric types at specified byte offsets and explicit byte orders for multi-byte fields. It fits binary serializers that must remain independent of how the host stores numeric arrays in RAM.

```ts
type ProgressWireV1 = Readonly<{
  learnerId: number;
  lessonId: number;
  secondsSpent: number;
  completed: boolean;
  updatedAtMs: bigint;
}>;

const WIRE_BYTES = 28;
const MAGIC = [0x44, 0x4f, 0x50, 0x31] as const;
const MAX_U32 = 0xffffffff;
const MAX_U64 = (1n << 64n) - 1n;
const BIG_ENDIAN = false; // DataView: false = big-endian

function requireU32(value: number, field: string): void {
  if (!Number.isSafeInteger(value) || value < 0 || value > MAX_U32) {
    throw new RangeError(`${field} must be in u32 range`);
  }
}

function encodeProgressV1(row: ProgressWireV1): Uint8Array {
  requireU32(row.learnerId, "learnerId");
  requireU32(row.lessonId, "lessonId");
  requireU32(row.secondsSpent, "secondsSpent");

  if (typeof row.completed !== "boolean") {
    throw new TypeError("completed must be a boolean");
  }
  if (typeof row.updatedAtMs !== "bigint" ||
      row.updatedAtMs < 0n || row.updatedAtMs > MAX_U64) {
    throw new RangeError("updatedAtMs must be in u64 range");
  }

  const bytes = new Uint8Array(WIRE_BYTES);
  const view = new DataView(
    bytes.buffer, bytes.byteOffset, bytes.byteLength
  );

  bytes.set(MAGIC, 0);
  view.setUint8(4, 1); // version
  view.setUint8(5, row.completed ? 1 : 0); // flags
  view.setUint16(6, 0, BIG_ENDIAN); // reserved
  view.setUint32(8, row.learnerId, BIG_ENDIAN);
  view.setUint32(12, row.lessonId, BIG_ENDIAN);
  view.setUint32(16, row.secondsSpent, BIG_ENDIAN);
  view.setBigUint64(20, row.updatedAtMs, BIG_ENDIAN);

  return bytes;
}
```

`setUint8()` takes no byte-order argument since a single byte has no multi-byte ordering. `setUint16()`, `setUint32()`, and `setBigUint64()` pass `false` to write big-endian. Although `false` is the default for those `DataView` methods, **passing it explicitly makes the contract readable and prevents misunderstandings**.

`ProgressWireV1` and these functions target environments supporting `BigInt` and `DataView.setBigUint64()` (modern JS runtimes with ES2020 support). If inputs come from JSON or a dynamic type system, runtime validation like the numeric checks above remains mandatory; **TypeScript does not prevent mistyped network payloads**.

## 7. TypeScript: Decoding, Version Checks, and Preserving 64-Bit Integers

A decoder does more than read fields. It must **reject wrong sizes, magic, versions, reserved bits, and out-of-contract domains** before constructing business objects.

```ts
function decodeProgressV1(bytes: Uint8Array): ProgressWireV1 {
  if (bytes.byteLength !== WIRE_BYTES) {
    throw new RangeError("V1 record must be exactly 28 bytes");
  }

  // Crucial when bytes is a subarray with non-zero byteOffset.
  const view = new DataView(
    bytes.buffer, bytes.byteOffset, bytes.byteLength
  );

  for (let i = 0; i < MAGIC.length; i++) {
    if (view.getUint8(i) !== MAGIC[i]) {
      throw new Error("Invalid magic");
    }
  }

  const version = view.getUint8(4);
  if (version !== 1) {
    throw new Error(`Unsupported version ${version}`);
  }

  const flags = view.getUint8(5);
  if ((flags & ~1) !== 0) {
    throw new Error("V1 has undefined flag bits set");
  }
  if (view.getUint16(6, BIG_ENDIAN) !== 0) {
    throw new Error("V1 requires reserved = 0");
  }

  return {
    learnerId: view.getUint32(8, BIG_ENDIAN),
    lessonId: view.getUint32(12, BIG_ENDIAN),
    secondsSpent: view.getUint32(16, BIG_ENDIAN),
    completed: (flags & 1) !== 0,
    updatedAtMs: view.getBigUint64(20, BIG_ENDIAN)
  };
}

const sample: ProgressWireV1 = {
  learnerId: 1,
  lessonId: 0x12345678,
  secondsSpent: 300,
  completed: true,
  updatedAtMs: 0n
};

const encoded = encodeProgressV1(sample);
const decoded = decodeProgressV1(encoded);

console.log(encoded.length); // 28
console.log([...encoded.slice(12, 16)]
  .map(b => b.toString(16).padStart(2, "0"))
  .join(" ")); // 12 34 56 78
console.log(decoded.lessonId.toString(16)); // 12345678
console.log(decoded.secondsSpent); // 300
console.log(decoded.updatedAtMs); // 0n
```

**Watch `byteOffset`:** a `Uint8Array` can be a `subarray` sharing an `ArrayBuffer` with other records. Creating `DataView(bytes.buffer)` without `bytes.byteOffset` reads from the start of the underlying buffer, potentially reading another record's bytes. Checking `byteLength === 28` does not catch this offset bug; pass all three: `buffer`, `byteOffset`, `byteLength`.

### U64 Must Not Silently Become a JSON Number

`updatedAtMs` decodes to `bigint`. When returning a JSON DTO, specify the field as a **decimal integer string**:

```ts
const dto = {
  learnerId: decoded.learnerId,
  lessonId: decoded.lessonId,
  secondsSpent: decoded.secondsSpent,
  completed: decoded.completed,
  updatedAtEpochMs: decoded.updatedAtMs.toString()
};

console.log(JSON.stringify(dto));
// ... "updatedAtEpochMs":"0" ...
```

Never blindly call `Number(decoded.updatedAtMs)` on arbitrary `u64` values: large values can round. When converting to `Date`, check the range supported by JavaScript `Date`, time bounds, and precision before converting. Being representable as `u64` bytes does not make every `u64` a valid business timestamp.

## 8. Java Reading the Same Wire Format via ByteBuffer

To verify **cross-language compatibility**, this Java 17+ example reads the exact 28-byte golden vector. `ByteBuffer.order(ByteOrder.BIG_ENDIAN)` specifies byte order explicitly, while `Integer.toUnsignedLong()` keeps `u32` values in the unsigned domain.

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.HexFormat;

public final class ReadProgressWireV1 {
    private ReadProgressWireV1() {}

    public static void main(String[] args) {
        // Same vector as the TypeScript example.
        String hex = "444f5031"  // magic
                   + "01"        // version
                   + "01"        // flags
                   + "0000"      // reserved
                   + "00000001"  // learnerId
                   + "12345678"  // lessonId
                   + "0000012c"  // secondsSpent
                   + "0000000000000000"; // updatedAtMs

        byte[] bytes = HexFormat.of().parseHex(hex);
        if (bytes.length != 28) throw new IllegalArgumentException();

        ByteBuffer b = ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN);
        if (b.get(0) != 0x44 || b.get(1) != 0x4f ||
            b.get(2) != 0x50 || b.get(3) != 0x31) {
            throw new IllegalArgumentException("Bad magic");
        }

        int version = Byte.toUnsignedInt(b.get(4));
        int flags = Byte.toUnsignedInt(b.get(5));
        int reserved = Short.toUnsignedInt(b.getShort(6));
        if (version != 1 || (flags & ~1) != 0 || reserved != 0) {
            throw new IllegalArgumentException("Unsupported V1 data");
        }

        long learnerId = Integer.toUnsignedLong(b.getInt(8));
        long lessonId = Integer.toUnsignedLong(b.getInt(12));
        long secondsSpent = Integer.toUnsignedLong(b.getInt(16));
        long updatedAtBits = b.getLong(20); // May be negative as signed Java long.

        System.out.printf("learner=%d, lesson=%08x, seconds=%d%n",
                learnerId, lessonId, secondsSpent);
        System.out.println("completed=" + ((flags & 1) != 0));
        System.out.println("updatedAtMs="
                + Long.toUnsignedString(updatedAtBits));
    }
}
```

With the sample vector, the output is `learner=1`, `lesson=12345678`, `seconds=300`, `completed=true`, `updatedAtMs=0`. If `updatedAtBits` has its highest bit set, Java's signed formatting prints a negative `long`; `Long.toUnsignedString` interprets the full published unsigned range.

Here both TypeScript and Java **use the wire's offsets and byte order**, not `sizeof` or host byte order. This is a far more realistic interoperability test than encoding and decoding with the same function in a single language.

## 9. C++: Fixed-Width Types Still Require Explicit Byte Writes

C++ provides types such as `std::uint8_t`, `std::uint16_t`, `std::uint32_t`, and `std::uint64_t` in `<cstdint>` on platforms supporting those exact widths. They fix numeric ranges, yet **do not fix byte order when dumping raw memory**.

Example writing a `u32` as big-endian, independent of host byte order:

```cpp
#include <cstdint>
#include <vector>

void appendU32BE(std::vector<std::uint8_t>& out,
                 std::uint32_t value) {
    out.push_back(static_cast<std::uint8_t>((value >> 24) & 0xffu));
    out.push_back(static_cast<std::uint8_t>((value >> 16) & 0xffu));
    out.push_back(static_cast<std::uint8_t>((value >> 8) & 0xffu));
    out.push_back(static_cast<std::uint8_t>(value & 0xffu));
}

int main() {
    std::vector<std::uint8_t> data;
    appendU32BE(data, 0x12345678u);
    // data holds: 0x12, 0x34, 0x56, 0x78.
}
```

The inverse read function can use bit shifts after **checking sufficient remaining bytes**, e.g., `((u32)b0 << 24) | ((u32)b1 << 16) | ...`. When casting and shifting, promote to a **sufficiently wide unsigned type** before shifting. Avoid using plain `char` to reason about sign, as `char` signedness varies across platforms.

C++20 offers `std::endian` in `<bit>` to inspect platform scalar endianness, yet **you never need to query host endianness** if your serializer writes bytes explicitly via bit shifts as above. “Byte-swap if host is little-endian” is merely another implementation option; you still must handle alignment, lifetimes, aliasing, and the full contract.

## 10. Variable Sizes: Strings and Variable-Length Fields

Not all data has fixed width. A learner's name or URL has variable length; when storing as bytes, specify **character encoding and framing** clearly.

For example, a string field can use:

```text
u16 BE : payload length in BYTES
bytes  : UTF-8 data of that exact length
```

For the Vietnamese string `"Học"`, the **character** count does not equal the **UTF-8 byte** count. Always compute length from **encoded bytes**, not JavaScript's UTF-16 code-unit count (`string.length`).

```ts
const encoder = new TextEncoder();
const text = "Học";
const payload = encoder.encode(text);

console.log(text.length);     // 3 UTF-16 code units
console.log(payload.length);  // 5 UTF-8 bytes

if (payload.length > 0xffff) {
  throw new RangeError("String too long for u16 prefix");
}
const message = new Uint8Array(2 + payload.length);
const view = new DataView(message.buffer);
view.setUint16(0, payload.length, false); // BYTE length, BE
message.set(payload, 2);
```

If a length prefix counts **characters** while the receiver reads **bytes**, subsequent field boundaries will misalign. If characters are UTF-16 encoded on one system and UTF-8 on another without a schema specification, data will corrupt even though both sides call it `String`.

For network inputs, use **strict** UTF-8 decoding when contracts require rejecting malformed encodings—for instance `new TextDecoder("utf-8", { fatal: true })` where supported. Also define Unicode normalization rules if business keys must compare equivalent strings under Unicode rules; that is a **data semantics issue**, not just byte order.

## 11. Variable-Length Types, Varints, and Protocol-Level Alignment

Some formats avoid spending four or eight bytes on every integer. **Varint** encodes non-negative integers using a variable number of bytes based on magnitude; in many designs, 7-bit groups are packed per byte with a continuation bit. This saves space when most values are small, at the cost of decoding overhead and requiring rules for max bytes, value ranges, and rejecting overlong encodings.

| Option | Benefit | Trade-Off |
|---|---|---|
| **Fixed-width `u32`** | Easy offset calculation, easy random access, clear width. | Always spends 4 bytes, even for tiny values. |
| **Fixed-width `u64`** | Large numeric range, suited for IDs/timestamps when needed. | 8 bytes per field; needs unsigned/BigInt handling across languages. |
| **Varint** | Compresses batches of small numbers well. | Variable length; must scan/decode to locate subsequent fields. |
| **Bit packing** | Packs flags/statuses into a few bits. | More complex bit ops and layout; must document bit ordering. |
| **Protocol with explicit padding/alignment** | Can aid decoding or specific hardware. | Larger payload; padding must be specified and checked. |

If a format intentionally aligns fields to 4- or 8-byte boundaries, document **where padding sits, how many bytes, and what padding values must be**. Unlike compiler-inserted padding, wire padding is part of the **published schema**. It can aid access in some environments, though it is not automatically faster once I/O and memory are factored in.

Likewise, when packing flags into a byte, specify which state corresponds to `bit 0`; never confuse **bit numbering within a byte** with **byte order across bytes**. In our V1 example, `completed` occupies the lowest bit of `flags`, and all other bits are rejected.

## 12. Floating-Point, Precision, and Semantic Compatibility

Byte order and field width govern **how bits are interpreted**, not all **numeric semantics**. To serialize coordinates, temperatures, or scores, two common approaches are:

- **IEEE 754 floating-point (`f32`, `f64`):** specify type, byte order, and policy for `NaN`, `Infinity`, `−0`.
- **Scaled integers (*fixed-point*):** e.g., temperature stored as `i32` in thousandths of a degree, or currency in minor units. Specify scale, rounding rules, overflow bounds, and signedness.

In a system requiring cent-level accuracy, converting between `0.1` as `f32` and `0.1` as `f64` does not preserve the same arithmetic value; for monetary records, contract-backed integers/decimals are generally better. **Never downgrade `f64` to `f32` just to save four bytes** without analyzing accumulated error and domain bounds.

Even within IEEE 754, `NaN` values can have multiple **bit patterns**; two encoders can both denote “not a number” with different bytes. When **byte-for-byte reproducibility** is required, specify canonicalization rules for `NaN`, `−0`, operation order, and encoding; when only semantic equivalence is needed, test under published value/tolerance rules.

With **SIMD** numeric processing, SoA or AoSoA can speed up reads/writes, yet SIMD may change reduction order or FMA usage and produce slightly different floating-point results. **Bit-exact serialization does not guarantee computations on two platforms yield identical bits.** Separate computation contracts from byte-transmission contracts.

## 13. Version Compatibility: Never Extend Schemas Ambiguously

Suppose after one year, `secondsSpent` exceeds `u32` or the product needs `deviceId`. Writing the new field into V1 bytes where older readers expect other data will cause V1 readers to misinterpret records. Format changes require **evolution rules**:

1. **Identify version before decoding payload.** V1 readers reject unknown versions instead of guessing offsets.
2. **Keep old field meanings stable.** Changing `secondsSpent` from seconds to milliseconds under the same name/schema is a breaking change.
3. **Width changes require a new design.** Widening `u32` to `u64` shifts all subsequent offsets; you cannot just change the type in writer code and expect old readers to work.
4. **Specify how extensions are skipped.** To support backward compatibility, use length-prefixed frames, TLV (*type–length–value*), or schemas with unknown-field rules, rather than stuffing bytes into a fixed 28-byte record.
5. **Specify reserved bits.** This lesson's V1 requires `reserved` and unknown bits to be 0; writers wanting to use them need an extension spec and reader upgrade plan.
6. **Plan reader/writer rollout.** Systems with long-lived data may need to support reading V1 and V2, plus migration tools or writing formats matched to receiver capabilities.

For instance, V2 could store `secondsSpent` as `u64`, add a checksum, and include a length prefix. Readers must inspect length and version before applying offsets; V1 records can still be read by a V1 decoder if messages/files preserve format discrimination. **Never mix 28-byte V1 records and differently sized V2 records in the same stream without framing**.

Protocols like Protocol Buffers, FlatBuffers, or MessagePack have their own type and versioning rules, yet using a library **does not replace understanding the schema**: required fields, field numbers, units, enum values, unknown-field handling, and cross-language numeric types still need governance. Never assume a binary library guarantees compatibility without an evolution policy.

## 14. Security and Integrity: Parsers Must Never Trust Received Bytes

Network or file data can be corrupted, truncated, or crafted to trigger excessive resource consumption. The decoder is a **trust boundary**; checking sizes and value ranges protects both correctness and operational safety.

A minimal parser checklist:

- **Verify sufficient bytes before reading each field.** Never call `getUint32()` at an out-of-bounds offset relying incidentally on runtime exceptions to describe business errors.
- **Bound message size and variable-length fields** before allocating or decompressing. Check `offset + length` for overflow or buffer overrun.
- **Validate magic, version, flags, reserved fields**, and all required enum/code values before use.
- **Never assume incoming data uses the right endianness.** Wrong byte order can blow up a length field, causing bad allocations or misaligned reads.
- **Separate syntactic validity from business validity.** A properly formatted `u32` can still be a nonexistent ID or a duration violating policy limits.
- **Handle integrity and authentication separately.** CRC or checksums detect some transmission/storage corruption, but do not prove data came from a trusted sender; use MACs/signatures or secure channels per threat model.
- **Bound byte-buffer lifetimes.** If a decoder returns `subarray` or views into reused buffers, receivers can observe contents mutate underneath them; use clear ownership or copy what must outlive the buffer.

For fixed V1, checking `byteLength === 28` before constructing `DataView` rejects short/oversized messages at the decoder layer. In streaming systems, the **framing layer** must still cap total bytes buffered while waiting, preventing unbounded growth if a peer stalls mid-message.

## 15. Performance: Binary Is Not Automatically Faster Than Every Alternative

A fixed 28-byte format offers clear advantages: predictable record size, fixed field offsets, no string field-name allocations like JSON, and decoding with minimal byte-level work. Across **1,000,000 records**, raw payload is:

\[
1,000,000\times28=28,000,000\ \text{bytes}
\approx26.70\ \text{MiB}.
\]

This figure **counts only V1 record payloads**, excluding framing, indexes, spare buffer capacity, decoded objects, temporary copies, or internal storage structures. JSON adds field names and numeric text, yet often compresses well; a columnar format stores each field contiguously and can compress better than row-based layouts. “Binary” does not automatically mean smaller or faster if a workload reads only a few columns or filters by key.

| Workload | Promising Representation to Try | What to Measure |
|---|---|---|
| Sending single records over an API | Binary row format or JSON DTO | Encode/decode latency, transferred bytes, client compatibility. |
| Scanning only `secondsSpent` across millions of rows | SoA/contiguous columns or columnar format | Read bandwidth, cache misses, column extraction cost. |
| Emitting many sorted records | Batching with explicit framing | Syscalls/batch, peak buffer memory, decode time. |
| Point lookup by learner | Index or appropriate database query | Lookup latency, index build/maintenance cost. |
| ECS/SoA/AoSoA simulation | Columns and chunks per system | SIMD, locality, copy cost from internal layout to wire. |

**Layout conversion costs** must also be counted. An ECS engine may keep `Position`/`Velocity` in SoA for fast updates and then emit row-based DTOs over the network. Materializing millions of intermediate objects just to write 28 bytes can let allocation/GC costs overwhelm fixed-wire gains. An encoder can read directly from columns under proper ownership, provided it preserves **exact wire offsets and contracts**.

Never write `new Uint32Array(bytes.buffer)` assuming four bytes act as a big-endian `u32`. Multi-byte `TypedArray`s reflect host byte order and enforce alignment/offset restrictions. `DataView` or bit shifts are clearer at protocol boundaries; benchmark before switching to specialized low-level optimizations if profiling confirms a bottleneck.

## 16. Cross-Platform Testing: Round-Trips Alone Are Insufficient

A serializer and deserializer **sharing the exact same bug** can still round-trip cleanly. For example, if both encoder and decoder use little-endian while the contract mandates big-endian, internal values survive round-trips yet **fail to interoperate** with compliant implementations.

Therefore test at three levels:

1. **Golden vectors:** compare byte-for-byte against independently specified vectors; prefer values with distinct bytes like `0x12345678`, not only 0 or 1.
2. **Cross-language interoperability:** TypeScript encode → Java decode, Java encode → TypeScript decode, and C++ equivalents under the same schema and boundary values.
3. **Properties/fuzzing:** generate diverse valid and invalid inputs to verify bounds, sizes, versions, and rejection of truncated/random bytes.

| Case | Expectation |
|---|---|
| `0x12345678` in `u32` BE | Bytes `12 34 56 78`, not `78 56 34 12`. |
| Max `u32` `0xFFFFFFFF` | Decodes as `4294967295`, not a negative number in JS DTOs. |
| `updatedAtMs` exceeding `Number.MAX_SAFE_INTEGER` | Preserved as `bigint`, not cast to precision-losing `number`. |
| 27- or 29-byte record | Rejected under V1. |
| Bad magic or version 2 | Rejected by V1 decoder; no format guessing. |
| Undefined flag bits or non-zero `reserved` | Rejected under V1 rules. |
| Negative or over-`u32` `secondsSpent` on encode | Blocked before writing bytes. |
| `Uint8Array.subarray` with `byteOffset > 0` | Decodes the view's exact 28 bytes, not the backing buffer's start. |
| Multiple records over stream split at arbitrary boundaries | Framing reassembles messages accurately without assuming one `read()` delivers 28 bytes. |
| UTF-8 strings with accents or emoji | Length measured in bytes; decoder applies specified charset and error policy. |

In integration testing, run the same golden vectors across all supported platforms. For long-lived storage formats, preserve **older versions' golden vectors** so new releases never accidentally break byte order or field semantics. Add tests where bytes arrive from sockets, mmap, shared buffers, or pooled memory, since buffer-lifetime bugs stay hidden in round-trips on freshly allocated arrays.

## 17. Checklist for Designing a Serialization Format

Before publishing a schema or optimizing a serializer, answer:

1. **What does the logical data mean?** Which units, keys, value ranges, and invariants apply?
2. **Which wire types are used?** Bit widths, signed/unsigned, floating-point or scaled integers?
3. **Which byte order?** Do all multi-byte fields follow one rule, or are exceptions documented clearly?
4. **What are offsets and framing?** Fixed-size or length-prefixed; is there explicit padding or alignment?
5. **How are optional fields represented?** Flags, bitmasks, sentinels, zero lengths, or tagged fields?
6. **How are strings encoded?** UTF-8, byte length, normalization, and invalid-charset handling?
7. **How are large integers handled?** Are `u64` values preserved across JS `BigInt`, Java signed `long`, and JSON DTOs?
8. **How does the schema evolve?** Magic, version, unknown fields, reader/writer rollout, and migration paths?
9. **What does the parser guard against?** Size limits, offsets, enums, reserved bits, untrusted sources, and resource limits?
10. **Are platforms genuinely interoperable?** Are there independent golden vectors and cross-language encode/decode tests?
11. **Is internal layout decoupled from the wire?** Can AoS/SoA/AoSoA/ECS change while preserving the observable contract?
12. **Are optimizations worthwhile?** Have encode, decode, allocation, bandwidth, peak memory, and end-to-end latency been measured?

## 18. Applied Exercises

A development team sends learning progress between a Java backend service and a TypeScript application, while also saving binary copies for batch processing. They are considering transmitting packed in-RAM objects directly to “avoid writing a serializer.”

1. Explain why `sizeof(struct)` in C++ is not a stable wire size. For a struct with one `u8` and one `u32`, where can padding appear? Why is raw memory copying dangerous for cross-platform compatibility?
2. Given `0x12345678`, write the four bytes in big-endian and little-endian. If a little-endian decoder reads the big-endian byte sequence, what number does it get?
3. Under this lesson's 28-byte V1 contract, compute the offset and size of every field by hand. For `learnerId=1`, `lessonId=0x12345678`, `secondsSpent=300`, `completed=true`, `updatedAtMs=0`, compare your output with the golden vector.
4. An `updatedAtMs` value has its highest bit set to 1. In Java, what does `getLong()` print if formatted as signed decimal? In TypeScript, how do you preserve it accurately and emit it safely in JSON?
5. If `secondsSpent` must widen from `u32` to `u64`, how do subsequent offsets shift? Propose a version/framing mechanism so old readers do not mistake V2 records for V1.
6. A `displayName` field is added as UTF-8 with a `u16` byte length. Why must JavaScript's `string.length` never be used as byte length? How should size limits and malformed UTF-8 be handled?
7. If the internal system switches from `ProgressRow[]` to SoA with `learnerId[]`, `lessonId[]`, and `secondsSpent[]` columns, sketch an encoder still emitting the exact same V1 wire format. Which column invariants must hold to avoid scrambling records?
8. Design a cross-language test suite covering boundary values, independent test vectors, truncated inputs, unknown flags, and `Uint8Array` with `byteOffset > 0`. Why is testing `decode(encode(x)) === x` alone insufficient?

**Key takeaway:** **Byte order, field width, signedness, units, and offsets are part of the data contract**, not details to be inferred casually from RAM. When serializing in DOP, define a stable wire representation, encode/decode explicitly, preserve value ranges across JavaScript, Java, C++, and other platforms, test byte-for-byte, and manage versions. AoS, SoA, AoSoA, ECS layouts, and SIMD optimizations can evolve for performance; data consumers should never depend on those internal decisions.
