# `floorDiv` and `floorMod` with `long` and `int` Operands

Starting in Java 9, `java.lang.Math` includes overloads that take one `long` operand and one `int` operand: `floorDiv(long, int)` and `floorMod(long, int)`. They are especially useful when the dividend or index is a `long` while the divisor is an `int`, such as partitioning large counts into groups or computing positions in an array with an `int`-sized length.

`floorDiv` performs integer division rounded down toward negative infinity (floor). `floorMod` returns the remainder corresponding to that division. Both methods help handle cases involving negative numbers properly, where Java's `/` and `%` operators produce different results.

## 1. Difference between standard integer division and floor division

With two integer operands, Java's `/` operator truncates the fractional part toward zero. `Math.floorDiv` rounds the quotient down to the largest integer less than or equal to the mathematical quotient.

Example with `-7` and `3`:

```java
System.out.println(-7 / 3);
System.out.println(Math.floorDiv(-7, 3));
```

Output:

```text
-2
-3
```

`-7 / 3` truncates toward zero to `-2`; `floorDiv(-7, 3)` rounds down to `-3`. When the quotient is an exact integer, both produce the same result. The difference appears when the division has a remainder and the quotient is negative.

## 2. Overloads and return types

`Math` provides the following overloads:

| Method | Return type | Notes |
| --- | --- | --- |
| `floorDiv(int x, int y)` | `int` | Floor division with two `int` operands; available since Java 8. |
| `floorDiv(long x, int y)` | `long` | Mixed overload added in Java 9. |
| `floorDiv(long x, long y)` | `long` | Floor division with two `long` operands. |
| `floorMod(int x, int y)` | `int` | Floor modulus with two `int` operands; available since Java 8. |
| `floorMod(long x, int y)` | `int` | Mixed overload added in Java 9; the remainder always fits in `int`. |
| `floorMod(long x, long y)` | `long` | Floor modulus with two `long` operands. |

An important point to remember is that the two mixed overloads do not have the same return type: `floorDiv(long, int)` returns `long`, whereas `floorMod(long, int)` returns `int`.

```java
long quotient = Math.floorDiv(-7L, 3);
int remainder = Math.floorMod(-7L, 3);
```

No manual casting is needed for these two results. The return types are already defined in the Java 9 overload signatures.

## 3. Overload resolution rules

Java selects the overload based on the static types of the arguments at compile time:

- `int, int` selects `floorDiv(int, int)` or `floorMod(int, int)`.
- `long, int` selects the Java 9 mixed overload `floorDiv(long, int)` or `floorMod(long, int)`.
- `long, long` selects the overload taking two `long` arguments.
- `int, long` has no dedicated overload; the `int` argument is widened to `long`, so the `long, long` overload is selected.

Example:

```java
int a = 7;
long b = 3L;

int r1 = Math.floorMod(a, 3);       // int, int -> int
long r2 = Math.floorMod(a, b);      // int, long -> long, long
int r3 = Math.floorMod(7L, 3);      // long, int -> int (Java 9+)
long r4 = Math.floorMod(7L, 3L);    // long, long -> long
```

The `L` suffix on literals matters: `7` is `int`, while `7L` is `long`. Overload resolution depends on argument types, not on their numeric values.

### Difference from Java 8

Before Java 9, calling `Math.floorMod(longValue, intValue)` widened the `int` argument to `long` and invoked `floorMod(long, long)`, so the result had type `long`. Java 9 added `floorMod(long, int)` returning `int`, matching the value range of a remainder for an `int` divisor.

Therefore, code that directly assigns `Math.floorMod(longValue, intValue)` to an `int` variable requires Java 9 or later APIs. If the project still compiles against Java 8, keep the result type as `long` or raise the target API level.

## 4. Meaning of `floorDiv`

`Math.floorDiv(x, y)` returns the integer quotient rounded down. For `y` other than `0`, it can be understood as:

\[q = \lfloor x / y \rfloor\]

Examples:

| `x` | `y` | `x / y` in Java | `floorDiv(x, y)` |
| ---: | ---: | ---: | ---: |
| 7 | 3 | 2 | 2 |
| -7 | 3 | -2 | -3 |
| 7 | -3 | -2 | -3 |
| -7 | -3 | 2 | 2 |
| 6 | -3 | -2 | -2 |

With negative numbers, pay attention to the rounding direction. `floorDiv(7, -3)` is `-3` because the mathematical quotient is approximately `-2.333...` and its floor integer is `-3`.

## 5. Meaning of `floorMod`

`Math.floorMod(x, y)` returns the remainder corresponding to `floorDiv`. For `y` other than `0`, in cases where the quotient is representable:

\[x = floorDiv(x, y) \times y + floorMod(x, y)\]

The remainder has the same sign as the divisor `y`, or equals `0`. Therefore:

- If `y > 0`, the remainder lies in `0 <= r < y`.
- If `y < 0`, the remainder lies in `y < r <= 0`.

Examples:

| `x` | `y` | `x % y` in Java | `floorMod(x, y)` |
| ---: | ---: | ---: | ---: |
| 7 | 3 | 1 | 1 |
| -7 | 3 | -1 | 2 |
| 7 | -3 | 1 | -2 |
| -7 | -3 | -1 | -1 |

With `-7` and `3`, `floorDiv` returns `-3`, so the remainder is `-7 - (-3 * 3) = 2`. The remainder `2` has the same sign as the positive divisor `3`.

### Comparing `%` and `floorMod`

The `%` operator computes the remainder based on division truncated toward zero. Hence a non-zero remainder has the same sign as the dividend. `floorMod` uses the floor quotient, so a non-zero remainder has the same sign as the divisor.

```java
System.out.println(-7 % 3);
System.out.println(Math.floorMod(-7, 3));

System.out.println(7 % -3);
System.out.println(Math.floorMod(7, -3));
```

Output:

```text
-1
2
1
-2
```

Do not mechanically replace `%` with `floorMod` if the program relies on the legacy remainder rule. Choose the operation according to the sign convention required by your business logic.

## 6. Why are the `long, int` overloads useful?

In many APIs, accumulated data or positions may require type `long`, while group sizes, bucket counts, or array lengths remain `int`.

For example, a very large record number needs to be mapped into a bucket in an array whose bucket count is `int`:

```java
long recordNumber = -7L;
int bucketCount = 3;

long groupNumber = Math.floorDiv(recordNumber, bucketCount);
int bucketIndex = Math.floorMod(recordNumber, bucketCount);
```

`floorDiv(long, int)` keeps the quotient as `long`, while `floorMod(long, int)` directly returns an `int` remainder index. When `bucketCount` is positive, `bucketIndex` always lies in `[0, bucketCount)`.

Important condition: `bucketCount` must be greater than `0` if the result is used as an array index. If it is `0`, division throws `ArithmeticException`; if negative, the remainder can be negative and is unsuitable as an array index.

## 7. Complete runnable example for Java 9 and later

The following program demonstrates the return types of the `int, int`, `long, int`, and `long, long` overloads, while also checking negative divisors, division by zero, and the special overflow case.

```java
public class Main {
    public static void main(String[] args) {
        int intQuotient = Math.floorDiv(-7, 3);
        int intRemainder = Math.floorMod(-7, 3);
        System.out.printf("int,int: floorDiv=%d, floorMod=%d%n",
            intQuotient, intRemainder);

        long mixedQuotient = Math.floorDiv(-7L, 3);
        int mixedRemainder = Math.floorMod(-7L, 3);
        System.out.printf("long,int: floorDiv=%d, floorMod=%d%n",
            mixedQuotient, mixedRemainder);

        long longQuotient = Math.floorDiv(-7L, 3L);
        long longRemainder = Math.floorMod(-7L, 3L);
        System.out.printf("long,long: floorDiv=%d, floorMod=%d%n",
            longQuotient, longRemainder);

        long negativeDivisorQuotient = Math.floorDiv(7L, -3);
        int negativeDivisorRemainder = Math.floorMod(7L, -3);
        System.out.printf("long,int negative divisor: floorDiv=%d, floorMod=%d%n",
            negativeDivisorQuotient, negativeDivisorRemainder);

        try {
            Math.floorDiv(1L, 0);
        } catch (ArithmeticException ex) {
            System.out.println("zero divisor rejected");
        }

        System.out.println("int overflow quotient: "
            + Math.floorDiv(Integer.MIN_VALUE, -1));
        System.out.println("int overflow remainder: "
            + Math.floorMod(Integer.MIN_VALUE, -1));
    }
}
```

Save as `Main.java`, then compile and run with JDK 9 or later:

```bash
javac --release 9 Main.java
java Main
```

Exact stdout:

```text
int,int: floorDiv=-3, floorMod=2
long,int: floorDiv=-3, floorMod=2
long,long: floorDiv=-3, floorMod=2
long,int negative divisor: floorDiv=-3, floorMod=-2
zero divisor rejected
int overflow quotient: -2147483648
int overflow remainder: 0
```

## 8. Division by zero and overflow cases

Both `floorDiv` and `floorMod` throw `ArithmeticException` when the divisor is `0`. Check the divisor beforehand if your API needs to return a different business error.

A special case is the minimum value divided by `-1`: the mathematical quotient exceeds the representable range of the corresponding integer type.

```java
Math.floorDiv(Integer.MIN_VALUE, -1);
Math.floorMod(Integer.MIN_VALUE, -1);

Math.floorDiv(Long.MIN_VALUE, -1);
Math.floorMod(Long.MIN_VALUE, -1);
```

Because the quotient is not representable, `floorDiv` returns the minimum value of the type (`Integer.MIN_VALUE` or `Long.MIN_VALUE`), following Java integer division overflow behavior. The corresponding remainder is `0`. If your business domain does not permit this situation, check for it separately before performing the division.

Do not assume `floorDiv` detects every overflow case and throws an exception; the behavior of minimum value divided by `-1` is a specified exception for integer division.

## 9. Practical applications

### Partitioning data into groups

Given a `long` position or sequence number, you can compute the group for an `int` group size:

```java
long position = 1_000_000_005L;
int pageSize = 100;

long pageNumber = Math.floorDiv(position, pageSize);
int offset = Math.floorMod(position, pageSize);
```

This example fits cases where `position` may be negative according to data conventions. If positions must be non-negative, validate that condition per the API contract.

### Computing wrap-around indices

To map a `long` sequence number into an array of positive `int` size, `floorMod` keeps the result non-negative:

```java
long sequence = -7L;
int capacity = 5;
int slot = Math.floorMod(sequence, capacity);
```

With `capacity > 0`, `slot` is always between `0` and `capacity - 1`, even when `sequence` is negative. This is useful for circular buffers, buckets, or wrap-around positions.

Do not call this calculation when `capacity` is `0`; and do not use a negative capacity if the result is used as an index.

## 10. Common mistakes

1. **Using `/` when rounding down is required.** For non-integer negative quotients, `/` truncates toward zero; use `Math.floorDiv` if the contract requires floor.
2. **Using `%` when the remainder must share the divisor's sign.** `%` follows truncation-toward-zero division rules; use `Math.floorMod` for floor rules.
3. **Thinking `floorMod(long, int)` returns `long`.** This Java 9 overload returns `int`; `floorMod(long, long)` returns `long`.
4. **Ignoring literal types.** `7` is `int`, `7L` is `long`; argument types determine overload selection.
5. **Assuming an `(int, long)` overload exists.** There is no dedicated overload for that; `int` is widened to `long` and `(long, long)` is selected.
6. **Assuming the remainder is always non-negative.** `floorMod` returns a remainder with the same sign as the divisor; if the divisor is negative, the remainder can be negative.
7. **Failing to check for a zero divisor.** Both methods throw `ArithmeticException` when the divisor is `0`.
8. **Overlooking `MIN_VALUE / -1`.** The quotient is not representable and returns the type's `MIN_VALUE`; the remainder is `0`.
9. **Using `floorMod` with non-positive capacity as an array index.** Validate that capacity is greater than `0` before using the result as an index.
10. **Using `Math.floor(x / y)` with two integer operands.** Integer division already truncates toward zero before `Math.floor` receives the value; use `Math.floorDiv` directly.

## 11. Key takeaways

1. `floorDiv` rounds the quotient down toward negative infinity; Java's `/` truncates the quotient toward zero.
2. `floorMod` is the remainder corresponding to `floorDiv`; the remainder shares the sign of the divisor or is `0`.
3. Java 9 added `floorDiv(long, int)` returning `long` and `floorMod(long, int)` returning `int`.
4. Overloads are selected by the static types of the arguments; `int, long` widens to `long, long`.
5. A divisor of `0` causes `ArithmeticException`.
6. `MIN_VALUE` divided by `-1` overflows the quotient to `MIN_VALUE`, with remainder `0`.
7. With a positive `int` capacity, `floorMod(longValue, capacity)` is a useful way to compute an `int` wrap-around index.