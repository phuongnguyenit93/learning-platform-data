# Distinguishing Floor Division from Truncated-Toward-Zero Division in Java

## Objective

Integer division in Java follows an important rule: the result is truncated toward zero. This rule differs from floor division, which rounds down toward negative infinity.

With positive numbers, both kinds of division usually give the same result. With negative numbers, the results can differ. For example:

- Java integer division: `-13 / 5 == -2`.
- Floor division: `Math.floorDiv(-13, 5) == -3`.

If a program computes time buckets, coordinate grids, pagination, or wrap-around indices that can be negative, choosing the wrong division produces wrong results. Java provides `Math.floorDiv` and `Math.floorMod` to explicitly express floor division and its corresponding remainder.

## 1. Default integer division in Java

When both operands of the `/` operator are integer types (`byte`, `short`, `char`, `int`, `long` after binary numeric promotion), Java performs integer division and drops the fractional part by rounding toward zero.

Example:

~~~java
System.out.println(13 / 5);
System.out.println(-13 / 5);
System.out.println(13 / -5);
System.out.println(-13 / -5);
~~~

Output:

~~~text
2
-2
-2
2
~~~

The rule can be understood as follows:

- The fractional part is discarded.
- The result moves toward zero, not toward negative infinity.
- If the mathematical quotient is an integer, there is no fractional part to discard.

Thus `-13 / 5` yields `-2`, because the mathematical quotient is `-2.6` and the integer closer to zero is `-2`.

This is defined Java behavior and does not depend on the operating system or processor.

## 2. What is floor division?

Floor division takes the greatest integer less than or equal to the mathematical quotient. In other words, the result is rounded toward negative infinity.

In Java, use:

~~~java
Math.floorDiv(int x, int y)
Math.floorDiv(long x, long y)
~~~

Overloads accepting `long` and `int` are also available to handle mixed operands without manual casting. `Math.floorDiv` and `Math.floorMod` have been standard APIs since Java 8, so they work in Java 9 code and newer versions.

Example:

~~~java
System.out.println(Math.floorDiv(13, 5));
System.out.println(Math.floorDiv(-13, 5));
System.out.println(Math.floorDiv(13, -5));
System.out.println(Math.floorDiv(-13, -5));
~~~

Output:

~~~text
2
-3
-3
2
~~~

The difference becomes clear when the mathematical quotient is a non-integer negative number:

- `-13 / 5` truncates toward zero to `-2`.
- `Math.floorDiv(-13, 5)` rounds down to `-3`.
- `13 / -5` truncates toward zero to `-2`.
- `Math.floorDiv(13, -5)` rounds down to `-3`.

If the quotient is already an integer, `/` and `floorDiv` give the same result.

## 3. Comparison table across operand signs

The table below shows the difference between default integer division and floor division:

| x | y | `x / y` (toward 0) | `Math.floorDiv(x, y)` |
|---:|---:|---:|---:|
| 13 | 5 | 2 | 2 |
| -13 | 5 | -2 | -3 |
| 13 | -5 | -2 | -3 |
| -13 | -5 | 2 | 2 |
| 15 | 5 | 3 | 3 |
| -15 | 5 | -3 | -3 |

Summary rules to remember:

- Both operands have the same sign: the quotient is non-negative; for typical cases, both approaches yield the same result.
- Operands have opposite signs and the division has a remainder: default division truncates toward zero, while floor division goes down one more unit.
- Exact division: both approaches yield the same result.

Do not test only with positive numbers. Bugs related to floor division usually appear only when the numerator or denominator is negative.

## 4. Remainder: the % operator and Math.floorMod

Division with remainder accompanies the quotient rounding rule.

Java's `%` operator returns a remainder with the same sign as the left operand (the dividend), except when the remainder is 0.

`Math.floorMod(x, y)` returns the remainder corresponding to `Math.floorDiv(x, y)`. A non-zero remainder has the same sign as the right operand (the divisor).

Example:

~~~java
System.out.println(-13 % 5);
System.out.println(Math.floorMod(-13, 5));

System.out.println(13 % -5);
System.out.println(Math.floorMod(13, -5));
~~~

Output:

~~~text
-3
2
3
-2
~~~

Full table:

| x | y | `x % y` | `Math.floorMod(x, y)` |
|---:|---:|---:|---:|
| 13 | 5 | 3 | 3 |
| -13 | 5 | -3 | 2 |
| 13 | -5 | 3 | -2 |
| -13 | -5 | -3 | -3 |
| 15 | 5 | 0 | 0 |
| -15 | 5 | 0 | 0 |

Both `%` and `floorMod` return 0 when division is exact. Only when there is a remainder does the sign difference appear.

## 5. Relationship between quotient and remainder

For integer division without quotient overflow, this can be expressed as:

~~~text
x = (x / y) * y + (x % y)
x = Math.floorDiv(x, y) * y + Math.floorMod(x, y)
~~~

Both quotient/remainder pairs reconstruct the dividend, but because the quotient selection rule differs, the remainder differs too.

Example with `x = -13`, `y = 5`:

- Truncated toward zero: `-13 = (-2) * 5 + (-3)`.
- Floor division: `-13 = (-3) * 5 + 2`.

With `floorMod`, the remainder has the same sign as the divisor and a smaller magnitude than the divisor. This is useful when normalizing an index or position within a cycle.

For the special case `Integer.MIN_VALUE / -1` or `Long.MIN_VALUE / -1`, the mathematical quotient cannot be represented in the corresponding type. Java preserves integer division overflow behavior; do not use this case to reason about unbounded mathematical quotients.

## 6. Practical applications of floorDiv and floorMod

### Partitioning time into buckets

When dividing timestamps into fixed time intervals, timestamps can be negative if they precede the epoch. To make each bucket represent a proper half-open interval along the timeline, use floor division.

Example dividing seconds into one-minute buckets:

~~~java
long epochSecond = -1L;
long minuteBucket = Math.floorDiv(epochSecond, 60L);

System.out.println(minuteBucket);
~~~

Output:

~~~text
-1
~~~

Second `-1` belongs to minute bucket `-1`, i.e., the interval from second `-60` up to before second `0`. Using `epochSecond / 60` gives 0 due to truncation toward zero, which misplaces pre-epoch timestamps into the bucket starting at the epoch.

### Wrap-around index or cyclic position

When normalizing a potentially negative index into the range from 0 to `size - 1`, use `floorMod`:

~~~java
int size = 5;
int index = -1;

int normalized = Math.floorMod(index, size);
System.out.println(normalized);
~~~

Output:

~~~text
4
~~~

Position `-1` maps to the last element. Using `index % size` produces `-1`, which is not a valid array or List index.

Example retrieving an element in an array by cyclic index:

~~~java
String[] days = {"Mon", "Tue", "Wed", "Thu", "Fri"};

int offset = -1;
String day = days[Math.floorMod(offset, days.length)];

System.out.println(day);
~~~

Output:

~~~text
Fri
~~~

Use this only when business rules genuinely define cyclic indexing. For out-of-range indices that should report an error, perform bounds checking instead of silently normalizing.

## 7. Distinguishing Math.floor, floorDiv, and floating-point division

These APIs serve different data types and purposes:

- `Math.floor(double)` takes a floating-point number and returns the largest double value not exceeding the input.
- `Math.floorDiv(int, int)` and its overloads perform integer division rounded down.
- The `/` operator with integer operands truncates the quotient toward zero.
- The `/` operator with floating-point operands performs floating-point division without automatically truncating the fractional part.

Example:

~~~java
System.out.println(-13 / 5);
System.out.println(Math.floor(-13.0 / 5.0));
System.out.println(Math.floorDiv(-13, 5));
~~~

Output:

~~~text
-2
-3.0
-3
~~~

Use `Math.floorDiv` when the data is integer and you need a floored integer quotient. There is no need to convert integers to double just to call Math.floor; that conversion can lose precision for large values.

With `BigDecimal`, choose `RoundingMode.FLOOR` if rounding toward negative infinity is needed, or `RoundingMode.DOWN` if truncating toward zero is needed. The rounding rule must be chosen explicitly according to business requirements and the desired scale.

## 8. Division by zero and overflow cases

### Division by zero

Integer division by 0 throws `ArithmeticException`. The `Math.floorDiv` and `Math.floorMod` methods also throw this exception when the divisor is 0.

~~~java
int quotient = Math.floorDiv(10, 0); // ArithmeticException
~~~

If the denominator comes from external data, validate it or handle the exception according to the method's contract.

### MIN_VALUE divided by -1

The positive counterpart of `Integer.MIN_VALUE` cannot be represented by the int type. Therefore:

~~~java
System.out.println(Integer.MIN_VALUE / -1);
System.out.println(Math.floorDiv(Integer.MIN_VALUE, -1));
System.out.println(Integer.MIN_VALUE % -1);
~~~

Output:

~~~text
-2147483648
-2147483648
0
~~~

This is specified overflow for integer division; division does not throw ArithmeticException in this case. The same rule applies to `Long.MIN_VALUE` divided by `-1L`.

If the application requires detecting every overflow case, check the boundary case manually or use an appropriately wide representation. `Math.floorDiv` is not an overflow-checking method.

## 9. Complete runnable example

File `FloorDivisionDemo.java`:

~~~java
public class FloorDivisionDemo {
    public static void main(String[] args) {
        int[][] cases = {
                {13, 5},
                {-13, 5},
                {13, -5},
                {-13, -5}
        };

        for (int[] values : cases) {
            int x = values[0];
            int y = values[1];

            System.out.println(
                    x + " / " + y
                    + " = " + (x / y)
                    + ", floorDiv = " + Math.floorDiv(x, y)
                    + ", % = " + (x % y)
                    + ", floorMod = " + Math.floorMod(x, y)
            );
        }

        long epochSecond = -1L;
        System.out.println("minute bucket: "
                + Math.floorDiv(epochSecond, 60L));

        int normalizedIndex = Math.floorMod(-1, 5);
        System.out.println("normalized index: " + normalizedIndex);

        System.out.println("MIN / -1: "
                + Math.floorDiv(Integer.MIN_VALUE, -1));
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 -Xlint:all FloorDivisionDemo.java
java FloorDivisionDemo
~~~

Standard output:

~~~text
13 / 5 = 2, floorDiv = 2, % = 3, floorMod = 3
-13 / 5 = -2, floorDiv = -3, % = -3, floorMod = 2
13 / -5 = -2, floorDiv = -3, % = 3, floorMod = -2
-13 / -5 = 2, floorDiv = 2, % = -3, floorMod = -3
minute bucket: -1
normalized index: 4
MIN / -1: -2147483648
~~~

The example tests all four sign combinations, quotient/remainder pairs, negative time buckets, wrap-around indices, and the int boundary case.

## 10. Common mistakes

| Mistake | Cause | Fix |
|---|---|---|
| Using `/` when timeline buckets with negative values are needed | `/` truncates toward 0, potentially misassigning negative buckets | Use `Math.floorDiv` |
| Using `%` to normalize negative indices | Remainder can be negative | Use `Math.floorMod` if the index is genuinely cyclic |
| Thinking `floorDiv` differs from `/` only when the numerator is negative | A negative denominator can also create a difference when there is a remainder | Test both signs of both operands |
| Using `Math.floor(x / y)` with large integers | Casting to double can lose precision | Use `Math.floorDiv` on the appropriate integer type |
| Thinking dividing MIN_VALUE by -1 throws an exception | This case overflows without throwing ArithmeticException | Check explicitly if business logic needs to detect overflow |
| Forgetting to handle zero divisor | Integer division and floorDiv/floorMod both throw ArithmeticException | Validate input or handle the exception |
| Using floorMod for indices that should report errors | Normalization can hide out-of-range data | Use only when wrap-around behavior is required |

## 11. Selection checklist

- Need integer division by standard Java rules: use `/`.
- Need quotient rounded toward negative infinity: use `Math.floorDiv`.
- Need remainder matching floor division: use `Math.floorMod`.
- Need remainder keeping the dividend's sign: use `%`.
- Working with negative timestamps or pre-epoch buckets: consider `floorDiv`.
- Normalizing potentially negative cyclic indices: consider `floorMod`.
- Check for non-zero denominator and the `MIN_VALUE` divided by `-1` case.
- Do not convert to double if the calculation requires integer precision.
- With BigDecimal, explicitly choose the RoundingMode matching the required rounding rule.

Distinguishing quotient truncation toward zero from rounding down ensures division involving negative numbers produces results aligned with mathematical and business meaning. When floor division is needed, use `Math.floorDiv` together with `Math.floorMod` so the quotient and remainder follow the same rule.