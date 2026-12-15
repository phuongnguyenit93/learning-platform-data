# Comparing Unsigned Integer Arrays with Arrays.compareUnsigned

## Objectives

Java 9 added the `Arrays.compareUnsigned(...)` methods to compare two integer arrays in lexicographical order, where each element is interpreted as an **unsigned** value.

This API is useful when handling network protocol bytes, binary data, byte keys, counters, or values stored as bit patterns that need to be compared in an unsigned range. It avoids manually converting each element to a wider type and writing a comparison loop.

Keep two things in mind: the method compares element by element in lexicographical order rather than treating the entire array as a single integer, and it does not modify the data types or bits inside the arrays.

## 1. Signed and Unsigned in Java

The primitive integer types `byte`, `short`, `int`, and `long` are interpreted by Java as signed when using standard comparison operations.

| Type | Signed range | Corresponding unsigned range |
|---|---:|---:|
| `byte` | -128 to 127 | 0 to 255 |
| `short` | -32,768 to 32,767 | 0 to 65,535 |
| `int` | -2³¹ to 2³¹ - 1 | 0 to 2³² - 1 |
| `long` | -2⁶³ to 2⁶³ - 1 | 0 to 2⁶⁴ - 1 |

Java has no `uint` or `ulong` primitive types. The unsigned methods interpret the same bit pattern in an unsigned range without changing how the data is stored.

For example, a byte with bit pattern `11111111` represents `-1` when read as a `byte`, whereas its corresponding unsigned value is `255`. Similarly, an all-1s bit pattern for an `int` has a signed value of `-1`, while its unsigned interpretation is `4294967295`.

## 2. What Is Arrays.compareUnsigned?

The `java.util.Arrays` class provides overloads to compare two arrays:

~~~java
Arrays.compareUnsigned(byte[] a, byte[] b)
Arrays.compareUnsigned(short[] a, short[] b)
Arrays.compareUnsigned(int[] a, int[] b)
Arrays.compareUnsigned(long[] a, long[] b)
~~~

These overloads were introduced in Java 9. They compare elements in lexicographical order, similar to string comparison, but using the unsigned numeric value of each element.

Comparison rules:

1. Compare the first element of both arrays as unsigned values.
2. If the two elements are equal, continue to the next element.
3. The first differing element determines the result.
4. If all elements in the common part are equal, the shorter array is considered less.
5. If both arrays have the same length and all elements are equal, the result is 0.

The return value is a negative integer, 0, or a positive integer indicating that the first array is less than, equal to, or greater than the second array. Rely only on the sign of the result; do not depend on the exact magnitude of the returned number.

Example:

~~~java
byte[] first = {(byte) 0xFF};
byte[] second = {0x01};

int result = Arrays.compareUnsigned(first, second);
~~~

Under unsigned interpretation, the first element is 255 and the second element is 1. Therefore, the result is positive even though the first `byte` value prints as `-1` when viewed as signed.

## 3. Comparing Each Array Type

### byte[]

This is a common case when processing binary data. `byte` is a signed type, so a byte with its highest bit set to 1 typically has a negative value when printed directly. `compareUnsigned` interprets bytes in the range 0 to 255.

~~~java
byte[] a = {(byte) 0x80};
byte[] b = {0x7F};

System.out.println(Integer.signum(Arrays.compare(a, b)));
System.out.println(Integer.signum(Arrays.compareUnsigned(a, b)));
~~~

Output:

~~~text
-1
1
~~~

As signed values, -128 is less than 127. As unsigned values, 128 is greater than 127.

### short[]

For `short[]`, each element is interpreted in the range 0 to 65,535:

~~~java
short[] a = {(short) 0xFFFF};
short[] b = {1};

int result = Arrays.compareUnsigned(a, b);
~~~

The first element has a signed value of -1, but an unsigned value of 65,535. Thus array `a` is greater than array `b` in unsigned order.

### int[]

For `int[]`, each element is interpreted in the range 0 to 2³² - 1:

~~~java
int[] a = {0xFFFF_FFFF};
int[] b = {1};

System.out.println(Integer.signum(Arrays.compare(a, b)));
System.out.println(Integer.signum(Arrays.compareUnsigned(a, b)));
~~~

Output:

~~~text
-1
1
~~~

The bit pattern `0xFFFF_FFFF` has a signed value of -1 and an unsigned value of 4,294,967,295. The unsigned method compares using the latter value.

### long[]

For `long[]`, each element is interpreted in the range 0 to 2⁶⁴ - 1. An unsigned value greater than `Long.MAX_VALUE` is still stored using the same 64 bits in a `long`, so when displaying it, use `Long.toUnsignedString` if you want to see the unsigned value.

~~~java
long[] a = {0xFFFF_FFFF_FFFF_FFFFL};
long[] b = {1L};

System.out.println(Long.toUnsignedString(a[0]));
System.out.println(Integer.signum(Arrays.compareUnsigned(a, b)));
~~~

Output:

~~~text
18446744073709551615
1
~~~

## 4. Lexicographical Comparison and the Length Rule

`Arrays.compareUnsigned` does not compare the sum of all elements. It compares sequentially from left to right, and the first differing element determines the order.

Example:

~~~java
int[] a = {1, 9, 100};
int[] b = {1, 10, 0};

System.out.println(Integer.signum(Arrays.compareUnsigned(a, b)));
~~~

Output:

~~~text
-1
~~~

The first elements are equal. At the second position, 9 is less than 10, so array `a` is smaller; the third element has no effect.

If one array is a prefix of the other, the shorter array is smaller:

~~~java
int[] prefix = {1, 2};
int[] longer = {1, 2, 0};

System.out.println(Integer.signum(
        Arrays.compareUnsigned(prefix, longer)));
~~~

Output:

~~~text
-1
~~~

This rule also applies to array slices when using overloads with start and end indices.

### When Does Lexicographical Order Match Numeric Order?

For bytes representing an unsigned integer in big-endian byte order and of equal length, unsigned lexicographical comparison gives the same order as numeric comparison. Because the most significant byte comes first, the first differing element determines which numeric value is larger or smaller.

Do not assume this holds for every data format. With little-endian representation, byte order differs; with custom encodings or variable-length data, check the format before using the comparison result as arithmetic order.

## 5. Comparing Whole Arrays vs. Comparing a Range

Java 9 also provides overloads to compare two array slices without creating subarrays:

~~~java
Arrays.compareUnsigned(
        a, aFromIndex, aToIndex,
        b, bFromIndex, bToIndex)
~~~

The indices follow the half-open convention: starting at `fromIndex` and ending right before `toIndex`. Therefore, the number of elements compared is `toIndex - fromIndex`.

Example:

~~~java
int[] left = {99, 0xFFFF_FFFF, 7, 99};
int[] right = {0, 1, 7, 0};

int result = Arrays.compareUnsigned(
        left, 1, 3,
        right, 1, 3
);

System.out.println(Integer.signum(result));
~~~

Output:

~~~text
1
~~~

Only the two slices `left[1..3)` and `right[1..3)` are compared. The first element of the left slice has bit pattern `0xFFFF_FFFF`, corresponding to unsigned 4,294,967,295, which is greater than 1 in the right slice.

Range overloads are also available for `byte[]`, `short[]`, and `long[]`.

When you only need to compare a region of data, range overloads avoid creating copies with `Arrays.copyOfRange`. The original data is not modified.

## 6. Difference Between Arrays.compare and Arrays.compareUnsigned

Both APIs compare arrays in lexicographical order, but they differ in how each element is interpreted:

- `Arrays.compare(...)` compares using the standard signed values of the primitive types.
- `Arrays.compareUnsigned(...)` compares using the unsigned values of the supported integer types.

Example:

~~~java
int[] highBit = {0x8000_0000};
int[] positive = {1};

System.out.println(Integer.signum(
        Arrays.compare(highBit, positive)));

System.out.println(Integer.signum(
        Arrays.compareUnsigned(highBit, positive)));
~~~

Output:

~~~text
-1
1
~~~

The bit pattern `0x8000_0000` is -2,147,483,648 when interpreted as signed, but 2,147,483,648 when interpreted as unsigned.

Do not confuse these two APIs with `Arrays.equals`: `equals` only checks whether two arrays have equal contents, whereas `compare` returns the relative order between two arrays.

## 7. Relation to Single-Value compareUnsigned Methods

Java also provides unsigned comparison methods for individual integer values, for example:

~~~java
Integer.compareUnsigned(left, right)
Long.compareUnsigned(left, right)
~~~

These methods compare two single values. `Arrays.compareUnsigned` applies the same rule to each pair of elements in the arrays and stops at the first differing element.

You can think of it as:

- Compare a pair of `int`s: use `Integer.compareUnsigned`.
- Compare a pair of `long`s: use `Long.compareUnsigned`.
- Compare two `int[]` or `long[]` arrays: use `Arrays.compareUnsigned`.

There is no need to write a manual loop just to perform unsigned lexicographical comparison on supported array types.

## 8. Sorting Arrays in Unsigned Order

Because `Arrays.compareUnsigned` returns lexicographical order, it can be used as a `Comparator` to sort an array of byte arrays:

~~~java
byte[][] keys = {
        {(byte) 0xFF},
        {0x01},
        {(byte) 0x80}
};

Arrays.sort(keys, Arrays::compareUnsigned);
~~~

The order after sorting is unsigned bytes 1, 128, 255. When printing each array with `Arrays.toString`, bytes still display as signed 1, -128, -1; that does not mean the unsigned order is wrong.

This sorting approach is useful when you need lexicographical order for binary keys. Clearly establish the byte format and desired ordering before using it as business ordering.

## 9. Complete Runnable Example

File `CompareUnsignedDemo.java`:

~~~java
import java.util.Arrays;

public class CompareUnsignedDemo {
    public static void main(String[] args) {
        byte[] bytesHigh = {(byte) 0xFF};
        byte[] bytesLow = {0x01};

        short[] shortsHigh = {(short) 0xFFFF};
        short[] shortsLow = {0x0001};

        int[] intsHigh = {0xFFFF_FFFF};
        int[] intsLow = {0x0000_0001};

        long[] longsHigh = {0xFFFF_FFFF_FFFF_FFFFL};
        long[] longsLow = {0x0000_0000_0000_0001L};

        System.out.println("byte unsigned: "
                + Integer.signum(Arrays.compareUnsigned(bytesHigh, bytesLow)));
        System.out.println("short unsigned: "
                + Integer.signum(Arrays.compareUnsigned(shortsHigh, shortsLow)));
        System.out.println("int unsigned: "
                + Integer.signum(Arrays.compareUnsigned(intsHigh, intsLow)));
        System.out.println("long unsigned: "
                + Integer.signum(Arrays.compareUnsigned(longsHigh, longsLow)));

        System.out.println("int signed: "
                + Integer.signum(Arrays.compare(intsHigh, intsLow)));
        System.out.println("int unsigned: "
                + Integer.signum(Arrays.compareUnsigned(intsHigh, intsLow)));

        int[] prefix = {1, 2};
        int[] longer = {1, 2, 0};
        System.out.println("shorter prefix: "
                + Integer.signum(Arrays.compareUnsigned(prefix, longer)));

        int[] rangeLeft = {99, 0xFFFF_FFFF, 7, 99};
        int[] rangeRight = {0, 1, 7, 0};
        System.out.println("unsigned range: "
                + Integer.signum(Arrays.compareUnsigned(
                        rangeLeft, 1, 3, rangeRight, 1, 3)));
    }
}
~~~

Compile and run with JDK 9 or later:

~~~bash
javac --release 9 -Xlint:all CompareUnsignedDemo.java
java CompareUnsignedDemo
~~~

Expected output:

~~~text
byte unsigned: 1
short unsigned: 1
int unsigned: 1
long unsigned: 1
int signed: -1
int unsigned: 1
shorter prefix: -1
unsigned range: 1
~~~

The program tests the four overloads for integer array types, signed versus unsigned comparison on the same data, the prefix array rule, and the two-range comparison overload.

## 10. Exceptions and Common Pitfalls

| Situation | Behavior or cause | How to handle |
|---|---|---|
| One of the two arrays is null | Throws `NullPointerException` | Check input contracts or handle null before comparing |
| Range index is negative or exceeds array length | Throws an array index error | Verify `fromIndex` and `toIndex` are within bounds |
| `fromIndex` is greater than `toIndex` | Throws `IllegalArgumentException` | Ensure the range has valid index ordering |
| Using `Arrays.compare` when unsigned is needed | Negative elements are treated as less than positive numbers | Use `Arrays.compareUnsigned` |
| Assuming return value is always -1, 0, or 1 | The API only guarantees negative, 0, or positive | Use `Integer.signum` if normalized sign values are needed |
| Using `==` to compare contents of two arrays | `==` checks whether two variables reference the same array | Use `Arrays.compareUnsigned` or `Arrays.equals` depending on purpose |
| Treating the whole `byte[]` as a single integer | The API compares byte by byte lexicographically | Determine numeric format and byte order before interpreting arithmetic results |
| Printing negative bytes and concluding the comparison is wrong | `byte` is printed as signed | Use `Byte.toUnsignedInt` or hex formatting when inspecting unsigned values |

## 11. Application Checklist

- Determine whether the data must be compared as signed or unsigned.
- Choose the correct overload for `byte[]`, `short[]`, `int[]`, or `long[]`.
- Remember that the first differing element determines the order.
- If the common part is equal, the shorter array is considered less.
- Use range overloads when only a region needs to be compared.
- Do not rely on the exact magnitude of the return value; check only negative, 0, or positive.
- Do not confuse lexicographical order with the arithmetic value of the whole array.
- Handle nulls and range indices according to input contracts.
- Check big-endian/little-endian format if the array represents binary numbers.
- Remember that `Arrays.compareUnsigned` has been the standard API since Java 9.

`Arrays.compareUnsigned` provides a consistent unsigned lexicographical comparison for integer arrays. Once you understand signedness, element ordering, and the length rule, you can use this API to compare binary data and unsigned integer values clearly, safely, and testably.