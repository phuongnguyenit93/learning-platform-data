# Byte Order and Conversion in Data Exchange

A numeric value may be understood identically by two programs yet stored as bytes in different orders. If one program sends its raw memory region directly to another without agreeing on representation, the receiver may read the wrong value even though every single byte arrived intact.

The concept of **byte order (endianness)** describes the ordering of bytes within a multi-byte value. When exchanging data, both sides must agree on the **representation on the wire or in a file**, then convert between that representation and each side's internal storage. This task is part of runtimes and execution environments in general, not tied to a single programming language.

This lesson belongs to the **Data Representation** chapter of **RUNTIME_FUNDAMENTALS**. The focus is on how software represents, converts, and exchanges data across different processes, devices, or machines.

## 1. A Value and Its Byte Sequence

Computers store data as bits. Eight bits typically form one **byte**. A numeric value wider than one byte requires multiple bytes to represent.

For example, consider a 32-bit unsigned integer:

```text
Value: 0x12345678

Most significant -> least significant byte:
  0x12  0x34  0x56  0x78

Least significant -> most significant byte:
  0x78  0x56  0x34  0x12
```

The two byte sequences above represent the **exact same numeric value** if the reader knows which byte order is used. If the receiver assumes the wrong order, the resulting value will be different.

For data that is only one byte long, there is no endianness difference because there is only one byte. Byte order becomes an issue only when a value or data field spans multiple bytes.

## 2. Big-Endian and Little-Endian

Two common byte order conventions:

- **Big-endian:** the most significant byte (MSB) is placed at the lowest address or transmitted first in a sequential byte representation.
- **Little-endian:** the least significant byte (LSB) is placed at the lowest address or appears first in a sequential byte representation.

For the four-byte value `0x12345678`:

| Offset | Big-endian | Little-endian |
| --- | --- | --- |
| +0 | `0x12` | `0x78` |
| +1 | `0x34` | `0x56` |
| +2 | `0x56` | `0x34` |
| +3 | `0x78` | `0x12` |

Diagram:

```mermaid
flowchart LR
    V["32-bit value: 0x12345678"]
    V --> B["Big-endian"]
    V --> L["Little-endian"]
    B --> B1["12 34 56 78"]
    L --> L1["78 56 34 12"]
```

### 2.1. Big-Endian

The most significant byte comes first. When inspecting the byte sequence in ascending address order or transmission order, digits are read from high significance down to low significance.

### 2.2. Little-Endian

The least significant byte comes first. This approach is common across many modern CPU architectures, though you cannot assume every device uses it.

### 2.3. Byte Order Is Not Bit Order

Endianness refers to the **order of bytes**, not the order of bits within each byte. For instance, the byte `0x12` still has the bit pattern `00010010` in standard notation; big-endian/little-endian does not automatically reverse those bits.

## 3. Why Does Endianness Matter in Data Exchange?

Within a single process, most arithmetic operations use the data conventions supported by the CPU and execution environment. However, once data leaves its internal context, the receiver may store data differently.

Common scenarios:

- Two machines with different CPU architectures send data over a network.
- Two processes exchange shared memory or binary files.
- Peripheral devices and the CPU use different byte order conventions.
- A program reads a file created on another platform.
- A system persists data so multiple software versions can read it later.

If a sender grabs four bytes from little-endian memory and sends them as-is while the receiver interprets them as big-endian, the interpreted value will be inverted.

Example:

```text
Value to exchange: 0x12345678

Little-endian sender stores in memory:
  78 56 34 12

Sends raw four bytes:
  78 56 34 12

Receiver reads as big-endian:
  0x78563412   <- differs from original value
```

The transport delivered all bytes accurately; the bug lies in the **interpretation convention**.

## 4. Host Byte Order and Wire Byte Order

To avoid depending on the sender machine's architecture, exchange protocols typically define a fixed byte order, known as **wire byte order** or **network byte order** in networking contexts.

- **Host byte order:** the byte order used by the platform/CPU when storing multi-byte values in memory.
- **Wire byte order:** the byte order specified for data fields when transmitted over a channel.
- **File byte order:** the byte order specified in a binary file format.

In many traditional network protocols, **network byte order is big-endian**. This is a common convention, though it does not mean every modern network data format is forced to use big-endian. A specific protocol must explicitly state the byte order of each field.

General conversion flow:

```mermaid
flowchart LR
    A["Internal value<br/>host representation"] --> B["Convert to wire format"]
    B --> C["Byte sequence per protocol"]
    C --> D["Receive and validate byte sequence"]
    D --> E["Decode per wire format"]
    E --> F["Receiver's internal value"]
```

Key point: **conversion must follow the protocol specification**, not assumptions that the other machine shares the same architecture or storage layout.

## 5. Byte Order Conversion

Suppose a protocol specifies a 32-bit integer in big-endian. On a little-endian machine, the program needs to convert its internal value to a big-endian byte sequence before sending.

### 5.1. Converting from Value to Bytes

For the 32-bit value `0x12345678`, each byte can be extracted by bit position:

```text
byte[0] = (value >> 24) & 0xFF  -> 0x12
byte[1] = (value >> 16) & 0xFF  -> 0x34
byte[2] = (value >>  8) & 0xFF  -> 0x56
byte[3] =  value        & 0xFF  -> 0x78
```

This is a conceptual description. In implementation, ensure bit shifts and numeric types are properly defined, especially for signed types or differing widths.

### 5.2. Converting from Bytes to Value

Upon receiving four big-endian bytes `12 34 56 78`, they can be reassembled:

```text
value = (byte[0] << 24)
      | (byte[1] << 16)
      | (byte[2] <<  8)
      |  byte[3]

Result: 0x12345678
```

In production systems, use byte order conversion APIs or verified format decoders if provided by the platform. Manual byte assembly helps understand the principle, but requires checking buffer size, numeric width, sign, and overflow.

### 5.3. Byte Swap

A **byte swap** reverses the order of bytes within a multi-byte value. For the 32-bit example:

```text
0x12345678  ->  0x78563412
```

Byte swap is a useful operation when converting between opposite byte orders. However, **swapping is not always needed**: if host and wire order already match, conversion may simply be a copy or require no extra work. Also avoid swapping an entire buffer indiscriminately if the buffer holds multiple field types or variable-length fields.

## 6. Network Port Number Example

Suppose a protocol defines a port field as a 16-bit unsigned integer in network byte order (big-endian). The port has decimal value 4660, i.e., `0x1234`.

| Byte | Value |
| --- | --- |
| First byte | `0x12` |
| Second byte | `0x34` |

On a little-endian machine, the internal 16-bit representation in memory may be `34 12`. Before writing to the protocol, the program must emit the byte sequence `12 34`. The receiver reading as big-endian will recover the value 4660.

System APIs may offer host/network conversion functions for 16-bit and 32-bit numbers. Exact function names depend on the platform, while the principle remains unchanged: **convert numeric fields accurately according to the protocol convention**.

## 7. Endianness Is Not the Entire Data Format

Changing byte order solves only part of the problem. To exchange data reliably, both sides must also agree on other properties.

| Property | Question to agree on | Example |
| --- | --- | --- |
| Field width | How many bits/bytes? | 16-, 32-, or 64-bit integer |
| Signedness | Signed or unsigned? | `-1` differs from the maximum unsigned number |
| Byte order | Which byte comes first? | Big-endian or little-endian |
| Floating-point representation | Which standard? | IEEE 754 binary32 or binary64 |
| Text encoding | Which table decodes bytes into characters? | UTF-8 |
| Length and framing | How do we know where a field ends? | Length prefix or delimiter |
| Alignment/padding | Are there padding bytes between fields? | In-memory struct |
| Version/schema | How does field interpretation change across versions? | Version 1 vs. version 2 |
| Units and value range | What quantity does the number represent? | Milliseconds or seconds |

A buffer with the correct byte order can still be misread if the receiver mistakes a 32-bit field for 64-bit, treats a signed number as unsigned, or interprets a timestamp in different units.

## 8. Signed Integers and Floating-Point Numbers

### 8.1. Signed Integers

Many modern systems use **two's complement** representation for signed integers. Under that representation, the same bit sequence can be interpreted as negative or positive depending on type and width.

When designing a protocol, specify:

- Whether the field is signed or unsigned.
- Exact width.
- Negative number representation if not using the common convention.
- Byte order of the entire field.

For example, the value `-2` in 16-bit two's complement is `0xFFFE`. In big-endian, the two bytes are `FF FE`; in little-endian, `FE FF`. If the receiver uses a 16-bit unsigned type, the same bit pattern would be interpreted as 65534 instead of -2.

### 8.2. Floating-Point Numbers

If a protocol exchanges floating-point numbers, specify the format—such as **IEEE 754 binary32** or **binary64**—along with the field's byte order. Do not assume all platforms share the same floating-point representation, NaN/infinity rules, or special-value handling.

Reversing byte order does not transform one floating-point format into another. If a system uses an incompatible floating-point representation, the value must be converted arithmetically rather than merely swapping bytes.

### 8.3. Do Not Confuse Numbers with Character Strings of Numbers

The integer 4660 can be sent as:

- Two binary bytes: `12 34` in 16-bit big-endian.
- UTF-8 character string `"4660"`: four corresponding ASCII bytes.

These are two completely different formats. A character string does not have the endianness of a 16-bit integer; it has a text encoding.

## 9. Text Strings and Encoding

Text is also exchanged as bytes. Sender and receiver must agree on **character encoding**.

For example, UTF-8 represents characters using one to four bytes. A UTF-8 string is a byte sequence governed by encoding rules, not an array of 16-bit integers requiring endian swapping as if every two bytes were one character.

When handling strings, specify:

- Which encoding is used (e.g., UTF-8).
- Whether length is measured in bytes or characters.
- Whether there is a null terminator or a length prefix.
- How invalid byte sequences are handled.
- Unicode normalization rules if data needs text-equivalent comparisons.

**Do not swap bytes arbitrarily inside UTF-8 strings.** Reordering bytes can break the encoding and render the data undecodable.

## 10. Structs, Alignment, and Padding

An in-memory data structure may contain multiple fields:

```text
struct OrderHeader:
    version:  8 bits
    flags:    8 bits
    length:  32 bits
    order_id: 64 bits
```

On a given platform, the compiler or data layout mechanism may insert **padding bytes** to align fields according to architectural requirements. Struct size and field offsets can differ across compilers, ABIs, or packing configurations.

Therefore, sending a raw struct's memory region over a network or writing it straight to a file may not be portable:

- Padding may differ or contain uninitialized bytes.
- Type sizes may differ.
- Numeric field byte order may differ.
- Pointers and handles are valid only within the process that created them.
- Bit-fields may have compiler/ABI-dependent layout rules.

**Safer approach:** define an explicit wire format with clear offsets, widths, byte order, and encoding; serialize each field per specification rather than sending an internal structure directly.

## 11. Serialization and Deserialization

**Serialization** converts internal data into a representation suitable for storage or transmission. **Deserialization** parses that representation and reconstructs the data in the receiving environment.

General workflow:

```mermaid
flowchart TD
    A["Internal object / state"] --> B["Validate schema and values"]
    B --> C["Serialize each field"]
    C --> D["Wire/file representation"]
    D --> E["Receive bytes and check bounds"]
    E --> F["Parse header / framing"]
    F --> G["Decode by type, byte order, encoding"]
    G --> H["Validate data"]
    H --> I["Receiver's internal data"]
```

An exchange format should specify at minimum:

1. **Structure:** which fields appear and in what order.
2. **Types and widths:** whether each field is integer, float, string, or byte array; how many bytes it takes.
3. **Byte order:** which fields it applies to and which convention is used.
4. **Framing:** message length, delimiters, or separation mechanisms.
5. **Encoding:** how text or structured data is decoded.
6. **Versioning:** how fields are added, deprecated, or redefined.
7. **Validation:** value ranges, size limits, and validity conditions.

### 11.1. Wire Format Example

Suppose an order-creation message has the structure:

| Offset | Size | Field | Convention |
| --- | --- | --- | --- |
| 0 | 1 byte | Version | Unsigned integer |
| 1 | 1 byte | Message type | Unsigned integer |
| 2 | 2 bytes | Payload length | Unsigned 16-bit, big-endian |
| 4 | 4 bytes | Order ID | Unsigned 32-bit, big-endian |
| 8 | N bytes | Payload | UTF-8 per defined schema |

For instance, version = 1, message type = 2, payload length = 5, and order ID = 4660:

```text
01 02 00 05 00 00 12 34 [5-byte payload]
```

Multi-byte numeric fields are all big-endian. Payload is UTF-8, so integer byte swapping does not apply.

## 12. Validating Untrusted Data

Receivers should never assume every incoming byte is valid. Data can be truncated, wrong version, malformed encoding, or crafted deliberately to exhaust resources.

Critical checks:

- Does the buffer have enough bytes for the header and mandatory fields?
- Does payload length exceed the maximum allowed limit?
- Does `offset + length` overflow?
- Do field types and byte order match the version?
- Are values within valid ranges?
- Do strings have valid encoding and length bounds?
- Are mandatory fields missing or unsupported fields present?
- Can trailing garbage, duplicated data, or out-of-order messages be detected?

Do not allocate a huge buffer simply because a header declares a massive length. Validate bounds and arithmetic before allocating or accessing memory.

### 12.1. Versioning and Compatibility

When formats evolve, receivers need to know how to interpret data:

- **Backward compatibility:** newer versions can read old data according to defined rules.
- **Forward compatibility:** older versions can skip new fields if permitted by the format and policy.
- **Breaking change:** changing field type, byte order, or semantics can prevent old data from being read properly.

A version field in the header helps select the right parser/schema. Do not reuse a field code with a different meaning without a version discrimination mechanism.

## 13. Shared Memory and Binary Data Between Processes

Endianness also matters when multiple processes access a shared memory region. If processes run on the same machine and architecture, host byte order is usually identical; however, layout, alignment, type sizes, and synchronization rules must still be aligned.

If shared memory is used as a persistent format or may be opened by processes on different architectures, define an explicit representation just like a wire format:

- Store numbers in a fixed byte order.
- Use relative offsets instead of process-specific virtual pointers.
- Define structure version and size.
- Synchronize reads/writes so readers do not observe partially updated data.
- Validate data after another process initializes or recovers the memory region.

**Shared memory does not make data automatically portable.** It only provides a shared access region; participants still need to agree on how to interpret the bytes.

## 14. Common Misconceptions

**"Big-endian means reversed bit order."** Incorrect. Endianness refers to byte order of multi-byte values, not bit reversal within each byte.

**"A little-endian machine sending data must reverse the entire packet."** Incorrect. Only convert fields whose specified byte order differs from host order; strings, byte arrays, and single-byte fields must not be arbitrarily reversed.

**"Network byte order is always big-endian for every protocol."** Incorrect. Big-endian is a common convention in many traditional protocols; you must read each protocol's specification.

**"Two machines that are both little-endian can send raw structs."** Not necessarily. Alignment, padding, type sizes, ABI, pointers, and versions can still differ.

**"UTF-8 also needs endian byte swapping."** Incorrect. UTF-8 is a byte-stream encoding; do not byte-swap strings like multi-byte integers.

**"Changing byte order is enough to convert any format."** Incorrect. You still need types, signedness, widths, encoding, framing, alignment, and schema.

## 15. Self-Check

**Question 1.** How is the 32-bit value `0x12345678` represented as bytes in big-endian?

**Answer:** `12 34 56 78`, from most significant byte to least significant byte.

**Question 2.** How is the same value stored in little-endian?

**Answer:** `78 56 34 12`, with the least significant byte first.

**Question 3.** A little-endian program sends a 16-bit integer field in network byte order. What must it do?

**Answer:** Serialize the field into two bytes according to network byte order (commonly big-endian in traditional network protocols), rather than sending its internal byte order raw.

**Question 4.** Should the byte order of a UTF-8 string be reversed before sending it to another machine?

**Answer:** No. Keep the UTF-8 byte sequence intact and decode using the agreed encoding.

**Question 5.** Why can sending a raw struct's memory region fail even when both machines share the same endianness?

**Answer:** Because padding, alignment, type sizes, ABI, pointers, and structure versions can differ.

**Question 6.** A header declares a 4 GB payload length, yet the received buffer only has 20 bytes. What should the receiver do?

**Answer:** Reject or wait for the full data within configured limits and timeouts; never allocate or read out of bounds solely based on an unvalidated length.

**Key takeaway:** **Endianness** governs the byte order of multi-byte values. When exchanging data, explicitly define the **wire/file format**, then serialize and deserialize every field according to its exact width, signedness, byte order, encoding, framing, and version. Never send raw in-memory structures without a shared layout contract; data is only correct when both sender and receiver interpret it under the same convention.
