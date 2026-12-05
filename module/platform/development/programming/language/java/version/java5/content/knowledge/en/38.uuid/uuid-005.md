# Accessing the Two 64-Bit Halves of a UUID

## 1. A UUID has 128 bits and Java represents it with two longs

A UUID (Universally Unique Identifier) is a 128-bit identifier. In Java, the `java.util.UUID` class represents these 128 bits using two `long` values:

- `getMostSignificantBits()` returns the high 64 bits.
- `getLeastSignificantBits()` returns the low 64 bits.

Both methods return signed `long` types, but when working with UUIDs you must treat them as two 64-bit bit patterns. One half may be interpreted by Java as a negative number if its highest bit equals 1; that does not change the UUID's bit pattern.

Being able to access the two 64-bit halves is useful when storing, transmitting over binary protocols, indexing, comparing, logging, or converting UUIDs between text form and byte form. These APIs have existed since Java 5 and are still used in modern Java.

After this lesson, you can:

- Retrieve the two 64-bit halves of a UUID.
- Reconstruct a UUID from two long values.
- Format a bit pattern into a hex string padded to 16 digits for each half.
- Extract fields in the UUID structure using bit shifts and masks.
- Convert a UUID into 16 bytes and back according to a defined byte order.
- Avoid mistaking a negative long value for corrupted UUID data or reversed bytes.

## 2. Retrieving the two 64-bit halves

Example retrieving the two parts from an existing UUID:

```java
import java.util.UUID;

public class UuidHalvesExample {
    public static void main(String[] args) {
        UUID id = UUID.fromString(
                "00112233-4455-4677-8899-aabbccddeeff");

        long most = id.getMostSignificantBits();
        long least = id.getLeastSignificantBits();

        System.out.printf("most  = %016X%n", most);
        System.out.printf("least = %016X%n", least);
    }
}
```

Output:

```text
most  = 0011223344554677
least = 8899AABBCCDDEEFF
```

The standard UUID string consists of five hex groups:

```text
00112233-4455-4677-8899-aabbccddeeff
|       |    |    |    |
32 bit 16 bit 16 bit 16 bit 48 bit
```

In the standard representation, the first three groups lie in the most significant 64 bits; the last two groups lie in the least significant 64 bits. Therefore, for the example above:

- Most significant bits: `0011223344554677`.
- Least significant bits: `8899AABBCCDDEEFF`.

Hyphens only help humans read the UUID string. They are not data bits and are not stored in the two long values.

## 3. Formatting a long into 16 hex digits

`Long.toHexString(value)` converts a long value into a hex string without adding leading zeros. When logging or transmitting data, use a fixed 16-digit format for each half:

```java
long value = 0x00000000000000A5L;

System.out.println(Long.toHexString(value)); // a5
System.out.printf("%016X%n", value);         // 00000000000000A5
```

For negative values, the hex format still represents all 64 bits in two's complement:

```java
long bits = 0x8899AABBCCDDEEFFL;

System.out.println(bits < 0); // true
System.out.printf("%016X%n", bits); // 8899AABBCCDDEEFF
```

The highest bit of the pattern above is 1, so that exact same bit pattern is interpreted as a negative long. Do not use the sign of the long to conclude whether a UUID half is valid. When preserving data intact, format with a full 16 hex digits or write all 8 of its bytes.

## 4. Reconstructing a UUID from the two 64-bit parts

The constructor `new UUID(long mostSigBits, long leastSigBits)` takes the two bit halves directly:

```java
UUID original = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

long most = original.getMostSignificantBits();
long least = original.getLeastSignificantBits();

UUID restored = new UUID(most, least);

System.out.println(original);
System.out.println(restored);
System.out.println(original.equals(restored)); // true
```

The constructor does not generate a new UUID and does not validate the business purpose of the bits. It assembles the two bit patterns verbatim into a UUID. If the two long values are read in the wrong order, byte-swapped, or truncated before passing to the constructor, the resulting UUID will differ from the original UUID.

### 4.1. Round-trip via the two halves

A simple round-trip can be used to verify storage:

```java
static UUID copyUuid(UUID source) {
    long most = source.getMostSignificantBits();
    long least = source.getLeastSignificantBits();
    return new UUID(most, least);
}
```

For any UUID, the result of `copyUuid(source)` must equal `source` according to `UUID.equals()`. This is a suitable check for logic that splits and reassembles the two halves.

## 5. Field structure inside a UUID

A standard UUID is divided into fixed-size fields. When viewed through the two longs, the fields map as follows:

| UUID field | Width | Located in |
| --- | ---: | --- |
| time_low | 32 bits | High 32 bits of most significant bits |
| time_mid | 16 bits | Next 16 bits of most significant bits |
| time_hi_and_version | 16 bits | Low 16 bits of most significant bits |
| clock_seq_hi_and_reserved | 8 bits | High 8 bits of least significant bits |
| clock_seq_low | 8 bits | Next 8 bits of least significant bits |
| node | 48 bits | Low 48 bits of least significant bits |

The field names originate from the traditional UUID structure. Modern UUID versions may assign different meanings to certain bit regions; do not interpret every UUID like a legacy time-based UUID.

You can extract bit fields using unsigned shifts and masks:

```java
UUID id = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

long most = id.getMostSignificantBits();
long least = id.getLeastSignificantBits();

long timeLow = (most >>> 32) & 0xFFFFFFFFL;
long timeMid = (most >>> 16) & 0xFFFFL;
long timeHiAndVersion = most & 0xFFFFL;

long clockSeqHi = (least >>> 56) & 0xFFL;
long clockSeqLow = (least >>> 48) & 0xFFL;
long node = least & 0x0000FFFFFFFFFFFFL;

System.out.printf("time_low             = %08X%n", timeLow);
System.out.printf("time_mid             = %04X%n", timeMid);
System.out.printf("time_hi_and_version  = %04X%n", timeHiAndVersion);
System.out.printf("clock_seq_hi         = %02X%n", clockSeqHi);
System.out.printf("clock_seq_low        = %02X%n", clockSeqLow);
System.out.printf("node                 = %012X%n", node);
```

Output for the example string:

```text
time_low             = 00112233
time_mid             = 4455
time_hi_and_version  = 4677
clock_seq_hi         = 88
clock_seq_low        = 99
node                 = AABBCCDDEEFF
```

Using the `L` suffix on long masks ensures operations execute in 64 bits. The `>>>` operator is an unsigned right shift; it brings the desired bits down to the low positions without copying the sign bit.

## 6. Reading version and variant via the API

The two long parts contain both the version and variant bits. For normal usage, rely on the UUID API:

- `version()` returns the UUID version.
- `variant()` returns the UUID variant.

Example:

```java
UUID id = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

System.out.println(id.version()); // 4
System.out.println(id.variant()); // 2
```

In this UUID structure, the version sits in the high four bits of the `time_hi_and_version` field (that is, the four bits at positions 12 through 15 in most significant bits). The variant sits in the high bits of least significant bits. Using `version()` and `variant()` is clearer than repeating masks in many places.

Do not assume every UUID is version 4. Modern systems may use different versions, such as UUID version 7. How bits other than version/variant are interpreted must be based on the UUID version and the corresponding UUID generation specification.

In particular, do not read the three fields `time_low`, `time_mid`, and `time_hi_and_version` as a timestamp without confirming the UUID version and that version's rules. The methods `timestamp()`, `clockSequence()`, and `node()` only have meaning for the time-based UUID type supported by the API; they are not general-purpose accessors for all UUIDs.

## 7. Converting a UUID into a 16-byte array

A UUID has exactly 16 bytes. You can write the two long halves into a `ByteBuffer` in big-endian order:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

static byte[] toBytes(UUID id) {
    if (id == null) {
        throw new IllegalArgumentException("UUID must not be null");
    }

    ByteBuffer buffer = ByteBuffer.allocate(16);
    buffer.order(ByteOrder.BIG_ENDIAN);
    buffer.putLong(id.getMostSignificantBits());
    buffer.putLong(id.getLeastSignificantBits());
    return buffer.array();
}
```

With this order, bytes are written from most significant byte to least significant byte within each long. The resulting array corresponds to the 16 bytes of the UUID in standard order:

```text
00 11 22 33 44 55 46 77 88 99 AA BB CC DD EE FF
```

When a protocol or storage format specifies a particular byte order, set `ByteOrder` explicitly. Do not rely on the machine's native byte order.

## 8. Creating a UUID from a 16-byte array

Read the two longs back in the same byte order and call the constructor:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

static UUID fromBytes(byte[] bytes) {
    if (bytes == null || bytes.length != 16) {
        throw new IllegalArgumentException(
                "UUID must contain exactly 16 bytes");
    }

    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    buffer.order(ByteOrder.BIG_ENDIAN);

    long most = buffer.getLong();
    long least = buffer.getLong();
    return new UUID(most, least);
}
```

Length checking is necessary to avoid reading too little or too much data. In protocols with offsets or multiple consecutive fields, create a slice or set position/limit appropriately before reading; do not assume the entire buffer contains only the UUID.

You can test the round-trip:

```java
UUID original = UUID.fromString(
        "00112233-4455-4677-8899-aabbccddeeff");

byte[] bytes = toBytes(original);
UUID restored = fromBytes(bytes);

System.out.println(original.equals(restored)); // true
```

In this example, `toBytes()` is the conversion function from the previous section. Both sides must agree on the same byte order. If written in big-endian and read in little-endian, the two long halves will be byte-swapped and the UUID will no longer match the original.

## 9. Manual conversion between two longs and bytes

If you need to work with byte arrays without using ByteBuffer, you can extract each byte using unsigned right shift and masking:

```java
static void writeLongBigEndian(long value, byte[] target, int offset) {
    for (int i = 7; i >= 0; i--) {
        target[offset + (7 - i)] = (byte) (value >>> (i * 8));
    }
}

static long readLongBigEndian(byte[] source, int offset) {
    long value = 0L;
    for (int i = 0; i < 8; i++) {
        value = (value << 8) | (source[offset + i] & 0xFFL);
    }
    return value;
}
```

When reading bytes, `source[offset + i]` is a signed byte type in Java. The mask `0xFFL` turns the value into an unsigned byte before combining into the long. When writing, shifting and casting to byte extracts the exact low 8 bits on each iteration.

In typical applications, `ByteBuffer` is easier to read and less error-prone. Manual functions are mainly useful when byte format control is required or for learning how to assemble bits.

## 10. Do not confuse the two UUID halves with two business numbers

The two long values are a way to store a 128-bit pattern, not two independent numbers with business meaning. One half can be negative because its highest bit is 1; addition, subtraction, or arithmetic comparison on the two halves does not produce a meaningful UUID operation.

Do not:

- Treat most significant bits as a timestamp for every UUID.
- Treat least significant bits as always being a node or hardware address.
- Use arithmetic comparison of the two longs as a substitute for `UUID.compareTo()`.
- Drop leading zeros when serializing to a fixed-width hex string.
- Change the byte order of one half without changing the other half under the same contract.
- Manually alter version or variant bits after a UUID has already been generated.

If you need to compare UUIDs, use `equals()` or `compareTo()`. If you need canonical text, use `toString()`. If you need the two binary halves, use the two getters. Each API expresses the right intent and avoids redefining rules.

## 11. Common mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Thinking getters return positive numbers | `long` is signed, highest bit can be 1 | Treat the value as a 64-bit bit pattern |
| Using `Long.toHexString()` and ignoring leading zeros | Method does not pad to 16 digits | Use `%016X` when fixed representation is needed |
| Swapping the order of the two longs | Confusing most/least significant bits | Keep the exact order of constructor and getters |
| Reversing bytes before calling the constructor without reason | Alters the UUID bit pattern | Standardize byte order at the serialization layer |
| Reading an array of length other than 16 | A UUID requires exactly 128 bits | Check length before reading |
| Using signed right shift | Sign bit is copied when shifting right | Use `>>>` when extracting bit fields |
| Using int masks for long fields | Can lose high bits or cause sign extension | Use long literals like `0xFFFFL` and `0xFFFFFFFFL` |
| Interpreting time fields across all UUID versions | Layout may carry different meanings across versions | Check version and UUID specification |
| Treating node/clock sequence as always present | Not every version has those semantics | Use accessors only when the UUID version matches |
| Using two longs like two numbers to add/subtract | They are two halves of one identifier | Use UUID APIs for comparison and conversion |

## 12. Self-check exercises

1. With which two getters do you retrieve the two 64-bit halves of a UUID?
2. Why can one of the two long values be negative while the UUID is still valid?
3. Format a long into exactly 16 hex digits using Formatter.
4. Create a new UUID from the two retrieved halves and verify with equals().
5. Extract time_low, time_mid, and time_hi_and_version using shift/mask.
6. Extract clock sequence and node from least significant bits.
7. Use version() and variant() instead of manually reading the corresponding bits.
8. Why must you not interpret the timestamp fields of all UUIDs the same way?
9. Convert a UUID into 16 bytes using a big-endian ByteBuffer.
10. Read 16 bytes back into a UUID and verify round-trip.
11. Why is it necessary to mask a byte with 0xFF when assembling bytes into a long?
12. What happens if one side writes big-endian while the other reads little-endian?

## 13. Principles for applying in modern Java

- Use `getMostSignificantBits()` and `getLeastSignificantBits()` to access all 128 bits of a UUID intact.
- Use the constructor `UUID(long, long)` to reconstruct a UUID from the two halves.
- Treat a long as a 64-bit-wide bit pattern; do not infer validity from positive/negative sign.
- Use a full 16-hex-digit format for each half when logging or exchanging internal text formats.
- Use unsigned shifts and properly sized long masks when extracting fields.
- Prefer `version()` and `variant()` to read these two properties.
- Do not interpret timestamp, clock sequence, or node without verifying the corresponding UUID version.
- When converting to a byte array, standardize the 16-byte order per specification; use ByteBuffer and ByteOrder explicitly.
- Verify the byte array has exactly 16 bytes and test round-trip after serialization.
- Use `UUID.equals()`, `compareTo()`, and `toString()` for API-level identifier operations.

## References

- [Java SE 25 API – UUID](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UUID.html) — the two 64-bit getters, constructor, version, variant, and string conversion.
- [Java SE 25 API – ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html) — reading/writing longs and managing byte order.
- [Java SE 25 API – ByteOrder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteOrder.html) — big-endian and little-endian.
- [RFC 9562 – Universally Unique IDentifiers (UUIDs)](https://www.rfc-editor.org/rfc/rfc9562.html) — 128-bit UUID structure, fields, version, variant, and byte order.
