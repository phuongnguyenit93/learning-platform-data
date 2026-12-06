# Integer and Long: highestOneBit and lowestOneBit

`Integer.highestOneBit(int)` and `Long.highestOneBit(long)` produce a bit mask keeping only the highest-position 1 bit in the input bit pattern. Similarly, `lowestOneBit()` keeps only the lowest-position 1 bit. If the input is 0, both return 0.

These two methods return a **bit mask value**, not a bit index. They are useful when checking powers of 2, finding the most significant bit, isolating the lowest bit, or iterating over flags in a bit mask. For negative numbers, they still operate on the bit pattern of the 32-bit `int` or 64-bit `long`; the sign bit is also a valid 1 bit.

These methods belong to the standard API since Java 5 and are still used in modern Java.

## 1. Bit Patterns and Bit Positions

Java has two signed integer types commonly used for bit operations:

| Type | Width | Bit Positions |
| --- | ---: | --- |
| `int` | 32 bits | 0 to 31 |
| `long` | 64 bits | 0 to 63 |

Position 0 is the lowest bit (least significant bit, LSB). Position 31 of `int` and position 63 of `long` are the highest bit, which is also the sign bit in signed representation.

For example, the value `0x000000B4` has the low bit pattern:

```text
0xB4 = 1011 0100
       ^      ^
       |      +-- bit 2 là bit 1 thấp nhất
       +--------- bit 7 là bit 1 cao nhất
```

Therefore:

- `highestOneBit(0xB4)` returns `0x80`.
- `lowestOneBit(0xB4)` returns `0x04`.

The result is a value with exactly one 1 bit, if the input is non-zero.

## 2. highestOneBit(): Keeping the Highest 1 Bit

`Integer.highestOneBit(value)` returns an `int` containing only the highest 1 bit in `value`. All remaining bits are 0:

```java
int value = 0x000000B4;

int highest = Integer.highestOneBit(value);

System.out.println(Integer.toHexString(highest)); // 80
```

For `0xB4`, the highest 1 bit is at position 7, so the resulting mask is `1 << 7`, i.e., `0x80`.

Other examples:

| Input | Compact Bit Pattern | highestOneBit |
| --- | --- | --- |
| `0x00000001` | `...0001` | `0x00000001` |
| `0x0000000B` | `...1011` | `0x00000008` |
| `0x000000B4` | `...10110100` | `0x00000080` |
| `0x40000000` | bit 30 is set | `0x40000000` |
| `0x00000000` | all bits 0 | `0x00000000` |

The method does not return position `7`; it returns mask `0x80`. If the bit position is needed, it can be combined with `Integer.numberOfLeadingZeros()` or `Long.numberOfLeadingZeros()`.

## 3. lowestOneBit(): Keeping the Lowest 1 Bit

`Integer.lowestOneBit(value)` returns an `int` keeping only the lowest 1 bit:

```java
int value = 0x000000B4;

int lowest = Integer.lowestOneBit(value);

System.out.println(Integer.toHexString(lowest)); // 4
```

In `0xB4`, the lowest 1 bit is at position 2, so the result is `1 << 2`, i.e., `0x04`.

Examples:

| Input | Compact Bit Pattern | lowestOneBit |
| --- | --- | --- |
| `0x00000001` | `...0001` | `0x00000001` |
| `0x0000000B` | `...1011` | `0x00000001` |
| `0x000000B4` | `...10110100` | `0x00000004` |
| `0x000000A0` | `...10100000` | `0x00000020` |
| `0x00000000` | all bits 0 | `0x00000000` |

`lowestOneBit()` does not tell how many 1 bits the number has. It only isolates the 1 bit at the lowest position.

## 4. Using with Long for 64-Bit Patterns

The methods on `Long` have the same semantics as `Integer`, but operate on 64 bits:

```java
long value = 0x00000001000000B4L;

long highest = Long.highestOneBit(value);
long lowest = Long.lowestOneBit(value);

System.out.println(Long.toHexString(highest)); // 100000000
System.out.println(Long.toHexString(lowest));  // 4
```

Here the highest set bit is at position 32; the lowest set bit is at position 2.

Use the right type when handling 64-bit masks:

- Use `Integer` for 32-bit masks.
- Use `Long` for 64-bit masks.
- Use literals with the `L` suffix when expressing `long` constants.

Do not cast a 64-bit mask to `int` if bits from position 32 to 63 must be preserved.

## 5. The Zero Input Case

If the input is 0, no 1 bit is set. Therefore both methods return 0:

```java
System.out.println(Integer.highestOneBit(0)); // 0
System.out.println(Integer.lowestOneBit(0));  // 0

System.out.println(Long.highestOneBit(0L)); // 0
System.out.println(Long.lowestOneBit(0L));  // 0
```

When using the result to iterate over bits, handle the 0 case to avoid non-progressing loops or mistaking 0 for a valid mask with a set bit.

## 6. Negative Numbers: The Sign Bit Is Still a 1 Bit

`int` and `long` are signed types, but bitwise operations operate on the entire bit pattern. The sign bit is not ignored.

With `int`:

```java
int minusOne = -1;
int minusEight = -8;

System.out.println(Integer.toHexString(
        Integer.highestOneBit(minusOne))); // 80000000
System.out.println(Integer.toHexString(
        Integer.lowestOneBit(minusOne)));  // 1

System.out.println(Integer.toHexString(
        Integer.highestOneBit(minusEight))); // 80000000
System.out.println(Integer.toHexString(
        Integer.lowestOneBit(minusEight)));  // 8
```

Explanation:

- `-1` has an all-1s 32-bit pattern. The highest bit is bit 31 (`0x80000000`), and the lowest bit is bit 0 (`0x00000001`).
- `-8` has low bits ending in `1000`; the lowest set bit is at position 3 (`0x00000008`). The highest bit is still the sign bit.

With `long`, the result is similar except the highest mask is at position 63:

```java
long minusOne = -1L;
long minusEight = -8L;

System.out.println(Long.toHexString(
        Long.highestOneBit(minusOne))); // 8000000000000000
System.out.println(Long.toHexString(
        Long.lowestOneBit(minusOne)));  // 1

System.out.println(Long.toHexString(
        Long.highestOneBit(minusEight))); // 8000000000000000
System.out.println(Long.toHexString(
        Long.lowestOneBit(minusEight)));  // 8
```

Do not interpret `highestOneBit(-1)` as "the highest bit of the absolute value". The method does not take an absolute value; it reads the bit pattern of the input value.

## 7. MIN_VALUE Is an Important Boundary Case

`Integer.MIN_VALUE` has only the sign bit set; `Long.MIN_VALUE` also has only the highest bit set:

```java
int intMin = Integer.MIN_VALUE;
System.out.println(Integer.toHexString(
        Integer.highestOneBit(intMin))); // 80000000
System.out.println(Integer.toHexString(
        Integer.lowestOneBit(intMin)));  // 80000000

long longMin = Long.MIN_VALUE;
System.out.println(Long.toHexString(
        Long.highestOneBit(longMin))); // 8000000000000000
System.out.println(Long.toHexString(
        Long.lowestOneBit(longMin)));  // 8000000000000000
```

For these values, the highest and lowest 1 bit are the exact same bit. There is no overflow error in the two methods; they simply isolate the bit from the existing bit pattern.

## 8. Checking If a Positive Number Is a Power of 2

A positive integer is a power of 2 when its binary representation has exactly one 1 bit. `highestOneBit()` can assist in checking this:

```java
static boolean isPositivePowerOfTwo(int value) {
    return value > 0
            && Integer.highestOneBit(value) == value;
}
```

Examples:

| Value | highestOneBit | Power of 2? |
| ---: | ---: | --- |
| 1 | 1 | Yes |
| 2 | 2 | Yes |
| 8 | 8 | Yes |
| 10 | 8 | No |
| 16 | 16 | Yes |
| 0 | 0 | No, due to `value > 0` |
| -8 | sign bit | No, due to `value > 0` |

The positive condition is important. If you only compare `highestOneBit(value) == value`, `Integer.MIN_VALUE` also satisfies the comparison because its bit pattern has only one 1 bit, even though it is not a positive integer in the arithmetic domain.

The common bit formula `value > 0 && (value & (value - 1)) == 0` can be used for the same goal. `highestOneBit()` is often more readable when wanting to clearly express keeping the highest bit.

## 9. Getting the Largest Power of 2 Not Exceeding a Positive Number

For `value > 0`, `highestOneBit(value)` is the largest power of 2 not exceeding value:

```java
int value = 150;
int floorPowerOfTwo = Integer.highestOneBit(value);

System.out.println(floorPowerOfTwo); // 128
```

Examples:

| value | highestOneBit(value) |
| ---: | ---: |
| 1 | 1 |
| 7 | 4 |
| 8 | 8 |
| 150 | 128 |
| 1023 | 512 |
| 1024 | 1024 |

Only use this interpretation for positive numbers. For 0, the result is 0; for negative numbers, the sign bit can be returned and no longer means "the largest power of 2 not exceeding the value" in the usual sense.

Do not automatically use `highestOneBit(value) << 1` to compute the next power of 2 without checking bounds. For numbers near the type limit, shifting can overflow into the sign bit or become 0. Specify input limits and how overflow is reported per the application contract.

## 10. Isolating the Lowest 1 Bit to Iterate Over a Bit Mask

`lowestOneBit()` is useful when each enabled flag needs to be processed. Each iteration gets the lowest bit, processes it, and clears that bit from the mask:

```java
static void visitSetBits(int flags) {
    while (flags != 0) {
        int bit = Integer.lowestOneBit(flags);
        processFlag(bit);
        flags &= ~bit;
    }
}
```

The loop terminates because each step clears exactly one 1 bit. This also works with negative masks: the sign bit can be processed as a flag at the highest position. If the domain only allows non-negative flags, validate the input condition separately.

Another way to clear the lowest 1 bit is:

```java
flags &= flags - 1;
```

Both approaches are related but have different writing intents:

- `lowestOneBit(flags)` extracts the mask of the lowest bit separately for processing.
- `flags & (flags - 1)` clears the lowest 1 bit from the mask.

When needing to process the extracted bit itself, using `lowestOneBit()` helps code express intent clearly.

## 11. Applications with Data Structures and Flags

Some cases using these APIs:

- **Bit flags:** isolating an enabled flag to look up a table or invoke corresponding handling.
- **Fenwick tree (Binary Indexed Tree):** the value `i & -i` is the lowest 1 bit of `i`, used to determine jump steps in the tree structure.
- **Mask analysis:** finding the most significant bit to determine a region or power-of-2 size.
- **Boundary checking:** determining the highest set bit when checking value ranges or bit formats.
- **Protocol encoding:** reading individual flags in a bit field, provided the protocol specification defines exact bit order and width.

Example of getting a Fenwick step:

```java
static int lowestSetBit(int index) {
    return Integer.lowestOneBit(index);
}

int index = 12;
System.out.println(lowestSetBit(index)); // 4
```

In a Fenwick tree, indices are usually positive integers. Do not pass index 0 into an update loop if the algorithm uses `index += lowestOneBit(index)`, because `lowestOneBit(0)` is 0 and index will not advance.

## 12. Getting Bit Position Instead of Mask

If the goal is to obtain a bit index, use the related bit-counting APIs:

- `Integer.numberOfLeadingZeros(value)` counts consecutive 0 bits starting from the highest side.
- `Integer.numberOfTrailingZeros(value)` counts consecutive 0 bits starting from the lowest side.
- `Long` provides corresponding methods for 64 bits.

Example:

```java
int value = 0x000000B4;
int highestMask = Integer.highestOneBit(value);
int highestIndex = 31 - Integer.numberOfLeadingZeros(value);
int lowestIndex = Integer.numberOfTrailingZeros(value);

System.out.println(Integer.toHexString(highestMask)); // 80
System.out.println(highestIndex); // 7
System.out.println(lowestIndex);  // 2
```

For `value == 0`, `numberOfLeadingZeros(0)` returns 32 and `numberOfTrailingZeros(0)` also returns 32; hence the formula `31 - numberOfLeadingZeros(value)` gives -1. Handle zero separately when converting from mask to index.

`highestOneBit()`/`lowestOneBit()` return masks; `numberOfLeadingZeros()`/`numberOfTrailingZeros()` return counts of 0 bits. Choose the API matching the required result form.

## 13. Using Hexadecimal to Observe Masks

The result of `highestOneBit()` can be negative if the sign bit is set. When debugging, printing in hexadecimal is usually easier for reading bit patterns than printing in decimal:

```java
int value = -1;
int highest = Integer.highestOneBit(value);
int lowest = Integer.lowestOneBit(value);

System.out.println(highest); // -2147483648
System.out.println(Integer.toHexString(highest)); // 80000000
System.out.println(Integer.toHexString(lowest));  // 1
```

`Integer.toHexString()` does not add leading zeros. If you need to display all 8 hex digits for `int`, use fixed-width formatting such as `String.format("%08X", value)`; for `long`, use `%016X`. This is a display rule and does not alter the mask.

## 14. Common Mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Thinking highestOneBit returns a bit index | Misusing a mask as a position | Remember the result is a mask; use numberOfLeadingZeros to find position |
| Thinking lowestOneBit counts 1 bits | Misusing for bit statistics | Use bitCount() when counting is needed |
| Ignoring input 0 | Bit-processing loop may fail to advance | Check mask is non-zero before processing |
| Treating negative numbers as absolute values | highestOneBit may return the sign bit | Analyze the bit pattern, do not interpret by absolute magnitude |
| Only testing positive numbers | Misses sign bit and MIN_VALUE | Test -1, -8, MIN_VALUE, and 0 |
| Using Integer for 64-bit masks | Loses high bits when casting | Use Long and L-suffixed literals |
| Comparing result with 1 to check power of two | Only matches the number 1 | Compare highestOneBit(value) with value after confirming value > 0 |
| Using highestOneBit to compute next power of two without overflow check | Result may be negative or 0 | Check limits before bit shifting |
| Using lowestOneBit(0) as a jump step | Step is 0, loop does not advance | Ensure positive index before the algorithm |
| Printing negative mask in decimal and misunderstanding it | Sign bit looks like a large negative number | Use hexadecimal to inspect bit patterns |

## 15. Practice Exercises

### Exercise 1 — Finding Highest and Lowest Bits

For `int value = 0xB4`, what do `highestOneBit()` and `lowestOneBit()` return?

**Answer:** highest is `0x80` (bit 7); lowest is `0x04` (bit 2).

### Exercise 2 — Zero Value

What are the results of `Integer.highestOneBit(0)` and `Integer.lowestOneBit(0)`?

**Answer:** both equal 0 because no 1 bit is set.

### Exercise 3 — Negative Numbers

For `-1`, what masks do the two Integer methods return?

**Answer:** highest is `0x80000000`, lowest is `0x00000001`, because the 32-bit pattern of -1 is all 1 bits.

### Exercise 4 — Checking Power of 2

Write a condition checking whether a positive int is a power of 2 using highestOneBit().

**Answer:** `value > 0 && Integer.highestOneBit(value) == value`.

### Exercise 5 — Getting the Floor Power of 2

For positive value 150, what is the largest power of 2 not exceeding 150?

**Answer:** `Integer.highestOneBit(150)` returns 128.

### Exercise 6 — Iterating Over Set Bits

Write a loop extracting each lowest 1 bit from a mask and clearing that bit after processing.

**Answer:**

```java
while (mask != 0) {
    int bit = Integer.lowestOneBit(mask);
    processFlag(bit);
    mask &= ~bit;
}
```

### Exercise 7 — 64-Bit Mask

For `Long.MIN_VALUE`, what do highestOneBit and lowestOneBit return?

**Answer:** both return `0x8000000000000000`, because only bit 63 is set.

## Takeaways

- `highestOneBit()` keeps the highest 1 bit; `lowestOneBit()` keeps the lowest 1 bit. Both return a mask, not a bit index.
- `Integer` operates on 32 bits; `Long` operates on 64 bits. These APIs date back to Java 5.
- Input 0 yields 0 for both methods.
- For negative numbers, the sign bit is still treated as a 1 bit in the bit pattern; do not take the absolute value before interpreting.
- For positive numbers, `highestOneBit(value)` is the largest power of 2 not exceeding value.
- Check power of two with `value > 0 && highestOneBit(value) == value`.
- Use `lowestOneBit()` to isolate the lowest flag; use `mask & (mask - 1)` to clear the lowest flag.
- Use `numberOfLeadingZeros()` or `numberOfTrailingZeros()` if position/count of 0 bits is needed instead of a mask.
- Test 0, negative numbers, MIN_VALUE, and type width boundaries; use hexadecimal to read masks more easily.
