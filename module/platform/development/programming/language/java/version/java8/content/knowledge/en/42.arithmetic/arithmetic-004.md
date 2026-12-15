# `Byte.toUnsignedInt`, `Short.toUnsignedInt`, and Value Widening in Java

## 1. Why can a negative `byte` represent 255?

In Java, the primitive type `byte` is an 8-bit **signed** integer representing values from **-128 to 127**; `short` is a 16-bit **signed** integer from **-32768 to 32767**. However, in file formats, network protocols, images, embedded devices, or binary packets, those same 8 or 16 bits are frequently specified as **unsigned integers**:

| Bit width | Java storage type | Signed range | Unsigned interpretation range |
| --- | --- | --- | --- |
| 8 | `byte` | -128…127 | 0…255 |
| 16 | `short` | -32768…32767 | 0…65535 |

For example, the bit sequence `11111111` (hex `FF`) is stored by Java in a `byte` with value **-1**. Yet if a protocol defines this field as an **unsigned 8-bit integer**, that exact bit sequence means **255**, not -1.

Similarly, a `short` with all 16 bits set to 1 (`FFFF`) has signed value `-1` or unsigned value `65535` depending on the **data contract**.

The two core APIs in this lesson are:

```java
// Signatures from java.lang, available since Java 8.
public static int Byte.toUnsignedInt(byte value);
public static int Short.toUnsignedInt(short value);
```

Proper invocation of these static methods:

```java
byte b = (byte) 0xFF;
short s = (short) 0xFFFF;

int unsignedByte = Byte.toUnsignedInt(b);   // 255
int unsignedShort = Short.toUnsignedInt(s); // 65535
```

Java has no primitive types named `unsigned byte` or `unsigned short`. These methods **do not alter the original bits of `b`/`s`**; they place the bits into an `int` wide enough to represent the corresponding **unsigned** value.

This foundational knowledge has been available since Java 8 and **still applies in modern Java**, including applications running on JDK 17 and later. The lesson uses current APIs and avoids obsolete/legacy workarounds.

## 2. Two distinct mechanisms: sign extension and zero extension

### 2.1. Ordinary primitive widening: preserving the **signed value**

`byte -> int` or `short -> int` is a **widening primitive conversion**. For signed integer types, Java uses **sign extension**: repeating the sign bit into the newly added high-order bits on the left.

If the value is negative, the sign bit is `1`, so when widened to 32 bits, the new upper bits are also `1`.

```text
byte -1:
8 bits:   11111111                  = 0xFF

(int) b:
32 bits:  11111111 11111111 11111111 11111111
hex:      FFFFFFFF
signed:   -1
```

For `short -1`:

```text
short -1:
16 bits:           11111111 11111111  = 0xFFFF

(int) s:
32 bits:  11111111 11111111 11111111 11111111
signed:   -1
```

**Widening does not turn every number positive.** Ordinary widening preserves the **signed value**. Thus:

```java
byte raw = (byte) 255;

int a = raw;        // -1: sign extension
int b = (int) raw;  // -1: also sign extension
```

Whether you write the explicit `(int)` cast or not makes no difference to the result.

### 2.2. Unsigned widening: preserving **low bits**, zero-filling high bits

`Byte.toUnsignedInt(b)` preserves the lower 8 bits and sets the **upper 24 bits of `int` to 0**. `Short.toUnsignedInt(s)` preserves the lower 16 bits and sets the **upper 16 bits to 0**.

```text
Byte.toUnsignedInt((byte) 0xFF)

8 source bits:       11111111
32 result bits:      00000000 00000000 00000000 11111111
hex:                000000FF
int value:           255

Short.toUnsignedInt((short) 0xFFFF)

16 source bits:      11111111 11111111
32 result bits:      00000000 00000000 11111111 11111111
hex:                0000FFFF
int value:           65535
```

For non-negative source values, both widening approaches yield the same numerical value. They diverge when the sign bit of `byte`/`short` is 1.

### 2.3. Exact formulas

For a `byte` `b`:

```text
Byte.toUnsignedInt(b)
  = b                    if 0 <= b <= 127
  = b + 256              if -128 <= b < 0
  within [0, 255]
```

For a `short` `s`:

```text
Short.toUnsignedInt(s)
  = s                    if 0 <= s <= 32767
  = s + 65536            if -32768 <= s < 0
  within [0, 65535]
```

This is a **value interpretation of the same bit pattern**, not a recommendation to manually branch and add 256/65536 everywhere. In production code, prefer the standard library methods over hand-written conditionals.

## 3. Example 1 — signed widening vs. unsigned widening

Create **`WideningDemo.java`**:

```java
public class WideningDemo {
    public static void main(String[] args) {
        byte b = (byte) 0xFF;
        short s = (short) 0xFFFF;

        System.out.println("byteSigned=" + b);
        System.out.println("byteWiden=" + (int) b);
        System.out.println(
            "byteUnsigned=" + Byte.toUnsignedInt(b)
        );
        System.out.println("byteMask=" + (b & 0xFF));
        System.out.println(
            "byteUnsignedLong=" + Byte.toUnsignedLong(b)
        );

        System.out.println("shortSigned=" + s);
        System.out.println("shortWiden=" + (int) s);
        System.out.println(
            "shortUnsigned=" + Short.toUnsignedInt(s)
        );
        System.out.println(
            "shortMask=" + (s & 0xFFFF)
        );
        System.out.println(
            "shortUnsignedLong=" + Short.toUnsignedLong(s)
        );
    }
}
```

Run:

```bash
javac WideningDemo.java
java WideningDemo
```

Verified stdout on JDK 21:

```text
byteSigned=-1
byteWiden=-1
byteUnsigned=255
byteMask=255
byteUnsignedLong=255
shortSigned=-1
shortWiden=-1
shortUnsigned=65535
shortMask=65535
shortUnsignedLong=65535
```

**Explanation:**

- `(int)b` and `(int)s` preserve signed meaning: both equal `-1`.
- `Byte.toUnsignedInt`/`Short.toUnsignedInt` produce non-negative `int`s matching the 8/16-bit unsigned ranges.
- Bitmasks `b & 0xFF` and `s & 0xFFFF` produce identical results in this context, while `toUnsignedInt` states intent more explicitly.
- `Byte.toUnsignedLong` and `Short.toUnsignedLong` also exist since Java 8 and return the same unsigned values as `long`. This does not mean "the `byte`/`short` now holds 32 or 64 source bits"; it is merely the **result container type**.

## 4. Boundary value table to memorize

| Bit pattern | Java type value | Unsigned interpretation |
| --- | ---: | ---: |
| byte `0x00` | 0 | 0 |
| byte `0x7F` | 127 | 127 |
| byte `0x80` | -128 | 128 |
| byte `0xFF` | -1 | 255 |
| short `0x0000` | 0 | 0 |
| short `0x7FFF` | 32767 | 32767 |
| short `0x8000` | -32768 | 32768 |
| short `0xFFFF` | -1 | 65535 |

A very common mistake is assuming `0x80` equals 128 **in every expression**. Inside a `byte`, it is stored as -128; only unsigned conversion yields 128.

### Example 2 — `BoundaryDemo.java`

```java
public class BoundaryDemo {
    public static void main(String[] args) {
        byte[] bytes = {
            0,
            127,
            (byte) 128,
            (byte) 255
        };

        for (byte b : bytes) {
            System.out.printf(
                "byte signed=%d unsigned=%d%n",
                b,
                Byte.toUnsignedInt(b)
            );
        }

        short[] shorts = {
            0,
            32767,
            (short) 32768,
            (short) 65535
        };

        for (short s : shorts) {
            System.out.printf(
                "short signed=%d unsigned=%d%n",
                s,
                Short.toUnsignedInt(s)
            );
        }
    }
}
```

```bash
javac BoundaryDemo.java
java BoundaryDemo
```

Stdout:

```text
byte signed=0 unsigned=0
byte signed=127 unsigned=127
byte signed=-128 unsigned=128
byte signed=-1 unsigned=255
short signed=0 unsigned=0
short signed=32767 unsigned=32767
short signed=-32768 unsigned=32768
short signed=-1 unsigned=65535
```

There is no need to mentally decode negative bit values; convert to `int` before performing arithmetic, validation, or protocol logging.

## 5. Bit masks: `b & 0xFF` and `s & 0xFFFF`

In Java, applying the bitwise `&` operator to `byte`/`short` promotes the operand to `int` (*binary numeric promotion*). Therefore:

```java
byte b = (byte) 0xFF;

int x = b & 0xFF; // 255

short s = (short) 0xFFFF;

int y = s & 0xFFFF; // 65535
```

How `b & 0xFF` works:

```text
b is sign-extended to:       FFFFFFFF
mask:                        000000FF
AND:                         000000FF  -> 255
```

`s & 0xFFFF` similarly retains the lower 16 bits. Thus the following two pairs of expressions are equivalent in **value** for every source value:

```java
Byte.toUnsignedInt(b)  == (b & 0xFF)
Short.toUnsignedInt(s) == (s & 0xFFFF)
```

**Recommendation:** Use `toUnsignedInt` when you want readers to see clearly that the data is an **unsigned 8/16-bit integer**. Use a mask when manipulating **bitfields, bit extraction, or binary layouts** where the bitmask clarifies structure.

**Do not confuse types:** `b & 0xFF` returns `int`, not `byte`. If you cast the result back to `byte`, signed representation reappears:

```java
int u = ((byte) 0xFF) & 0xFF; // 255
byte back = (byte) u;         // -1
```

The same 8 bits are preserved; only the **value type and interpretation** differ.

## 6. Example 3 — reading a byte array and avoiding signed addition bugs

Suppose a binary array contains bytes `C8 FF 00 7F`, corresponding to four unsigned values `200, 255, 0, 127`. Adding the `byte` elements directly under Java arithmetic treats the first two bytes as `-56` and `-1`.

Create **`PacketArrayDemo.java`**:

```java
import java.util.Arrays;

public class PacketArrayDemo {
    public static void main(String[] args) {
        byte[] payload = {
            (byte) 0xC8,
            (byte) 0xFF,
            0x00,
            0x7F
        };

        int signedSum = 0;
        int unsignedSum = 0;

        for (byte b : payload) {
            signedSum += b;
            unsignedSum += Byte.toUnsignedInt(b);
        }

        System.out.println(
            "stored=" + Arrays.toString(payload)
        );
        System.out.println("signedSum=" + signedSum);
        System.out.println("unsignedSum=" + unsignedSum);
        System.out.println(
            "firstUnsigned=" +
            Byte.toUnsignedInt(payload[0])
        );
        System.out.println(
            "secondHex=" +
            String.format(
                "%02X",
                Byte.toUnsignedInt(payload[1])
            )
        );
    }
}
```

```bash
javac PacketArrayDemo.java
java PacketArrayDemo
```

Stdout:

```text
stored=[-56, -1, 0, 127]
signedSum=70
unsignedSum=582
firstUnsigned=200
secondHex=FF
```

Here `Arrays.toString(byte[])` prints **signed** values. It does not corrupt the stored bytes; bugs arise only if the consumer **reads signed values as unsigned numbers**. When processing packets, images, or files defined in terms of unsigned octets, use `Byte.toUnsignedInt(payload[i])`.

**Watch out for accumulation:** With very large counts, `int unsignedSum` can still overflow. Use `long` for large totals:

```java
// Illustrative snippet, independent of the demo class.
long total = 0;
for (byte b : payload) {
    total += Byte.toUnsignedInt(b);
}
```

Unsigned conversion **does not automatically prevent overflow in subsequent operations**.

## 7. Combining multiple bytes into an unsigned 16-bit integer

In binary protocols, two octets `FF FE` can represent an unsigned 16-bit number equal to `65534` in **big-endian** order.

Correct formula:

```java
int high = Byte.toUnsignedInt(wire[0]);
int low = Byte.toUnsignedInt(wire[1]);

int value = (high << 8) | low;
```

Bounds:

- `high` and `low` are both in `0..255`.
- `high << 8` is in `0..65280`, safe inside `int`.
- `value` is in `0..65535`, non-negative.
- No corruption from sign extension because each byte was interpreted as unsigned.

If you write `(wire[0] << 8) | wire[1]`, both bytes get sign-extended to `int`. Whenever either byte has its sign bit set, the result can be corrupted by the extended high bits. Apply conversion/masking **before shifting and ORing** to satisfy the contract.

### Example 4 — `CombineBytesDemo.java`

```java
public class CombineBytesDemo {
    public static void main(String[] args) {
        byte[] wire = {
            (byte) 0xFF,
            (byte) 0xFE
        };

        int high = Byte.toUnsignedInt(wire[0]);
        int low = Byte.toUnsignedInt(wire[1]);
        int unsigned16 = (high << 8) | low;

        short stored16 = (short) unsigned16;

        System.out.println("high=" + high);
        System.out.println("low=" + low);
        System.out.println("combined=" + unsigned16);
        System.out.println(
            "storedShort=" + stored16
        );
        System.out.println(
            "restored=" +
            Short.toUnsignedInt(stored16)
        );
        System.out.println(
            "hex=" +
            String.format("%04X", unsigned16)
        );
    }
}
```

```bash
javac CombineBytesDemo.java
java CombineBytesDemo
```

Stdout:

```text
high=255
low=254
combined=65534
storedShort=-2
restored=65534
hex=FFFE
```

**Meaning of `storedShort=-2`:** When casting `65534` to `short`, only the lower 16 bits are kept. Java interprets `FFFE` as signed -2. Calling `Short.toUnsignedInt(stored16)` properly restores 65534.

If you need to perform arithmetic in `0..65535`, **keep the value in `int`** within your application; cast to `short` only when an API or storage boundary requires exact 16-bit storage.

## 8. Endianness: valid unsigned conversion can still read the wrong byte order

Unsigned conversion resolves **sign-bit semantics**, not **byte order**.

Two bytes `AB CD`:

- Big-endian: `0xABCD` = **43981**.
- Little-endian: `0xCDAB` = **52651**.

Both are valid unsigned numbers, yet **only one reading** matches the protocol.

`ByteBuffer.getShort()` returns a **signed** `short`. Calling `Short.toUnsignedInt(...)` then interprets those 16 bits as unsigned. `ByteBuffer` can be configured with `ByteOrder.BIG_ENDIAN` or `ByteOrder.LITTLE_ENDIAN`.

### Example 5 — `EndiannessDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public class EndiannessDemo {
    public static void main(String[] args)
            throws Exception {
        byte[] wire = {
            (byte) 0xAB,
            (byte) 0xCD
        };

        short big = ByteBuffer.wrap(wire)
            .order(ByteOrder.BIG_ENDIAN)
            .getShort();

        short little = ByteBuffer.wrap(wire)
            .order(ByteOrder.LITTLE_ENDIAN)
            .getShort();

        System.out.println("bigSigned=" + big);
        System.out.println(
            "bigUnsigned=" +
            Short.toUnsignedInt(big)
        );
        System.out.println(
            "littleUnsigned=" +
            Short.toUnsignedInt(little)
        );

        try (DataInputStream input =
                new DataInputStream(
                    new ByteArrayInputStream(wire)
                )) {
            System.out.println(
                "streamUnsignedShort=" +
                input.readUnsignedShort()
            );
        }
    }
}
```

```bash
javac EndiannessDemo.java
java EndiannessDemo
```

Stdout:

```text
bigSigned=-21555
bigUnsigned=43981
littleUnsigned=52651
streamUnsignedShort=43981
```

`DataInputStream.readUnsignedShort()` reads two bytes in big-endian order and returns an `int` in `0..65535`. If the protocol uses little-endian, do not use this method directly without reordering bytes per specification. "Unsignedness" and "big/little endian" are **two independent decisions**.

**Practical risk:** The `short` type stores no endianness metadata inside its value. Endianness is solely how multiple bytes in a buffer, file, or wire stream are **ordered and read**.

## 9. Shifting and the `>>>` operator: a subtle bug with negative bytes

In Java, when a `byte`/`short` participates in a bit shift, it is promoted to `int` before shifting. That means the logical right shift `>>>` operates on the **32 bits of the sign-extended `int`**, not directly on the 8 bits of the `byte`.

For example, `byte b=(byte)0xF0` has signed value -16 and unsigned value 240.

```java
int bad = b >>> 4;
// Not 15! Because b is sign-extended before shifting.
```

When `b` is widened to `int -16`, its 32 bits are `FFFFFFF0`. Logical right shift by 4 bits yields `0FFFFFFF` = **268435455**.

Correct way to extract the upper 4 bits of an unsigned octet:

```java
int highNibble =
    Byte.toUnsignedInt(b) >>> 4; // 15

// Or:
int highNibble2 =
    (b & 0xFF) >>> 4; // 15
```

### Example 6 — `ShiftDemo.java`

```java
public class ShiftDemo {
    public static void main(String[] args) {
        byte b = (byte) 0xF0;
        short s = (short) 0xFF00;

        System.out.println("byteSigned=" + b);
        System.out.println(
            "arithmeticShift=" + (b >> 4)
        );
        System.out.println(
            "logicalShiftOnPromotedInt=" +
            (b >>> 4)
        );
        System.out.println(
            "unsignedHighNibble=" +
            (Byte.toUnsignedInt(b) >>> 4)
        );
        System.out.println(
            "unsignedLowNibble=" +
            (Byte.toUnsignedInt(b) & 0x0F)
        );
        System.out.println(
            "shortHighByte=" +
            (Short.toUnsignedInt(s) >>> 8)
        );
        System.out.println(
            "shortLowByte=" +
            (Short.toUnsignedInt(s) & 0xFF)
        );
    }
}
```

```bash
javac ShiftDemo.java
java ShiftDemo
```

Stdout:

```text
byteSigned=-16
arithmeticShift=-1
logicalShiftOnPromotedInt=268435455
unsignedHighNibble=15
unsignedLowNibble=0
shortHighByte=255
shortLowByte=0
```

Takeaway: **zero-extend/mask first**, then apply `>>>` when handling unsigned 8- or 16-bit protocol fields. The `>>>` operator does not automatically treat a `byte`/`short` variable as unsigned.

### 9.1. When to use `>>` and `>>>`

- `>>`: arithmetic right shift, preserving the sign bit after operand promotion.
- `>>>`: logical right shift, inserting zeros into high bits of the promoted operand type.
- With `byte`/`short`, the operand has already become an **`int`** when shifted.
- Call `toUnsignedInt`/mask before shifting when manipulating unsigned protocol data.

Do not apply the 32-bit `int` `>>>` rule blindly to deduce how an 8-bit `byte` behaves; account for the promotion step.

## 10. Narrowing casts and range checks before packing

`(byte)255` does not create a positive `byte` 255: Java retains the lower 8 bits, so the signed value is -1. `(short)65535` likewise has value -1.

This is a **narrowing primitive conversion**. If the input exceeds the intended unsigned integer range, casting silently keeps only the low bits and can **quietly lose data**:

```java
byte wrong = (byte) 256;  // 0
short wrong2 = (short) 65536; // 0
```

When parsing an unsigned field:

1. Read the input into a sufficiently wide `int` or `long`.
2. **Validate** the range `0..255` or `0..65535`.
3. Cast down to `byte`/`short` solely for bit storage.
4. When arithmetic or display is needed, call `toUnsignedInt` to read it back.

**Do not use `Byte.parseByte("255")` to parse an unsigned byte.** That method parses a **signed** `byte`, at most 127. For an unsigned 8-bit decimal string, use `Integer.parseInt` and validate the range.

### Example 7 — `CheckedConversionDemo.java`

```java
public class CheckedConversionDemo {
    static byte toByteBits(int unsigned) {
        if (unsigned < 0 || unsigned > 255) {
            throw new IllegalArgumentException(
                "uint8 out of range"
            );
        }
        return (byte) unsigned;
    }

    static short toShortBits(int unsigned) {
        if (unsigned < 0 || unsigned > 65535) {
            throw new IllegalArgumentException(
                "uint16 out of range"
            );
        }
        return (short) unsigned;
    }

    public static void main(String[] args) {
        byte b = toByteBits(
            Integer.parseInt("255")
        );
        short s = toShortBits(
            Integer.parseInt("65535")
        );

        System.out.println("signedByte=" + b);
        System.out.println(
            "roundTripByte=" +
            Byte.toUnsignedInt(b)
        );
        System.out.println("signedShort=" + s);
        System.out.println(
            "roundTripShort=" +
            Short.toUnsignedInt(s)
        );

        try {
            Byte.parseByte("255");
        } catch (NumberFormatException ex) {
            System.out.println(
                "signedByteParser=REJECTED"
            );
        }

        try {
            toByteBits(256);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                "byte256=REJECTED"
            );
        }

        try {
            toShortBits(65536);
        } catch (IllegalArgumentException ex) {
            System.out.println(
                "short65536=REJECTED"
            );
        }
    }
}
```

```bash
javac CheckedConversionDemo.java
java CheckedConversionDemo
```

Stdout:

```text
signedByte=-1
roundTripByte=255
signedShort=-1
roundTripShort=65535
signedByteParser=REJECTED
byte256=REJECTED
short65536=REJECTED
```

**Key takeaway:** The round-trip `int(0..255) → byte bits → Byte.toUnsignedInt` preserves values once range-validated. Unchecked casting `256 → byte 0` discards original data and can cause serious bugs in length, offset, checksum, or security-sensitive protocols.

For integer text from untrusted input, also check `null`, empty strings, signs, radix, string length, `NumberFormatException`, and domain rules. Never coerce arbitrary parse errors to 0 or 255 unless the contract explicitly mandates it.

## 11. Unsigned comparison: avoid signed ordering

Suppose two bytes carry unsigned semantics:

```text
low  = 127   -> signed  127
high = 200   -> signed  -56
```

Direct signed comparison evaluates `127 > -56`. Under unsigned semantics, however, `127 < 200`.

Java 9+ provides:

```java
Byte.compareUnsigned(byte x, byte y)
Short.compareUnsigned(short x, short y)
```

These are current APIs, yet **were added after Java 8**. If your source must compile for Java 8, use `Integer.compare(Byte.toUnsignedInt(x),Byte.toUnsignedInt(y))` and the equivalent for `short`. Distinguish the **Java 8 learning module** from newer JDK additions so you do not mistake Java 9 APIs for Java 8 features.

### Example 8 — `UnsignedCompareDemo.java`

```java
public class UnsignedCompareDemo {
    public static void main(String[] args) {
        byte low = 127;
        byte high = (byte) 200;

        short s1 = 32767;
        short s2 = (short) 65535;

        System.out.println(
            "byteSignedOrdering=" +
            (Byte.compare(low, high) > 0)
        );
        System.out.println(
            "byteUnsignedOrdering=" +
            (Byte.compareUnsigned(low, high) < 0)
        );
        System.out.println(
            "portableByteOrdering=" +
            (Integer.compare(
                Byte.toUnsignedInt(low),
                Byte.toUnsignedInt(high)
            ) < 0)
        );
        System.out.println(
            "shortSignedOrdering=" +
            (Short.compare(s1, s2) > 0)
        );
        System.out.println(
            "shortUnsignedOrdering=" +
            (Short.compareUnsigned(s1, s2) < 0)
        );
    }
}
```

```bash
# Example uses compareUnsigned(byte/short), requiring Java 9+.
javac UnsignedCompareDemo.java
java UnsignedCompareDemo
```

Stdout on JDK 21:

```text
byteSignedOrdering=true
byteUnsignedOrdering=true
portableByteOrdering=true
shortSignedOrdering=true
shortUnsignedOrdering=true
```

When sorting records by an unsigned `byte`/`short`, the comparator must use unsigned values. Sorting an unsigned protocol field with a signed comparator places `128..255` or `32768..65535` before non-negative values.

**Do not confuse `Byte.compareUnsigned` with `Byte.toUnsignedInt`:** the first returns the relative ordering of two values, while the second returns an unsigned numeric value.

## 12. Bitfields: decoding flags from a negative `byte`

A single `byte` can pack multiple independent bit fields. For example, `0b1011_0101` is:

```text
bit:       7 6 5 4 3 2 1 0
value:     1 0 1 1 0 1 0 1

hex:       B5
signed:    -75
unsigned:  181
```

We can extract:

- High 4 bits: `1011` = 11.
- Low 4 bits: `0101` = 5.
- Bit 7: 1.
- Bit 6: 0.
- Bit 4: 1.

Decoding should start with `int u = Byte.toUnsignedInt(flags)` so shift and mask expressions are easy to reason about.

### Example 9 — `BitfieldDemo.java`

```java
public class BitfieldDemo {
    public static void main(String[] args) {
        byte flags = (byte) 0b1011_0101;

        int u = Byte.toUnsignedInt(flags);

        System.out.println("signed=" + flags);
        System.out.println("unsigned=" + u);
        System.out.println(
            "upperNibble=" + (u >>> 4)
        );
        System.out.println(
            "lowerNibble=" + (u & 0x0F)
        );
        System.out.println(
            "bit7=" + ((u >>> 7) & 1)
        );
        System.out.println(
            "bit6=" + ((u >>> 6) & 1)
        );
        System.out.println(
            "bit4=" + ((u >>> 4) & 1)
        );
    }
}
```

```bash
javac BitfieldDemo.java
java BitfieldDemo
```

Stdout:

```text
signed=-75
unsigned=181
upperNibble=11
lowerNibble=5
bit7=1
bit6=0
bit4=1
```

**Do not infer semantics from bits alone:** bit 7 being 1 could represent a boolean flag, status bit, version, or part of an integer; consult the protocol specification. `toUnsignedInt` only interprets the **numeric value of the bit pattern**, not the field layout.

## 13. `InputStream.read()` already returns an unsigned `int` — do not cast to `byte` prematurely

A critical detail in `java.io`: `InputStream.read()` returns an **`int`**, with:

- `0..255` for a successfully read byte.
- `-1` when EOF is reached.

Why doesn't it return `byte`? Because `-1` is reserved as the **EOF sentinel**, while real byte values include `0xFF`. Returning a signed `byte` would conflate the two.

**Wrong:**

```java
// Anti-pattern: conflates EOF with data byte 0xFF.
byte raw = (byte) input.read();

// If input.read() returns -1 (EOF), raw = -1.
// If input.read() returns 255 (byte FF), raw is also -1.
```

**Right:**

```java
int value = input.read();

if (value == -1) {
    // EOF
} else {
    // value is guaranteed to be in 0..255.
}
```

`DataInputStream.readUnsignedByte()` also returns an `int` in `0..255`. `DataInputStream.readUnsignedShort()` returns an `int` in `0..65535` by reading 2 big-endian bytes. By contrast, `ByteBuffer.get()` returns a **signed `byte`**, so when reading via `ByteBuffer` call `Byte.toUnsignedInt(buffer.get())`.

### Example 10 — `StreamUnsignedDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.InputStream;

public class StreamUnsignedDemo {
    public static void main(String[] args)
            throws Exception {
        byte[] payload = {
            (byte) 0x80,
            (byte) 0xFF,
            0x01
        };

        try (InputStream in =
                new ByteArrayInputStream(payload)) {
            System.out.println("first=" + in.read());
            System.out.println("second=" + in.read());
            System.out.println("third=" + in.read());
            System.out.println("eof=" + in.read());
        }

        try (DataInputStream in =
                new DataInputStream(
                    new ByteArrayInputStream(payload)
                )) {
            System.out.println(
                "dataUnsignedByte=" +
                in.readUnsignedByte()
            );
        }
    }
}
```

```bash
javac StreamUnsignedDemo.java
java StreamUnsignedDemo
```

Stdout:

```text
first=128
second=255
third=1
eof=-1
dataUnsignedByte=128
```

When reading a byte stream one byte at a time, **keep the result as `int` until after checking EOF**. If you already have a `byte[]` or `ByteBuffer.get()`, you have a signed `byte`; when the protocol requires unsigned, call `Byte.toUnsignedInt`.

## 14. Unsigned conversion does not expand the protocol's bit width

When calling `Byte.toUnsignedInt`:

- Meaningful data bits remain **8**.
- The carrier type is a **32-bit `int`**, with its upper 24 bits set to zero.
- No new information is created.

Similarly, `Short.toUnsignedInt` preserves 16 meaningful bits and zero-fills the upper 16 bits.

This matters when writing values back to a protocol. An `int 255` can be encoded into byte `FF` if the field contract is `uint8`. However, `int 256` **cannot be encoded losslessly into a single byte**; reject or handle it per data policy rather than casting silently.

### 14.1. `byte` and `short` do not have automatic unsigned arithmetic

Once converted to an unsigned `int`, operations follow **`int` rules**:

```java
int u = Byte.toUnsignedInt((byte) 255);

int plusOne = u + 1; // 256, does not auto-wrap to 0
```

If the protocol defines modulo-256 arithmetic, apply an explicit mask:

```java
int wrapped = (u + 1) & 0xFF; // 0
```

Do not blindly append `&0xFF` after every addition because doing so can **mask overflow/range bugs**. For counts, lengths, offsets, or monetary amounts, a value of 256 for a `uint8` input should **fail**, not wrap.

### 14.2. Overflow after widening

`Short.toUnsignedInt` returns at most 65535, which fits in `int`. Yet **multiplying** two `uint16` numbers can exceed `Integer.MAX_VALUE`:

```java
// Illustrative example, Java:
int u = Short.toUnsignedInt((short) 0xFFFF);

int overflow = u * u;        // -131071 (int overflow)
long safe = (long) u * u;    // 4294836225
```

Promoting to `long` must occur **before the multiplication**, not afterward:

```java
long wrong = (long) (u * u); // int result already overflowed.
long right = (long) u * u;   // Exact in long.
```

Likewise, for unsigned bytes (up to 255), sums or accumulations over large datasets can still overflow `int`. Choose the numeric range for the **entire computation**, not just a single element.

### 14.3. Primitive widening to `long`

When a `byte`/`short` is widened directly to `long`, Java still **sign-extends** if the source is negative:

```java
byte b = -1;

long signed = b;                 // -1
long unsigned = Byte.toUnsignedLong(b); // 255
```

`Byte.toUnsignedLong` and `Short.toUnsignedLong` have existed since Java 8 and are convenient when the caller directly wants a `long`. If you are only working with `uint8`/`uint16` and have no need for `long`, `toUnsignedInt` is clear and wide enough.

## 15. Example 11 — exhaustive testing across the full domain instead of a few samples

For `byte` and `short`, the domains are small: 256 `uint8` values and 65,536 `uint16` values. A test suite can therefore verify **every single** value:

```java
Byte.toUnsignedInt((byte)i) == i
// for 0 <= i <= 255

Short.toUnsignedInt((short)i) == i
// for 0 <= i <= 65535
```

### `ExhaustiveRoundTripDemo.java`

```java
public class ExhaustiveRoundTripDemo {
    public static void main(String[] args) {
        int badByte = 0;
        int badShort = 0;

        for (int i = 0; i <= 255; i++) {
            if (Byte.toUnsignedInt((byte) i) != i) {
                badByte++;
            }
        }

        for (int i = 0; i <= 65535; i++) {
            if (Short.toUnsignedInt((short) i) != i) {
                badShort++;
            }
        }

        System.out.println("byteCases=256");
        System.out.println(
            "byteMismatches=" + badByte
        );
        System.out.println("shortCases=65536");
        System.out.println(
            "shortMismatches=" + badShort
        );
    }
}
```

```bash
javac ExhaustiveRoundTripDemo.java
java ExhaustiveRoundTripDemo
```

Stdout:

```text
byteCases=256
byteMismatches=0
shortCases=65536
shortMismatches=0
```

This test exhaustively covers **the entire unsigned `byte` and `short` domains**. It strongly verifies the bit-cast and `toUnsignedInt` round-trip, yet **does not automatically test** endianness, packet length limits, or protocol business rules; those require separate tests.

## 16. Differences from `char`, `int`, and other unsigned APIs

### 16.1. `char` widens via zero extension

`char` in Java is a 16-bit unsigned type for **UTF-16 code units**, not a signed `short`. When converting `char` to `int`, Java **zero-extends** rather than sign-extending:

```java
char c = '\uFFFF';

int fromChar = c; // 65535

short s = (short) 0xFFFF;
int fromShort = s; // -1

int interpreted = Short.toUnsignedInt(s); // 65535
```

**Do not treat `char` as a general-purpose `uint16` substitute in APIs:** `char` exists for characters and code units; using it for protocol numbers confuses field names and data semantics. For binary unsigned shorts, keeping `int` in computations and `short`/`byte[]` at storage boundaries is much clearer.

### 16.2. `Integer.toUnsignedLong` is not `Short.toUnsignedInt`

An `int` has 32 signed bits; `Integer.toUnsignedLong(int)` interprets it as `uint32` and returns a `long` in `0..4294967295`. It is an analogous utility, though outside the 8/16-bit focus of this lesson.

`Byte.toUnsignedInt`, `Short.toUnsignedInt`, `Byte.toUnsignedLong`, and `Short.toUnsignedLong` have existed since **Java 8**. `Byte.compareUnsigned` and `Short.compareUnsigned` appeared in **Java 9**. If your codebase enforces Java 8 source/target compatibility, check API versions when compiling; do not mistake newer features for Java 8 APIs.

### 16.3. Not every negative number "should be converted to unsigned"

Never blindly apply `Byte.toUnsignedInt` to every negative `byte`. If a value in medical or audio data is **specified as signed**, `-1` genuinely means -1. Converting it to 255 would **corrupt semantics**. Read the schema/data format first: unsigned conversion is valid only when the field is **defined as unsigned**.

## 17. Practical application scenarios

| Data | Storage/read type | Correct interpretation |
| --- | --- | --- |
| 8-bit unsigned pixel channel | `byte` in array | `Byte.toUnsignedInt(pixel)` |
| IPv4 address octet | `byte` | `0..255` via `toUnsignedInt` |
| Header flags byte | `byte` | `int u=Byte.toUnsignedInt(b)` then mask/shift |
| 16-bit unsigned sequence number | `short` | `Short.toUnsignedInt(s)` |
| Two big-endian bytes forming `uint16` | `byte[2]` | `(u0<<8)\|u1` |
| Reading 2 bytes from `DataInputStream` | `int` | `readUnsignedShort()` is already unsigned |
| `ByteBuffer.getShort()` | `short` | `Short.toUnsignedInt(buffer.getShort())` |
| `InputStream.read()` | `int` | Already `0..255`; `-1` means EOF |
| Parsing `"255"` into `uint8` | `int` parse | `Integer.parseInt`, validate `0..255`, cast |
| Multiplying two `uint16` values | `int` inputs | Convert to `long` before multiplying |
| Sorting unsigned bytes | `byte` | `Byte.compareUnsigned` (Java 9+) or convert then compare |
| Signed offset/sample values | `byte`/`short` | Keep signed; **do not** auto-convert |

### 17.1. Reading lengths and offsets from untrusted data

A protocol with a `uint16` length field read via `Short.toUnsignedInt` can return up to 65535. Before using it as an offset or index, verify:

- The buffer has enough bytes to read the header.
- Endianness is right.
- The length field satisfies the spec and does not exceed business maximums.
- It does not exceed `buffer.remaining()` when reading the payload.
- When computing `offset + length`, prevent overflow and check bounds.
- No signed-negative length is slipping past validation.

**Unsigned conversion is not validation.** It merely turns bits into a non-negative number fitting the representable range; protocol rules and memory safety bounds still must be enforced.

### 17.2. Writing unsigned values back

If an API accepts an `int` in `0..255`, you may cast down to `byte` to **store the exact 8 bits** after validation. When calling `OutputStream.write(int)`, it writes the lowest 8 bits of the `int`; to preserve the `uint8` contract, validate the input beforehand:

```java
// Illustrative snippet:
int code = 255;

if (code < 0 || code > 255) {
    throw new IllegalArgumentException("uint8");
}

output.write(code);
```

Calling `write(256)` simply writes the low byte `00` per API contract without reporting out-of-range input. Therefore **validate range before writing**, rather than relying on casting or bit truncation for validation.

## 18. Common mistakes to avoid

### Mistake 1 — Assuming `(int)` cast performs unsigned conversion

`(int)((byte)0xFF)` equals -1, not 255. Use `Byte.toUnsignedInt`.

### Mistake 2 — Assuming widening to `long` zero-extends

`long x = (byte)-1` is still -1. Use `Byte.toUnsignedLong` if you need 255.

### Mistake 3 — Thinking an unsigned `short` can always fit as a positive signed `short`

`65535` cannot be a positive `short` value; store the bits via `(short)65535` and read the number back with `Short.toUnsignedInt`.

### Mistake 4 — Casting before range validation

`(byte)256` becomes 0; `(short)65536` becomes 0. Validate `0..255`/`0..65535` as `int` first.

### Mistake 5 — Using `Byte.parseByte("255")` to read `uint8`

That parser expects a signed `byte`. Use `Integer.parseInt` and validate the range.

### Mistake 6 — Applying `>>>` directly on a negative `byte`

The operand gets sign-extended to `int`. Use `Byte.toUnsignedInt` or mask before shifting.

### Mistake 7 — Combining two bytes with shift/OR without masking

Negative bytes undergo sign extension. Convert each byte to unsigned `int` before combining.

### Mistake 8 — Confusing endianness with signedness

`Short.toUnsignedInt` does not fix byte order. Select big/little-endian according to the format.

### Mistake 9 — Casting `InputStream.read()` to `byte` before checking EOF

`-1` (EOF) and `255` (FF) both become `byte` -1. Keep the result in `int` until after checking EOF.

### Mistake 10 — Using `Arrays.toString(byte[])` to read unsigned octets

It prints signed values. Format via `Byte.toUnsignedInt` when displaying unsigned data.

### Mistake 11 — Using `Byte.compare` when unsigned ordering is required

Octets `≥128` are negative, so sorting is wrong. Use `compareUnsigned` (Java 9+) or compare converted values.

### Mistake 12 — Calling `compareUnsigned` without checking Java 8 compatibility

`Byte.compareUnsigned`/`Short.compareUnsigned` were added in Java 9; for Java 8 source, use `Integer.compare(Byte.toUnsignedInt(...),...)`.

### Mistake 13 — Thinking `toUnsignedInt` prevents all subsequent overflow

`int u=65535; u*u` overflows. Promote operations needing larger ranges to `long` beforehand.

### Mistake 14 — Masking every computed result to "make it fit"

`(value & 0xFF)` is modulo 256, which hides out-of-range values. Use it only when the protocol specifies wrapping.

### Mistake 15 — Assuming every negative `byte` must be unsigned

If a field is specified as signed, -1 can be a valid value. The schema decides.

### Mistake 16 — Confusing storage width with value container width

`Byte.toUnsignedInt` returns a 32-bit `int`, yet the data still represents only 8 bits of information; payload size does not change.

### Mistake 17 — Using `char` in place of unsigned `short` without reason

`char` is a UTF-16 code unit; it has zero-extension rules, yet is not a general numeric `uint16` type suited to arbitrary APIs.

### Mistake 18 — Reading a length field without checking `remaining()`/buffer bounds

Unsigned `0..65535` does not imply the value is valid for the actual packet size. Validate both length and offsets.

## 19. Code review checklist

1. Does the data format define the field as signed or unsigned?
2. Is the field 8 or 16 bits wide?
3. Is the bit container a `byte`, `short`, `byte[]`, or `ByteBuffer`?
4. Is `InputStream.read` handled as an `int` in `0..255`?
5. Is EOF checked on `int` before casting to `byte`?
6. When widening `byte`/`short`, is sign extension or zero extension needed?
7. Are `Byte.toUnsignedInt`/`Short.toUnsignedInt` used instead of `(int)` casts when unsigned is needed?
8. If using masks, are `0xFF` and `0xFFFF` applied accurately?
9. Do shifts run on an `int` that has already been zero-extended?
10. Is big/little-endian determined before combining multiple bytes?
11. Is `ByteBuffer.getShort` converted when the field is `uint16`?
12. Is text input parsed into a wide type and validated against `0..255`/`0..65535`?
13. Does narrowing cast to `byte`/`short` occur **after** validation?
14. Are length, offset, and count fields checked against business and buffer bounds?
15. Is overflow in additions/multiplications avoided by using `long` before the operation where needed?
16. When sorting or comparing, are the semantics unsigned?
17. Was the target JDK version checked before using `Byte.compareUnsigned`/`Short.compareUnsigned`?
18. Are `0`, max signed, min signed, and max unsigned tested?
19. Are byte `0x80`, `0xFF` and short `0x8000`, `0xFFFF` tested?
20. Is endianness tested with asymmetric byte pairs like `AB CD`?
21. Are all 256/65,536 round-trip cases tested when feasible?
22. Are valid unsigned values prevented from being confused with EOF or negative errors?
23. When writing to a protocol, is range validated before `OutputStream.write` or casting?
24. Do logs/displays of unsigned octets show `0..255` accurately?
25. Is field interpretation documented so maintainers do not guess from the Java type?

## 20. Self-check questions

**1.** `byte b=(byte)0xFF; int x=b;` — what is `x`?

**Answer:** -1 due to sign extension.

**2.** What is `Byte.toUnsignedInt((byte)0xFF)`?

**Answer:** 255.

**3.** What is `Short.toUnsignedInt((short)0xFFFF)`?

**Answer:** 65535.

**4.** Is `(int)(short)-1` equal to 65535?

**Answer:** No, it is -1.

**5.** Do `Byte.toUnsignedInt(b)` and `b & 0xFF` always have the same value?

**Answer:** Yes, for every `byte b`.

**6.** What is the matching mask for `short`?

**Answer:** `s & 0xFFFF`.

**7.** When can `(byte)255` be a valid way to store data?

**Answer:** When the input has been validated as an unsigned 8-bit value and you need to store the exact 8 bits `FF`. The `byte` value displays as -1.

**8.** Why does `Byte.parseByte("255")` throw an error?

**Answer:** Because the parser accepts signed bytes up to 127.

**9.** What does `InputStream.read()` return for byte `FF`?

**Answer:** 255, not -1.

**10.** When does `InputStream.read()` return `-1`?

**Answer:** At EOF.

**11.** Why does `b>>>4` with `b=(byte)0xF0` not evaluate to 15?

**Answer:** Because `b` is sign-extended to `int` before the logical right shift.

**12.** What `uint16` value do big-endian bytes `FF FE` form?

**Answer:** 65534.

**13.** Does `ByteBuffer.getShort()` return a signed or unsigned `short`?

**Answer:** Signed `short`. Call `Short.toUnsignedInt` if the field is unsigned.

**14.** Do big-endian `AB CD` and little-endian `AB CD` represent the same `uint16` value?

**Answer:** No; they represent 43981 and 52651, respectively.

**15.** Has `Byte.compareUnsigned` existed since Java 8?

**Answer:** No, since Java 9. Java 8 can compare `Integer.compare(Byte.toUnsignedInt(a),Byte.toUnsignedInt(b))`.

**16.** Does `Byte.toUnsignedInt` modify the bits in the original `byte`?

**Answer:** No, it only interprets them as an `int` via zero extension.

**17.** Why is `65535*65535` dangerous in `int`?

**Answer:** The product 4294836225 exceeds the signed `int` range; convert to `long` before multiplying.

**18.** Are `char` and `short` widened to `int` the same way?

**Answer:** No; `char` zero-extends, while signed `short` sign-extends.

**19.** Why is testing all 65,536 `short` values useful?

**Answer:** It exhaustively verifies round-trip bit interpretation for every `uint16`, leaving no boundary untested.

**20.** Should you always apply `toUnsignedInt` to any negative `byte`?

**Answer:** No, only when the data format specifies the field as unsigned.

**21.** If a `uint8` field holds 256, can casting to `byte` and reading back as unsigned recover 256?

**Answer:** No, you get 0 because 256 does not fit in 8 bits.

**22.** Is calling `toUnsignedInt` on a length field enough to make buffer reads safe?

**Answer:** Not yet; you still must validate length bounds, `buffer.remaining()`, and offset overflow.

## 21. Maintained official documentation

- [Oracle Java SE 25 — Byte](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Byte.html): `toUnsignedInt`, `toUnsignedLong`, `compareUnsigned`, signed `parseByte`.
- [Oracle Java SE 25 — Short](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Short.html): `toUnsignedInt`, `toUnsignedLong`, `compareUnsigned`, `parseShort`.
- [Java Language Specification §5.1.2 — Widening Primitive Conversion](https://docs.oracle.com/javase/specs/jls/se26/html/jls-5.html): sign extension of signed integers, zero extension of `char`.
- [Oracle Java SE 25 — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html): `read()` returns `int` `0..255` or `-1` on EOF.
- [Oracle Java SE 25 — DataInputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/DataInputStream.html): `readUnsignedByte()`/`readUnsignedShort()`.
- [Oracle Java SE 25 — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): `get()`, `getShort()`, and byte order.
- [Oracle Java SE 25 — Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): `parseInt` and integer interpretation utilities.

**Key takeaway:** `byte`/`short` are always signed in Java; widening via `(int)` performs **sign extension**. `Byte.toUnsignedInt` and `Short.toUnsignedInt` perform **zero extension at 8/16-bit width**, yielding ranges `0..255` and `0..65535`. They **do not alter the underlying bits**, nor do they automatically handle endianness, overflow, validation, or protocol framing. Convert to unsigned `int` when data semantics call for it, validate range before writing/casting, and keep types wide enough for subsequent arithmetic.
