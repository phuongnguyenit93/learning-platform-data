# Integer and Long: bitCount, rotateLeft, and rotateRight

## 1. Context and Objectives

Java provides bitwise operators for integer types and utility methods in the two wrapper classes Integer and Long. Among them, bitCount counts the number of 1 bits in the binary representation, while rotateLeft and rotateRight circularly rotate bits within a 32-bit or 64-bit word.

These operations remain useful in handling bit masks, status flags, bitmaps, binary difference checks, hashing, and some high-performance data structures. They are also foundational for reading library source code, binary formats, and low-level algorithms.

Java uses fixed-width integers: int has 32 bits and long has 64 bits. Negative numbers are represented in two’s complement. Therefore, counting 1 bits of a negative number still has a clear meaning: counting the 1 bits in the corresponding 32- or 64-bit representation.

After this lesson, you can:

- Use Integer.bitCount and Long.bitCount to count 1 bits.
- Understand bit-counting results for negative numbers and boundary values.
- Use rotateLeft and rotateRight to circularly rotate bits in a word.
- Distinguish rotate from the shift operators <<, >>, and >>>.
- Compute Hamming distance using XOR combined with bitCount.
- Apply bit masks safely for status flags and bitmaps.
- Avoid bugs due to word width, signed values, and shift distance.

## 2. 32-Bit and 64-Bit Words in Java

Java's bitwise operations operate on the fixed representation of integer types:

| Type | Width | Signed Value |
| --- | ---: | --- |
| int | 32 bits | -2^31 to 2^31 - 1 |
| long | 64 bits | -2^63 to 2^63 - 1 |

Java represents signed integers using two’s complement. The highest bit is the sign bit under signed interpretation, yet bitwise operations still manipulate the entire bit pattern.

~~~java
int a = 5;       // ...00000101
int b = -1;      // 32 bit đều bằng 1
long c = -1L;    // 64 bit đều bằng 1
~~~

Integer.toBinaryString and Long.toBinaryString are useful when debugging:

~~~java
System.out.println(Integer.toBinaryString(5));   // 101
System.out.println(Integer.toBinaryString(-1));  // 32 ký tự 1
System.out.println(Long.toBinaryString(-1L));    // 64 ký tự 1
~~~

For positive numbers, the methods converting to binary strings do not add leading zeros. For negative numbers, the result shows the full 32- or 64-bit two’s complement representation.

## 3. bitCount: Counting 1 Bits

Integer.bitCount(int) and Long.bitCount(long) return the number of 1 bits in the binary representation of the value.

~~~java
int count32 = Integer.bitCount(45); // 45 = 0x2D = 101101
int count64 = Long.bitCount(0x0000000100000001L);

System.out.println(count32); // 4
System.out.println(count64); // 2
~~~

Binary literals of the form 0b... were only supported starting in Java 7; the examples above use decimal and hexadecimal so they are Java 5 compatible.

The result of bitCount lies in the range:

- Integer.bitCount: from 0 to 32.
- Long.bitCount: from 0 to 64.

### 3.1. Negative Numbers Are Still Counted Over the Whole Word

bitCount does not count the digit 1 in decimal notation. It counts 1 bits in the two’s complement representation:

~~~java
System.out.println(Integer.bitCount(0));                 // 0
System.out.println(Integer.bitCount(1));                 // 1
System.out.println(Integer.bitCount(-1));                // 32
System.out.println(Integer.bitCount(Integer.MIN_VALUE)); // 1

System.out.println(Long.bitCount(-1L));                  // 64
System.out.println(Long.bitCount(Long.MIN_VALUE));       // 1
~~~

-1 has all bits equal to 1 in two’s complement. Integer.MIN_VALUE has only the highest bit equal to 1 and all remaining bits equal to 0; hence the result is 1.

### 3.2. bitCount Does Not Skip the Sign Bit

bitCount only counts 1 bits in the bit pattern. It does not need to convert the value to positive and does not ignore the sign bit.

~~~java
int flags = 0x80000001;
int enabledFlags = Integer.bitCount(flags);

System.out.println(enabledFlags); // 2
~~~

Do not use Math.abs before counting bits. Math.abs(Integer.MIN_VALUE) is still negative because the corresponding positive value is not representable in int; moreover, taking the absolute value alters the bit pattern to be counted.

## 4. rotateLeft and rotateRight

Integer.rotateLeft and Integer.rotateRight circularly rotate bits within a 32-bit word. Long.rotateLeft and Long.rotateRight do the same within a 64-bit word.

When rotating left:

- Bits shifted out of the left end are brought back to the right end.
- No bits are discarded.

When rotating right:

- Bits shifted out of the right end are brought back to the left end.
- No bits are discarded.

An 8-bit word example for easy observation:

~~~text
Ban đầu:       10010001
Rotate left 1: 00100011
Rotate right 1:11001000
~~~

Java methods still rotate all 32 or 64 bits; there is no overload to select an 8-bit or 16-bit word. The example above only illustrates the principle.

### 4.1. Rotating Left with Integer

~~~java
int value = 0x00000001;
int rotated = Integer.rotateLeft(value, 1);

System.out.println(Integer.toHexString(rotated)); // 2
~~~

Rotating left by one bit moves bit 0 to position 1. For the highest bit:

~~~java
int value = 0x80000000;
int rotated = Integer.rotateLeft(value, 1);

System.out.println(Integer.toHexString(rotated)); // 1
~~~

The highest bit wraps around to the lowest bit.

### 4.2. Rotating Right with Integer

~~~java
int value = 0x80000000;
int rotated = Integer.rotateRight(value, 1);

System.out.println(Integer.toHexString(rotated)); // 40000000
~~~

The highest bit shifts right by one position and becomes bit 30; it is not lost like in a regular right shift.

### 4.3. Rotating with Long

Long's methods operate on a 64-bit word:

~~~java
long value = 0x8000000000000000L;
long left = Long.rotateLeft(value, 1);
long right = Long.rotateRight(value, 1);

System.out.println(Long.toHexString(left));  // 1
System.out.println(Long.toHexString(right)); // 4000000000000000
~~~

Do not call Integer.rotateLeft on values that must keep all 64 bits. Casting a long to int discards the upper 32 bits; use the right wrapper class for the data width.

## 5. Shift Differs from Rotate

Java has three main shift operators:

| Operator | Name | Vacated Bits Filled With |
| --- | --- | --- |
| << | Left shift | 0 |
| >> | Signed right shift (arithmetic) | Copy of sign bit |
| >>> | Unsigned right shift (logical) | 0 |

Shift pushes bits out of the word and discards them. Rotate brings the pushed-out bits back to the other end of the word.

~~~java
int value = 0x80000001;

int shifted = value >>> 1;
int rotated = Integer.rotateRight(value, 1);

System.out.println(Integer.toHexString(shifted)); // 40000000
System.out.println(Integer.toHexString(rotated)); // c0000000
~~~

In an unsigned right shift, the highest bit is filled with 0 and the lowest bit is discarded. In a right rotate, the lowest bit is brought back to the highest bit.

### 5.1. Rotate Can Be Expressed with Shifts and OR

Conceptually, rotating a 32-bit word left by a distance can be expressed as:

~~~java
int value = 0x80000001;
int rotateLeftOne = (value << 1) | (value >>> 31);
~~~

For a general distance, the expression must handle distance 0 and normalize distance by word width. Using the standard API Integer.rotateLeft or Long.rotateLeft is usually clearer and less error-prone.

Do not replace rotate with << or >> if the requirement is to keep the bits shifted out.

## 6. Shift Distance and the Modulo Word-Size Rule

The rotate methods handle distance according to word width:

- Integer.rotateLeft and Integer.rotateRight use the lowest 5 bits of distance, equivalent to modulo 32.
- Long.rotateLeft and Long.rotateRight use the lowest 6 bits of distance, equivalent to modulo 64.

Therefore, rotating a 32-bit int by 32 is equivalent to no rotation; rotating a 64-bit long by 64 is also equivalent to no rotation.

~~~java
int value = 0x12345678;

System.out.println(Integer.rotateLeft(value, 0) == value);  // true
System.out.println(Integer.rotateLeft(value, 32) == value); // true
System.out.println(Integer.rotateLeft(value, 33)
        == Integer.rotateLeft(value, 1)); // true
~~~

Negative distances are also supported:

- rotateLeft(value, -1) is equivalent to rotating right by one bit.
- rotateRight(value, -1) is equivalent to rotating left by one bit.

There is no need to take the absolute value of distance manually; doing so can fail on minimum negative values. The API already normalizes distance by word size.

Note: Java's shift operators also mask distance to the lowest bits of the right-hand operand, but shift semantics still differ from rotate because pushed-out bits do not return.

## 7. Combining bitCount with XOR: Hamming Distance

The Hamming distance between two words of the same width is the number of differing bit positions. XOR produces a 1 bit at positions where the two inputs differ; bitCount then counts those bits.

~~~java
public static int hammingDistance(int left, int right) {
    return Integer.bitCount(left ^ right);
}

public static int hammingDistance(long left, long right) {
    return Long.bitCount(left ^ right);
}
~~~

Example:

~~~java
int a = 0x2D; // 101101
int b = 0x21; // 100001

System.out.println(Integer.bitCount(a ^ b)); // 2
~~~

Hamming distance is used to measure differences between bitmaps, status words, binary codes, or certain feature representations. If data has a width smaller than 32/64 bits, mask out-of-range bits before comparing.

## 8. Applications in Bit Masks and Status Flags

Bit masks store multiple boolean flags in a single integer:

~~~java
final int READ    = 1 << 0;
final int WRITE   = 1 << 1;
final int EXECUTE = 1 << 2;

int permissions = READ | EXECUTE;

boolean canRead = (permissions & READ) != 0;
boolean canWrite = (permissions & WRITE) != 0;
int enabledCount = Integer.bitCount(permissions);
~~~

bitCount can count how many permissions are enabled. For high-position flags, int can still use all 32 bits, though signed representation may print a negative number; that does not invalidate the mask.

### 8.1. Bit 31 and int Literals

The expression 1 << 31 creates the highest bit of int and the resulting signed value is negative. This is a valid bit pattern:

~~~java
int highBit = 1 << 31;
System.out.println(Integer.bitCount(highBit)); // 1
~~~

When a 64-bit mask is needed, use a long literal:

~~~java
long highBit64 = 1L << 63;
System.out.println(Long.bitCount(highBit64)); // 1
~~~

Do not write 1 << 63 and expect a 64-bit word; literal 1 is an int and the shift still executes in 32 bits. Use 1L so the operation has type long.

## 9. Applications of Rotate in State Rounds and Hashing

Rotate often appears in algorithms operating on fixed words, such as bit mixing in hashes, checksums, or state processors. Rotating allows bits at various positions to influence one another across transformation rounds.

Illustrative example of updating 32-bit state:

~~~java
int state = 0x13579BDF;
int input = 0x2468ACE0;

state = Integer.rotateLeft(state, 5) ^ input;
~~~

This is only an illustration of bitwise manipulation, not a complete hash or encryption algorithm. A real algorithm requires specifying all constants, operation order, word width, and correctness/security analysis.

Do not design cryptographic algorithms yourself from rotate, XOR, and bitCount. These operations are low-level building blocks; cryptographic security depends on analyzed designs, side-channel-resistant implementations, and key management.

## 10. Common Mistakes

| False Assumption | Reality |
| --- | --- |
| bitCount counts the digit 1 in decimal notation. | It counts 1 bits in the 32- or 64-bit binary representation. |
| Negative numbers cannot have their bits counted. | Negative numbers have two’s complement bit patterns; bitCount(-1) is 32 or 64. |
| The sign bit is ignored. | bitCount counts the highest bit too. |
| rotateLeft is the same as left shift. | Shift discards pushed-out bits; rotate brings them back to the other end. |
| rotateRight fills 0 on the left end. | It moves the lowest bit to the highest bit. |
| Integer.rotateLeft works on 64 bits if a long is passed. | It only takes and returns int; use Long for 64-bit words. |
| Distance 32 always rotates an int by another 32 bits. | Distance is normalized mod 32; rotating by 32 is equivalent to no rotation. |
| Negative distance is invalid. | Rotate supports negative distances, equivalent to rotating in the opposite direction. |
| 1 << 63 creates a long mask. | Literal 1 is int; use 1L << 63. |
| bitCount(a ^ b) measures arithmetic distance. | It measures Hamming distance, i.e., the number of differing bit positions. |
| Rotate/XOR alone form a secure encryption algorithm. | These are only foundational operations; do not design custom cryptography from them. |

## 11. Self-Check Exercises

**Question 1.** What does Integer.bitCount(-1) return?

**Answer:** 32, because the two’s complement representation of -1 has all 32 bits equal to 1.

**Question 2.** What does Long.bitCount(Long.MIN_VALUE) return?

**Answer:** 1, because only the highest bit equals 1.

**Question 3.** Where does Integer.rotateLeft(0x80000000, 1) send the highest bit?

**Answer:** The highest bit wraps around to the lowest bit, resulting in 0x00000001.

**Question 4.** What is the difference between value >>> 1 and Integer.rotateRight(value, 1)?

**Answer:** Unsigned right shift fills 0 at the left end and discards the lowest bit; rotate brings the lowest bit back to the left end.

**Question 5.** Rotating a 32-bit int left by 33 positions is equivalent to rotating by how many positions?

**Answer:** One position, because distance is normalized modulo 32.

**Question 6.** What is the Hamming distance formula for two ints?

**Answer:** Integer.bitCount(left ^ right).

**Question 7.** Why is it necessary to write 1L << 63 when creating the highest-bit mask of a long?

**Answer:** Because literal 1L gives the shift operation type 64-bit long; an int literal only has 32 bits.

## Takeaways

Integer.bitCount counts 1 bits in a 32-bit int word; Long.bitCount counts 1 bits in a 64-bit long word, including the highest bit of negative numbers. rotateLeft and rotateRight circularly rotate bits without losing bits shifted out; shift discards those bits and fills new bits per signed or unsigned rules. Rotate distance is normalized by 32 or 64 bits. Combine XOR with bitCount to compute Hamming distance; use the proper int/long types and do not treat low-level bit operations as complete cryptographic algorithms.

### References

- [Java SE API — Integer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html): bitCount, rotateLeft, rotateRight, and bit-conversion operations.
- [Java SE API — Long](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html): bitwise operations on 64-bit words.
- [Java Language Specification — Integral Types and Values](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2): width and representation of integral types.
- [Java Language Specification — Shift Operators](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.19): shift rules and masking of shift distance.
