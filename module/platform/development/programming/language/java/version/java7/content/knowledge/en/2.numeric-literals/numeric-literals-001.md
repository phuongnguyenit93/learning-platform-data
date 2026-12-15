# Binary Literals and Reading Bit Representations in Java

## 1. What Is a Binary Literal?

A **binary integer literal** is a way of writing an integer directly in Java source code using the digits `0` and `1`. The prefix `0b` or `0B` tells the compiler that the digits that follow are in **base 2**, rather than base 10.

```java
int a = 0b1010;          // 10 in decimal
int b = 0B1010_0101;     // 165 in decimal
long c = 0b1_0000_0000L; // 256L, L suffix for the long type
```

The three notations `10`, `0b1010`, and `0xA` represent **the same integer value**; they only differ in how they are written in source code. Java has supported the `0b` syntax since Java 7, and this syntax continues to work normally in modern Java versions, including Java 17+.

Use binary literals when you want to show the reader each individual bit directly: status flags, masks, binary protocols, register configurations, access permissions, or data formats. For ordinary business calculations, writing decimal numbers is usually easier to read.

## 2. Syntax Rules to Remember

- Write only the digits `0` and `1` after `0b`/`0B`. For example, `0b102` is **invalid**.
- You may insert underscores `_` **between digits** to group them: `0b1101_0010`. The `_` character is a readability aid and **does not affect the value**. Do not place `_` immediately after the prefix, at the end of the literal, or right before the `L` suffix.
- There is no binary floating-point literal such as `0b1.01`. This syntax is for integers.
- A plain binary literal has type `int` (32 bits). Add `L` to give it type `long` (64 bits); you should use uppercase `L` to avoid confusing lowercase `l` with the digit `1`.
- The negative sign is a unary operator placed **before** the literal: `-0b101` has the value `-5`; the `0b` prefix itself has no sign.
- An `int` constant can be assigned to `byte`, `short`, or `char` when the constant value is within the target type's range; outside that range, you must choose a larger type or cast intentionally.

```java
byte maxByte = 0b0111_1111; // 127: valid
char letterA = 0b0100_0001; // 65: UTF-16 code unit for 'A'
long big = 0b1_0000_0000_0000_0000_0000_0000_0000_0000L; // 2^32

// byte invalid = 0b1000_0000; // Compile error: 128 exceeds byte range
byte wrapped = (byte) 0b1000_0000; // -128: casting retains the low 8 bits
```

For non-decimal `int` literals, all 32 bits can represent bit patterns whose highest bit is `1`; similarly, a 64-bit `long` literal can represent negative bit patterns as well. For example, `0b11111111_11111111_11111111_11111111` is an `int` equal to `-1`. Conversely, `0b1111_1111` has only eight binary digits and is an `int` equal to `255`. **Data type width and the number of digits written are two different things.**

## 3. How to Read a Bit Sequence as a Numeric Value

In binary, each position from right to left has a weight of `2^n`, starting with `n = 0` at the rightmost bit (the least significant bit, **LSB**). For example:

```text
  0b1010_0101
    |||| ||||
    7654 3210   ← bit index
```

| Bit position | 7 | 6 | 5 | 4 | 3 | 2 | 1 | 0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Weight | 128 | 64 | 32 | 16 | 8 | 4 | 2 | 1 |
| Bits of `1010_0101` | 1 | 0 | 1 | 0 | 0 | 1 | 0 | 1 |

The bits equal to `1` contribute `128 + 32 + 4 + 1 = 165`. Therefore, `0b1010_0101` equals `165`.

To read or construct a mask, you can go in the reverse direction: for example, if you need to set bits 7, 5, 2, and 0 to `1`, write `0b1010_0101`. Grouping 4 bits with an underscore makes it easy to compare with each hex digit: `1010 0101` corresponds to `0xA5`.

In an integer value of width `w`, bits are numbered `0` through `w - 1`. Bit 0 has weight `1`; bit 31 is the highest bit of `int`; bit 63 is the highest bit of `long`.

## 4. Data Type Width and Negative Numbers: Two's Complement

Java uses **two's complement** representation for signed integer types. The fixed width determines which bit is the sign bit and how a bit pattern is interpreted.

| Java Type | Width | Interpretation |
| --- | --- | --- |
| `byte` | 8 bits | Signed, from -128 to 127 |
| `short` | 16 bits | Signed, from -32768 to 32767 |
| `char` | 16 bits | Unsigned, from 0 to 65535; a UTF-16 code unit |
| `int` | 32 bits | Signed, from -2^31 to 2^31 - 1 |
| `long` | 64 bits | Signed, from -2^63 to 2^63 - 1 |

With an 8-bit `byte`, to represent `-5` in two's complement, take `5` as `0000_0101`, invert each bit to `1111_1010`, and add `1` to get `1111_1011`. When this pattern is **interpreted as a signed byte**, it is `-5`, whereas the same eight digits `0b1111_1011` written as an `int` literal equal `251`.

```java
int positive = 0b1111_1011;          // 251
byte negative = (byte) 0b1111_1011; // -5, keeps only the low 8 bits
int minusFive = -0b101;             // -5 of type int

// byte b = 0b1111_1011;            // Error: 251 is not in [-128, 127]
```

When `byte` or `short` participates in integer operations, Java normally **promotes them to `int` before computing**. For negative values, this process performs sign extension. Therefore, to view the exact low 8 bits of a `byte`, use `b & 0xFF`; to view the low 16 bits of a `short`, use `s & 0xFFFF`.

Do not assume that a bit sequence whose leading bit is `1` is always negative: `0b1000_0000` is the positive `int` 128, whereas the same eight bits cast to a signed `byte` equal -128. Java has no primitive `unsigned int` or `unsigned long` types; methods on `Integer`/`Long` support unsigned interpretation when needed.

## 5. Running a Sample Java 17+ Program

Save the following code into **`BinaryLiteralDemo.java`**.

```java
public final class BinaryLiteralDemo {
    public static void main(String[] args) {
        int value = 0b1010_0101;
        long count = 0B1_0000_0000L;
        int allOnes = 0b11111111_11111111_11111111_11111111;
        byte signedByte = (byte) 0b1111_1011;

        System.out.println(value);
        System.out.println(count);
        System.out.println(allOnes);
        System.out.println(signedByte);
        System.out.println(Integer.toBinaryString(value));
        System.out.println(Integer.toBinaryString(signedByte & 0xFF));
    }
}
```

Compile and run:

```bash
javac BinaryLiteralDemo.java
java BinaryLiteralDemo
```

Exact stdout:

```text
165
256
-1
-5
10100101
11111011
```

Explanation: `count` has the `L` suffix so it is a `long`; `allOnes` has 32 bits set to `1` so it is the two's complement `int` `-1`; `signedByte` retains only the low eight bits and is then interpreted as `-5`. The `Integer.toBinaryString` method returns a binary string **without the `0b` prefix**. The `& 0xFF` operation prevents sign extension from affecting the displayed result of a negative `byte`.

## 6. Reading and Manipulating Bits with Operators

Suppose `a = 0b1100` (12) and `b = 0b1010` (10). Bitwise operators act on the **bits of the operands**, regardless of whether the numbers were written in binary or decimal in the source code.

| Expression | Result | Meaning |
| --- | --- | --- |
| `a & b` | `0b1000` = 8 | AND: bit is 1 when both bits are 1 |
| `a \| b` | `0b1110` = 14 | OR: bit is 1 when at least one bit is 1 |
| `a ^ b` | `0b0110` = 6 | XOR: bit is 1 when the two bits differ |
| `~a` | `-13` | NOT: inverts **all 32 bits** of the `int` |
| `a << 1` | `0b11000` = 24 | Left shift by one position, vacating bits filled with 0 |
| `a >> 1` | `0b0110` = 6 | Arithmetic right shift, preserves the sign bit |
| `a >>> 1` | `0b0110` = 6 | Logical right shift, fills with 0 from the left |

**Note:** the `~` operator does not invert only the four `1100` digits visible in source; `a` is still a 32-bit `int`. Thus `~12 == -13`. If you only want to keep the low four bits, use `(~a) & 0b1111`, which yields `0b0011`.

For negative numbers, `>>` and `>>>` behave very differently:

```java
int n = -8;
System.out.println(n >> 1);  // -4: fills with sign bit 1 from the left
System.out.println(n >>> 1); // 2147483644: fills with 0 bit from the left
```

When shifting a `byte`/`short`, the operand is promoted to `int`; therefore `>>>` on a negative `byte` processes **32 bits**, and does not automatically perform an 8-bit shift. If you need to shift a byte as unsigned 8-bit data, mask it first, such as `(b & 0xFF) >>> 1`.

The shift distance for `int` effectively uses only the low 5 bits of the right-hand operand (`& 31`), while `long` uses the low 6 bits (`& 63`). Thus `1 << 32` equals `1`, **not** `2^32`; to produce bit 32, use `1L << 32`. Shift operations can also lose high bits or change the sign if they exceed the type's width.

## 7. Practical Example: Permission Masks and Checking Individual Flags

A suitable use case for bit representation is a small set of permissions, where each permission corresponds to **a distinct bit**:

```java
int READ = 0b0001;
int WRITE = 0b0010;
int EXECUTE = 0b0100;

int permissions = READ | WRITE;               // 0b0011: two permissions
boolean canWrite = (permissions & WRITE) != 0; // true
permissions |= EXECUTE;                       // 0b0111: add EXECUTE
permissions &= ~WRITE;                        // 0b0101: remove WRITE
permissions ^= READ;                          // 0b0100: toggle READ state
```

With the mask `1 << k` (k from 0 to 31 for `int`), common general operations are:

| Purpose | Expression pattern |
| --- | --- |
| Check bit k | `(value & (1 << k)) != 0` |
| Set bit k | `value \|= (1 << k)` |
| Clear bit k | `value &= ~(1 << k)` |
| Toggle bit k | `value ^= (1 << k)` |
| Extract bit k as 0 or 1 | `(value >>> k) & 1` |

Use parentheses when combining bitwise operations with comparisons: `(permissions & WRITE) != 0`. The `&`/`|` operators on integers are **bitwise**; `&&`/`||` are logical operators on boolean expressions with short-circuit evaluation.

When permissions or states are named enum values and do not need to map to an external binary format, `EnumSet` usually expresses business meaning more clearly than raw masks. For large, dynamically sized bit sets, consider `java.util.BitSet`.

## 8. Converting Between Bit Strings and Numbers

The standard APIs below still apply in modern Java:

```java
int x = Integer.parseInt("1010_0101".replace("_", ""), 2); // 165
String binary = Integer.toBinaryString(x);                 // "10100101"
String padded = String.format("%8s", binary).replace(' ', '0'); // "10100101"

byte signedByte = (byte) Integer.parseInt("11111011", 2); // -5
String byteBits = String.format("%8s",
        Integer.toBinaryString(signedByte & 0xFF)).replace(' ', '0');
// byteBits = "11111011"

int rawBits = Integer.parseUnsignedInt(
        "11111111111111111111111111111111", 2); // stores 32-bit pattern: -1 if read as signed
String unsignedDecimal = Integer.toUnsignedString(rawBits); // "4294967295"
long unsignedValue = Integer.toUnsignedLong(rawBits);       // 4294967295L
```

- `Integer.parseInt(s, 2)` accepts a **string of binary digits**, does not accept the `0b` prefix, and does not accept `_` characters; grouping characters in input data must be stripped if present.
- `Integer.toBinaryString(x)` does not add leading zeros when `x` is non-negative; for a negative `int`, it displays the full 32-bit two's complement pattern. `Long.toBinaryString` applies similarly to `long`.
- To represent the **exact 8 bits** of a byte, mask with `& 0xFF` and then pad. For external data, always specify the width (8/16/32/64 bits), which bit is signed, and endianness rules if transferring multi-byte sequences; binary literals **do not themselves define byte order** in memory or protocols.
- `parseUnsignedInt`, `toUnsignedString`, and `toUnsignedLong` allow processing the same 32 bits under an unsigned interpretation; the `int` variable itself still stores the same bit pattern. If you need to handle numbers larger than 64 bits or arbitrary-length bit sequences, see `BigInteger`/`BitSet` depending on your goal.

## 9. Common Mistakes and How to Avoid Them

1. **Confusing value and pattern:** `0b1111_1111` is the positive integer `255`; only when cast to `byte` does it become `-1`. Only a **32-bit** pattern of all `1`s is `-1` when interpreted as `int`.
2. **Confusing source prefix with string data:** Java accepts `0b1010` in *source code*, whereas `Integer.parseInt("0b1010", 2)` throws `NumberFormatException`. Strip the prefix before parsing.
3. **Assuming `toBinaryString` always prints a fixed number of bits:** `Integer.toBinaryString(5)` is `"101"`. To get eight bits, you must pad and mask to the exact width yourself.
4. **Using `~` and looking only at the written bits:** `~0b1010` does not equal `0b0101` when considering the full `int`; apply a mask such as `(~0b1010) & 0b1111`.
5. **Ignoring widening, sign, and overflow:** a negative `byte` is promoted to `int` with sign extension; shifts can lose bits. Use masks, `L`, and sufficiently wide types when needed.
6. **Missing parentheses in flag expressions:** write `(flags & MASK) != 0` to avoid operator precedence mistakes.
7. **Assuming digit order in a literal is endianness:** a literal describes a numeric value. Byte order only matters when serializing into multiple bytes or reading binary data.

## 10. Self-Check

**Question 1.** What is `0b1011_0010` in decimal? **Answer:** `128 + 32 + 16 + 2 = 178`.

**Question 2.** What is `0b1100 & 0b1010`? **Answer:** `0b1000` (8); only bit 3 is `1` in both operands.

**Question 3.** Why does `byte b = 0b1111_1111;` fail, while `byte b = (byte) 0b1111_1111;` is valid? **Answer:** the first literal is the positive `int` 255, which is outside the `byte` range. The explicit cast keeps the low eight bits and interprets them in two's complement as `-1`.

**Question 4.** How many `1` bits does `Integer.toBinaryString(-1)` print? **Answer:** 32 bits, because `-1` is an `int` with all 32 bits equal to `1`.

**Key Takeaway:** `0b` helps represent values using binary digits; `int`/`long` and casts determine width and sign; masks and shift operators help read or modify bits. Always check both the **numeric value** and the **representation width** when working with binary data.