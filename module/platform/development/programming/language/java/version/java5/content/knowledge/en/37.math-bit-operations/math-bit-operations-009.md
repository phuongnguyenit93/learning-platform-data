# Integer and Long: numberOfLeadingZeros and numberOfTrailingZeros

## 1. Two Zero-Bit Counts at Either End of a Bit Pattern

Java provides two static methods in `Integer` and `Long` to find the first 1 bit when looking from either end of the binary representation:

- `numberOfLeadingZeros(value)` counts consecutive 0 bits starting from the most significant bit (MSB) downward.
- `numberOfTrailingZeros(value)` counts consecutive 0 bits starting from the least significant bit (LSB) upward.

`Integer` operates on a 32-bit width; `Long` operates on a 64-bit width. The methods count the entire bit pattern of the type, including the sign bit. They do not count 0 digits in a decimal string and do not skip the sign bit.

This lesson belongs to the **Math and Bitwise Operations** chapter of module **JAVA_VERSION_JAVA5**. The content focuses on the meaning of the two counts, special results when the input is 0 or negative, finding bit length and base-2 logarithm, iterating over 1 bits, checking powers of 2, alignment calculations, and common mistakes. These two APIs were introduced in Java 5 and still apply in modern Java.

## 2. Fixed Width of int and long

In Java, `int` is a 32-bit signed integer and `long` is a 64-bit signed integer. Bitwise operations operate on a bit pattern with the width of the type:

| Type | Width | Width Constant |
|---|---:|---|
| `int` | 32 bits | `Integer.SIZE` |
| `long` | 64 bits | `Long.SIZE` |

Bit at position 0 is the lowest bit (LSB). For int, the bit at position 31 is the highest bit (MSB); for long, the highest bit is at position 63.

~~~java
int leading = Integer.numberOfLeadingZeros(value);
int trailing = Integer.numberOfTrailingZeros(value);

int longLeading = Long.numberOfLeadingZeros(longValue);
int longTrailing = Long.numberOfTrailingZeros(longValue);
~~~

The result always lies between 0 and the type's width. A result equal to the width only occurs when all bits are 0.

Do not use another type's width when interpreting the result. For example, passing a sign-extended byte value into an Integer method still performs the count over 32 bits, not 8 bits.

## 3. Basic Example with Integer

Consider the value 16:

~~~java
int value = 16;

System.out.println(Integer.toBinaryString(value)); // 10000
System.out.println(Integer.numberOfLeadingZeros(value)); // 27
System.out.println(Integer.numberOfTrailingZeros(value)); // 4
~~~

The full bit pattern of an int has 32 bits:

~~~text
00000000 00000000 00000000 00010000
~~~

There are 27 zero bits on the left before the first 1 bit and 4 zero bits on the right after the lowest 1 bit.

| int Value | Hexadecimal | Leading zeros | Trailing zeros |
|---:|---|---:|---:|
| 1 | `0x00000001` | 31 | 0 |
| 2 | `0x00000002` | 30 | 1 |
| 8 | `0x00000008` | 28 | 3 |
| 16 | `0x00000010` | 27 | 4 |
| 255 | `0x000000FF` | 24 | 0 |
| 256 | `0x00000100` | 23 | 8 |

The returned value indicates the position of the first 1 bit from one side, not the total number of 1 bits. To count all 1 bits, use `Integer.bitCount(value)` or `Long.bitCount(value)`.

## 4. Basic Example with Long

Long has 64 bits, so the number of leading/trailing zeros can range from 0 to 64:

~~~java
long value = 256L;

System.out.println(Long.toBinaryString(value)); // 100000000
System.out.println(Long.numberOfLeadingZeros(value)); // 55
System.out.println(Long.numberOfTrailingZeros(value)); // 8
~~~

| long Value | Hexadecimal | Leading zeros | Trailing zeros |
|---:|---|---:|---:|
| 1L | `0x0000000000000001` | 63 | 0 |
| 2L | `0x0000000000000002` | 62 | 1 |
| 8L | `0x0000000000000008` | 60 | 3 |
| 256L | `0x0000000000000100` | 55 | 8 |

Do not convert a long to int just to use the Integer API. Casting can discard the upper 32 bits and cause incorrect counts.

## 5. Value 0: Result Equals the Full Width

When the input is 0, there is no 1 bit to stop the count. Java specifies that the result equals the full width:

~~~java
System.out.println(Integer.numberOfLeadingZeros(0)); // 32
System.out.println(Integer.numberOfTrailingZeros(0)); // 32

System.out.println(Long.numberOfLeadingZeros(0L)); // 64
System.out.println(Long.numberOfTrailingZeros(0L)); // 64
~~~

This is a useful rule, not a bug. It keeps the result always within a valid range and can serve as a sentinel indicating there are no 1 bits.

When using the result to compute bit indices or logarithms, handle the 0 case separately. For example, the formula `31 - Integer.numberOfLeadingZeros(value)` is only meaningful for positive ints; applying it directly to 0 produces a result that is not a valid logarithm.

## 6. Negative Numbers and Two's Complement Representation

`int` and `long` are signed types using two's complement representation. The bit-counting methods still look at the entire fixed bit pattern, not counting by absolute magnitude.

Because the highest bit of a negative number is 1:

- `Integer.numberOfLeadingZeros(value)` returns 0 for every negative int.
- `Long.numberOfLeadingZeros(value)` returns 0 for every negative long.

Trailing zeros still depend on the lower bits:

~~~java
System.out.println(Integer.numberOfLeadingZeros(-1)); // 0
System.out.println(Integer.numberOfTrailingZeros(-1)); // 0

System.out.println(Integer.numberOfLeadingZeros(-8)); // 0
System.out.println(Integer.numberOfTrailingZeros(-8)); // 3

System.out.println(Integer.numberOfLeadingZeros(Integer.MIN_VALUE)); // 0
System.out.println(Integer.numberOfTrailingZeros(Integer.MIN_VALUE)); // 31
~~~

`-1` has all bits equal to 1, so there are no 0 bits at either end. `-8` has a bit pattern ending in three 0 bits. `Integer.MIN_VALUE` has only the sign bit equal to 1, while the lower 31 bits are 0.

For long, `Long.MIN_VALUE` has one 1 bit at position 63 and 63 lower 0 bits, so leading zeros is 0 and trailing zeros is 63.

If business logic needs the bit count of the absolute magnitude, you cannot use the above results directly for negative numbers. Clearly define the input domain and how to handle the minimum value, because the absolute value of MIN_VALUE cannot be represented in the same signed type.

## 7. Finding the Position of the First 1 Bit

For a non-zero value:

- The lowest 1 bit position is `numberOfTrailingZeros(value)`.
- The highest 1 bit position is `SIZE - 1 - numberOfLeadingZeros(value)`.

~~~java
int value = 0x00000090; // 10010000

int lowestSetBitIndex =
    Integer.numberOfTrailingZeros(value);

int highestSetBitIndex =
    Integer.SIZE - 1 - Integer.numberOfLeadingZeros(value);

System.out.println(lowestSetBitIndex);  // 4
System.out.println(highestSetBitIndex); // 7
~~~

If `value == 0`, there is no 1 bit position. Index formulas need to check for zero beforehand:

~~~java
if (value != 0) {
    int lowest = Integer.numberOfTrailingZeros(value);
    int highest = Integer.SIZE - 1
        - Integer.numberOfLeadingZeros(value);
    // sử dụng lowest và highest
}
~~~

For long, replace `Integer.SIZE` with `Long.SIZE` and call the methods on `Long`.

## 8. Computing the Bit Length of a Non-Negative Integer

Bit length is the number of bits required to represent a positive integer in binary without leading zeros. For 0, the common convention is a bit length of 0.

For `value >= 0`:

\[
bitLength(value) = 32 - Integer.numberOfLeadingZeros(value)
\]

~~~java
static int bitLength(int value) {
    if (value < 0) {
        throw new IllegalArgumentException("value phải không âm");
    }

    return Integer.SIZE - Integer.numberOfLeadingZeros(value);
}
~~~

| value | Compact Binary | bit length |
|---:|---|---:|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 10 | 2 |
| 7 | 111 | 3 |
| 8 | 1000 | 4 |
| 255 | 11111111 | 8 |
| 256 | 100000000 | 9 |

For non-negative long:

~~~java
static int bitLength(long value) {
    if (value < 0L) {
        throw new IllegalArgumentException("value phải không âm");
    }

    return Long.SIZE - Long.numberOfLeadingZeros(value);
}
~~~

Do not apply this formula directly to negative numbers if the goal is the bit length of the magnitude. Specify handling for negative numbers and the MIN_VALUE case separately.

## 9. Computing floor(log2(n)) and ceil(log2(n))

For a positive integer `n`, the highest 1 bit position equals the floor of base-2 log:

\[
\lfloor \log_2(n) \rfloor = 31 - Integer.numberOfLeadingZeros(n)
\]

If you need the smallest integer exponent `k` such that `2^k >= n`, i.e. ceil(log2(n)), you can use:

\[
\lceil \log_2(n) \rceil = 32 - Integer.numberOfLeadingZeros(n - 1)
\]

The ceil formula requires `n > 1`; handle 1 and non-positive inputs separately.

~~~java
static int floorLog2(int n) {
    if (n <= 0) {
        throw new IllegalArgumentException("n phải dương");
    }

    return 31 - Integer.numberOfLeadingZeros(n);
}

static int ceilLog2(int n) {
    if (n <= 0) {
        throw new IllegalArgumentException("n phải dương");
    }

    if (n == 1) {
        return 0;
    }

    return 32 - Integer.numberOfLeadingZeros(n - 1);
}
~~~

| n | floor(log2(n)) | ceil(log2(n)) |
|---:|---:|---:|
| 1 | 0 | 0 |
| 2 | 1 | 1 |
| 3 | 1 | 2 |
| 8 | 3 | 3 |
| 9 | 3 | 4 |
| 16 | 4 | 4 |
| 17 | 4 | 5 |

For positive long, use `63 - Long.numberOfLeadingZeros(n)` for floor; for ceil, use `64 - Long.numberOfLeadingZeros(n - 1L)` after handling `n == 1`.

These formulas are commonly used in tree-like data structures, determining tree levels, choosing table sizes, or grouping by powers of two. Specify input bounds so that computing the next size does not overflow the integer range.

## 10. Recognizing Powers of 2

A positive integer is a power of 2 when its binary representation has exactly one 1 bit.

Common condition:

\[
n > 0 \quad \text{and} \quad (n \mathbin{\&} (n - 1)) = 0
\]

~~~java
static boolean isPowerOfTwo(int value) {
    return value > 0 && Integer.bitCount(value) == 1;
}

static int powerOfTwoExponent(int value) {
    if (value <= 0 || Integer.bitCount(value) != 1) {
        throw new IllegalArgumentException(
            "value phải là lũy thừa dương của 2"
        );
    }

    return Integer.numberOfTrailingZeros(value);
}
~~~

For a value with only one 1 bit, trailing zeros is the exponent of 2. For example, 16 has 4 trailing zeros, corresponding to `2^4`.

You can check directly using bitwise AND:

~~~java
static boolean isPowerOfTwoByMask(int value) {
    return value > 0 && (value & (value - 1)) == 0;
}
~~~

The condition `value > 0` is very important. If omitted, 0 also satisfies the bit expression, while negative numbers with the sign bit need to be handled under a different contract. For signed int, `1 << 31` produces `Integer.MIN_VALUE`, which is not positive; therefore the function above only accepts positive powers of 2 representable in the positive int range.

## 11. Trailing Zeros Indicate Divisibility by Powers of 2

For a non-zero integer, the number of trailing zeros in the bit pattern tells how many consecutive low bits are 0. For a positive integer, that is also how many times it can be divided consecutively by 2 while remaining an integer.

| Value | Binary | Trailing zeros | Factorization |
|---:|---|---:|---|
| 12 | 1100 | 2 | 12 = 3 × 2² |
| 40 | 101000 | 3 | 40 = 5 × 2³ |
| 96 | 1100000 | 5 | 96 = 3 × 2⁵ |
| 100 | 1100100 | 2 | 100 = 25 × 2² |

~~~java
static int powerOfTwoFactor(int value) {
    if (value <= 0) {
        throw new IllegalArgumentException("value phải dương");
    }

    return Integer.numberOfTrailingZeros(value);
}
~~~

If the odd part after stripping factors of 2 is needed, right-shift by the number of trailing zeros:

~~~java
int value = 40;
int shift = Integer.numberOfTrailingZeros(value);
int oddPart = value >> shift;

System.out.println(shift);   // 3
System.out.println(oddPart); // 5
~~~

For positive numbers, arithmetic right shift `>>` gives the desired result. For negative numbers, consider signed/unsigned shift and the goal of bit-pattern processing.

## 12. Extracting the Lowest 1 Bit Alone

A bit pattern can isolate its lowest 1 bit via the operation:

\[
lowestOneBit = value \mathbin{\&} (-value)
\]

~~~java
int value = 0x000000B0;

int lowest = value & -value;

System.out.printf("0x%08X%n", lowest); // 0x00000010
System.out.println(Integer.numberOfTrailingZeros(value)); // 4
~~~

`numberOfTrailingZeros(value)` returns the position of that bit; the AND operation returns a mask keeping only that bit.

Java also has built-in APIs `Integer.lowestOneBit(value)` and `Long.lowestOneBit(value)`. If only the mask is needed, prefer the API that directly expresses intent; if the position is needed, use the trailing-zeros counting method.

For value 0, there is no lowest 1 bit and `lowestOneBit(0)` returns 0. For `Integer.MIN_VALUE`, `value & -value` still returns `Integer.MIN_VALUE` due to two's complement overflow; do not infer that negation produced a positive absolute value.

## 13. Iterating Over All 1 Bits from Low to High

You can combine `numberOfTrailingZeros` with clearing the lowest 1 bit:

~~~java
int bits = 0x000000A4;

while (bits != 0) {
    int bitIndex = Integer.numberOfTrailingZeros(bits);

    System.out.println(bitIndex);

    bits &= bits - 1;
}
~~~

Output:

~~~text
2
5
7
~~~

`bits &= bits - 1` clears the lowest 1 bit in the bit pattern. The loop continues until no 1 bit remains.

This pattern also works on the sign bit if the int is treated as a 32-bit bitmap. For example, for a negative number, the sign bit can be visited as bit position 31. If business logic only accepts positive numbers, validate beforehand.

For long, use `Long.numberOfTrailingZeros(bits)` and `bits &= bits - 1L`. The loop runs once per 1 bit, suitable when the bit pattern is sparse compared to scanning all 32 or 64 positions fixedly.

## 14. Iterating Over 1 Bits of a Long

~~~java
long bits = 0x0000000100000080L;

while (bits != 0L) {
    int bitIndex = Long.numberOfTrailingZeros(bits);

    System.out.println(bitIndex);

    bits &= bits - 1L;
}
~~~

Output:

~~~text
7
32
~~~

Bit indices run from 0 to 63. Do not cast `bits` to int before counting because bits from 32 to 63 will be lost.

When processing masks from files or protocols, determine bit ordering per the specification. `numberOfTrailingZeros` always treats the lowest bit of the Java value as position 0; it does not interpret big-endian/little-endian byte order of the source data.

## 15. Computing Power-of-2 Alignment

Trailing zeros help check whether an offset is divisible by a power of 2. For a positive power-of-2 alignment:

~~~java
static boolean isAligned(long offset, long alignment) {
    if (alignment <= 0
            || (alignment & (alignment - 1L)) != 0L) {
        throw new IllegalArgumentException(
            "alignment phải là lũy thừa dương của 2"
        );
    }

    return (offset & (alignment - 1L)) == 0L;
}
~~~

For example, 8-byte alignment requires the lowest three bits of offset to all be 0. That is equivalent to `Long.numberOfTrailingZeros(offset) >= 3` when offset is non-zero, though checking with a mask is usually more direct.

You can take the count of lowest 0 bits to determine the natural alignment level of a non-zero offset:

~~~java
long offset = 40L;

int alignmentPower =
    Long.numberOfTrailingZeros(offset);

System.out.println(alignmentPower); // 3
~~~

Offset 40 is divisible by 8 but not by 16, so its maximum power-of-2 alignment level is `2^3`.

This is a bit and arithmetic technique. When dealing with native memory, file formats, or protocols, you must still follow the alignment and byte order specified by the API/specification; do not assume every address is safe to access merely because the offset is divisible by alignment.

## 16. Fixed-Width Representation When Debugging

`Integer.toBinaryString(value)` and `Long.toBinaryString(value)` do not add leading zeros for positive numbers. This is convenient for quick reading, but sometimes makes it hard to compare two fixed-width bit patterns.

You can format an int to 32 bits:

~~~java
static String toFixed32(int value) {
    String binary = Integer.toBinaryString(value);

    StringBuilder result = new StringBuilder();
    for (int i = binary.length(); i < Integer.SIZE; i++) {
        result.append('0');
    }

    return result.append(binary).toString();
}
~~~

For long, replace `Integer.toBinaryString` with `Long.toBinaryString` and use `Long.SIZE`.

When debugging, hexadecimal is usually more concise:

~~~java
int value = 0x00000090;

System.out.printf("0x%08X%n", value);
System.out.printf("%s%n", toFixed32(value));
~~~

Negative values converted to binary strings are represented by the full bit pattern of the signed type, so they usually have 32 or 64 characters. Distinguish the compact readable representation from the fixed-width bit pattern that the two methods are counting.

## 17. Using with Data Smaller Than int

`Integer` methods always count 32 bits. If the logical data is only 8 bits or 16 bits, constrain the meaningful bits before interpreting the result.

Example with an unsigned byte:

~~~java
int unsignedByte = byteValue & 0xFF;

int leadingZerosInByte =
    Integer.numberOfLeadingZeros(unsignedByte) - 24;

int trailingZerosInByte =
    unsignedByte == 0
        ? 8
        : Integer.numberOfTrailingZeros(unsignedByte);
~~~

`byteValue & 0xFF` widens the byte to a value in 0..255 without sign extension. Subtract 24 from the leading-zero count because 24 high bits of the int were added when widening the byte.

Similarly, for 16 bits:

~~~java
int unsignedShort = shortValue & 0xFFFF;

int leadingZerosIn16Bits =
    Integer.numberOfLeadingZeros(unsignedShort) - 16;
~~~

Handle zero according to the logical width: a zero byte has 8 trailing zeros, a zero short has 16, whereas the Integer API returns 32. Remember to adjust the result if the algorithm operates on a bitmap narrower than the Java type holding it.

## 18. Distinguishing leading/trailing zeros from bitCount and highest/lowestOneBit

The bit APIs of Integer and Long serve different goals:

| API | Result |
|---|---|
| `numberOfLeadingZeros(x)` | Number of consecutive 0 bits from MSB |
| `numberOfTrailingZeros(x)` | Number of consecutive 0 bits from LSB |
| `bitCount(x)` | Total number of 1 bits |
| `highestOneBit(x)` | Mask keeping only the highest 1 bit |
| `lowestOneBit(x)` | Mask keeping only the lowest 1 bit |

~~~java
int value = 0x00000090;

System.out.println(Integer.numberOfLeadingZeros(value)); // 24
System.out.println(Integer.numberOfTrailingZeros(value)); // 4
System.out.println(Integer.bitCount(value)); // 2
System.out.printf("0x%08X%n", Integer.highestOneBit(value)); // 0x00000080
System.out.printf("0x%08X%n", Integer.lowestOneBit(value));  // 0x00000010
~~~

Choose the API according to the required result. If bit index is needed, leading/trailing zeros is suitable. If a mask is needed, use highest/lowestOneBit. If the count of enabled bits is needed, use bitCount.

## 19. Common Mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking leading zeros skips the sign bit | Misinterpreting negative numbers | Remember the API counts on the full 32/64-bit pattern |
| Thinking trailing zeros of 0 is 0 | Wrong index or exponent calculation | Zero returns 32 for int and 64 for long |
| Using Integer results for long | Loses high-bit information | Use Long API |
| Using log2 formulas for 0 or negative numbers | Meaningless result | Validate positive input |
| Confusing leading/trailing zeros with number of 1 bits | Choosing the wrong API | Use bitCount when total 1 bits are needed |
| Forgetting to check 0 before getting bit position | Treating sentinel as a valid index | Handle zero separately |
| Using Integer API for byte without masking | Sign extension makes leading zeros wrong | Use `value & 0xFF` and adjust width |
| Treating negative numbers as absolute values when counting | Wrong bit position | Understand two's complement patterns or convert domain carefully |
| Casting long to int for counting | Loses upper 32 bits | Keep type long throughout |
| Using trailing zeros to check arbitrary alignment | Wrong for non-power-of-2 alignment | Validate alignment beforehand or use division/modulo |
| Using compact binary string to infer width | Miscounting represented bits | Format as fixed-width when debugging |

## 20. Practical Example: Analyzing a Permission Bitmap

A permission field can represent independent flags using bits:

~~~java
public final class PermissionBits {

    private static final int READ = 1 << 0;
    private static final int WRITE = 1 << 2;
    private static final int DELETE = 1 << 5;
    private static final int ADMIN = 1 << 7;

    public static void printEnabledPermissions(int mask) {
        int remaining = mask;

        while (remaining != 0) {
            int bitIndex =
                Integer.numberOfTrailingZeros(remaining);

            System.out.println("Enabled bit: " + bitIndex);

            remaining &= remaining - 1;
        }
    }

    public static boolean hasExactlyOneFlag(int mask) {
        return mask != 0 && Integer.bitCount(mask) == 1;
    }

    public static void main(String[] args) {
        int permissions = READ | DELETE | ADMIN;

        printEnabledPermissions(permissions);

        System.out.println(
            hasExactlyOneFlag(WRITE)
        ); // true
    }
}
~~~

With a mask containing READ, DELETE, and ADMIN, the loop prints bit positions 0, 5, 7. `numberOfTrailingZeros` finds the lowest enabled bit; `remaining & (remaining - 1)` clears that bit so the next iteration finds the next one.

In real applications, mask definitions should align with data contracts and check for unknown bits. If a field is treated as an unsigned 32-bit value from a protocol, clearly specify the conversion rules and do not interpret the sign bit as a positive numeric value arbitrarily.

## 21. Self-Check Exercises

### Exercise 1 — Integer 16

What do `Integer.numberOfLeadingZeros(16)` and `Integer.numberOfTrailingZeros(16)` return?

**Answer:** 27 and 4, because the 32-bit pattern has 27 zero bits before the single 1 bit and 4 zero bits after it.

### Exercise 2 — Long Zero

What does `Long.numberOfTrailingZeros(0L)` return?

**Answer:** 64, equal to the width of long.

### Exercise 3 — Negative Numbers

Why does `Integer.numberOfLeadingZeros(-1)` return 0?

**Answer:** The two's complement pattern of -1 has all 32 bits equal to 1, including the highest bit.

### Exercise 4 — Lowest Bit Position

Which method should be used to find the position of the lowest 1 bit of a non-zero int?

**Answer:** `Integer.numberOfTrailingZeros(value)`.

### Exercise 5 — Bit Length

For `n > 0`, what is the bit length formula for an int?

**Answer:** `Integer.SIZE - Integer.numberOfLeadingZeros(n)`.

### Exercise 6 — Power of 2

What is the common bit condition to check whether a positive int is a power of 2?

**Answer:** `n > 0 && (n & (n - 1)) == 0`.

### Exercise 7 — Counting All 1 Bits

Does `numberOfTrailingZeros` count the total number of 1 bits?

**Answer:** No. Use `Integer.bitCount` or `Long.bitCount`.

### Exercise 8 — 64-Bit Bitmap

When iterating over 1 bits of a long, why must `Long.numberOfTrailingZeros` be used?

**Answer:** Because Long counts all 64 bits; using Integer or casting to int can discard bits in the upper half.

## 22. Key Points When Applying in Modern Java

**`numberOfLeadingZeros` counts 0 bits from MSB; `numberOfTrailingZeros` counts 0 bits from LSB.** Integer always counts on 32 bits, Long on 64 bits. For value 0, both methods return the type width; for negative numbers, counting is still based on the two's complement pattern, so leading zeros equals 0.

These methods are useful for finding 1-bit positions, computing bit length and log2 for positive numbers, determining powers of 2, iterating over bitmaps, and analyzing alignment. Handle zero and negative domains per contract before using results as indices or exponents. Use the Integer or Long API matching the data width, and use bitCount/highestOneBit/lowestOneBit when the goal is counting 1 bits or obtaining a bit mask respectively.
