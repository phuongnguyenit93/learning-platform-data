# `floorDiv`, `floorMod`, and Handling Negative Numbers in Java

**Topic:** Java 8 → Arithmetic → `floorDiv`, `floorMod`, and handling negative numbers.

When programming in Java with **negative integers**, the results of `/` division and `%` remainder often differ from mathematical **floor** division. The two methods **`Math.floorDiv(x, y)`** and **`Math.floorMod(x, y)`** were added in **Java 8** to support bucket partitioning, circular indexing, grouping negative values, handling timestamps before 1970, and algorithms requiring remainders that match the sign of the **divisor**.

Remember immediately:

~~~java
System.out.println(-7 / 3);               // -2
System.out.println(-7 % 3);               // -1

System.out.println(Math.floorDiv(-7, 3)); // -3
System.out.println(Math.floorMod(-7, 3)); //  2
~~~

All four results above are **correct**, yet follow **two different division rules**:

- Java's **`/`** operator on `int` and `long` computes the integer quotient by **truncating toward zero**.
- The **`%`** operator is the remainder paired with that division; any non-zero remainder has the **same sign as the dividend** (`x`).
- **`Math.floorDiv(x, y)`** chooses the integer quotient by **rounding toward negative infinity**.
- **`Math.floorMod(x, y)`** returns the remainder matching floor division; any non-zero remainder has the **same sign as the divisor** (`y`).

**This is current knowledge**: `Math.floorDiv` and `Math.floorMod` remain official APIs in Java SE 26, not removed or obsolete APIs. This lesson uses **Java 17+** for standalone example programs while explicitly noting overloads/methods added after Java 8 to avoid version confusion.

## 1. Learning objectives

After this lesson, you can:

1. Precisely distinguish `/`, `%`, `Math.floorDiv`, and `Math.floorMod`.
2. Explain **truncation toward zero** and **rounding toward negative infinity** on a number line.
3. Compute quotients and remainders accurately across **all four sign combinations**: `(+,+)`, `(-,+)`, `(+,-)`, `(-,-)`.
4. Apply the identity `x = floorDiv(x,y) * y + floorMod(x,y)` accurately under Java integer arithmetic rules.
5. Prove that when **`y > 0`**, `floorMod(x, y)` always lies in **`0` to `y-1`**.
6. Explain why when **`y < 0`**, `floorMod` can be negative and is **not** a valid array index.
7. Pick the right overload (`int/int`, `long/long`, `long/int`) and understand version differences.
8. Handle **division by 0** and the **`MIN_VALUE / -1`** integer overflow case.
9. Know when to use `Math.floorDivExact` (Java 18+).
10. Apply `floorMod` to **circular indexing**, sharding, bucketing, and periodic schedules.
11. Apply `floorDiv`/`floorMod` to **milliseconds before the Unix epoch** without skewing buckets.
12. Avoid converting to `double` and calling `Math.floor` when exact integer quotients for `long` are needed.
13. Compare against `BigInteger.remainder` and `BigInteger.mod`.
14. Write property-based unit tests rather than testing positive numbers only.

## 2. Core concepts: dividend, divisor, quotient, and remainder

Suppose we have two integers:

~~~text
x = -7       (dividend)
y =  3       (divisor; must be non-zero)

q = integer quotient
r = remainder
~~~

We want to express:

~~~text
x = q × y + r
~~~

With Java's **truncating-toward-zero division**:

~~~text
-7 / 3 = -2
-7 % 3 = -1

-7 = (-2) × 3 + (-1)
~~~

With **floor division**:

~~~text
Math.floorDiv(-7, 3) = -3
Math.floorMod(-7, 3) =  2

-7 = (-3) × 3 + 2
~~~

Both approaches reconstruct the original dividend. The difference lies in the **quotient selection rule**; changing the quotient shifts the paired remainder accordingly.

### 2.1. Do not confuse integer division with floating-point division

~~~java
int a = -7;
int b = 3;

System.out.println(a / b);           // -2
System.out.println((double) a / b);  // -2.3333333333333335
~~~

Dividing two `int`s yields an `int`; floating-point division requires a `double` operand. Yet **`Math.floorDiv` is not `double` division**. It accepts integers, returns integers, and enforces floor rounding accurately within integer bounds per API contract.

### 2.2. What does `floor` mean?

The mathematical **`floor(z)`** function returns the largest integer **not greater than `z`**.

~~~text
floor( 2.7) =  2
floor( 2.0) =  2
floor(-2.0) = -2
floor(-2.3) = -3
floor(-2.7) = -3
~~~

Therefore:

~~~text
-7 / 3 as a real number = -2.3333...
floor(-7 / 3)           = -3

7 / (-3) as a real number = -2.3333...
floor(7 / -3)             = -3
~~~

**Rounding down** is not the same as **dropping the fractional part**. For non-integer negative numbers, rounding down moves toward **negative infinity**, unlike truncating toward 0.

## 3. Complete result table across all four sign combinations

This is the most important table in the lesson:

| `x` | `y` | `x / y` | `x % y` | `Math.floorDiv(x,y)` | `Math.floorMod(x,y)` |
|---:|---:|---:|---:|---:|---:|
| `7` | `3` | `2` | `1` | `2` | `1` |
| `-7` | `3` | `-2` | `-1` | `-3` | `2` |
| `7` | `-3` | `-2` | `1` | `-3` | `-2` |
| `-7` | `-3` | `2` | `-1` | `2` | `-1` |
| `-6` | `3` | `-2` | `0` | `-2` | `0` |
| `0` | `-3` | `0` | `0` | `0` | `0` |
| `1` | `-3` | `0` | `1` | `-1` | `-2` |
| `-1` | `3` | `0` | `-1` | `-1` | `2` |
| `-1` | `-3` | `0` | `-1` | `0` | `-1` |

### 3.1. Same signs: `floorDiv` and `/` normally agree

When `x` and `y` share the same sign and `y != 0`, the real quotient is non-negative, so truncating toward 0 and floor give the same result.

~~~text
7 / 3           = 2
floorDiv(7, 3)  = 2

-7 / -3         = 2
floorDiv(-7,-3) = 2
~~~

**Boundary arithmetic exception to treat separately:** `Integer.MIN_VALUE / -1` and `Long.MIN_VALUE / -1` have a mathematical quotient unrepresentable in the type, even though those operands have opposite signs. The overflow section explains this.

### 3.2. Opposite signs and non-exact division: results differ

~~~text
-7 / 3             = -2
floorDiv(-7, 3)    = -3

7 / -3             = -2
floorDiv(7, -3)    = -3
~~~

Because the exact quotient is a non-integer negative number, rounding down yields an integer one smaller than truncating toward 0.

### 3.3. Exact division: `floorDiv` and `/` agree

~~~text
-6 / 3             = -2
floorDiv(-6, 3)    = -2

6 / -3             = -2
floorDiv(6, -3)    = -2
~~~

When the remainder is 0, the quotient is already an exact integer, so rounding direction makes no difference.

### 3.4. When both are negative, the remainder is negative

~~~text
Math.floorDiv(-7, -3) =  2
Math.floorMod(-7, -3) = -1

-7 = 2 × (-3) + (-1)
~~~

This shows **`floorMod` is not always non-negative**. It is guaranteed non-negative only when **the divisor is positive**.

## 4. Runnable example: comparing all four operations

Save as **`FloorDivisionBasicsDemo.java`**:

~~~java
public class FloorDivisionBasicsDemo {
    public static void main(String[] args) {
        int[][] pairs = {
                {7, 3},
                {-7, 3},
                {7, -3},
                {-7, -3},
                {-6, 3},
                {0, -3},
                {1, -3},
                {-1, 3},
                {-1, -3}
        };

        for (int[] pair : pairs) {
            int x = pair[0];
            int y = pair[1];

            System.out.println(
                    x + "," + y
                    + " -> /=" + (x / y)
                    + " %=" + (x % y)
                    + " floorDiv=" + Math.floorDiv(x, y)
                    + " floorMod=" + Math.floorMod(x, y));
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 FloorDivisionBasicsDemo.java
java FloorDivisionBasicsDemo
~~~

**JDK-verified stdout:**

~~~text
7,3 -> /=2 %=1 floorDiv=2 floorMod=1
-7,3 -> /=-2 %=-1 floorDiv=-3 floorMod=2
7,-3 -> /=-2 %=1 floorDiv=-3 floorMod=-2
-7,-3 -> /=2 %=-1 floorDiv=2 floorMod=-1
-6,3 -> /=-2 %=0 floorDiv=-2 floorMod=0
0,-3 -> /=0 %=0 floorDiv=0 floorMod=0
1,-3 -> /=0 %=1 floorDiv=-1 floorMod=-2
-1,3 -> /=0 %=-1 floorDiv=-1 floorMod=2
-1,-3 -> /=0 %=-1 floorDiv=0 floorMod=-1
~~~

**Group explanation:**

1. `7,3`: normal positive integers, both approaches match.
2. `-7,3`: `/` truncates toward 0 to `-2`; `floorDiv` drops to `-3`, shifting `floorMod` to `2`.
3. `7,-3`: `%` remainder is `+1` matching the dividend; `floorMod` is `-2` matching the divisor.
4. `-7,-3`: positive quotient `2`, negative remainder `-1`.
5. `-6,3`: exact division, both remainders are `0`.
6. `0,-3`: `0` divided by non-zero yields quotient and remainder `0`.
7. `1,-3`: truncating quotient is `0`, `floorDiv` is `-1`.
8. `-1,3`: very useful for testing just below `0`; `floorDiv=-1`, `floorMod=2`.
9. `-1,-3`: real quotient is positive so `floorDiv=0`; floor remainder is `-1`.

The program intentionally **omits division by 0**, because `/`, `%`, `Math.floorDiv`, and `Math.floorMod` on integers all throw `ArithmeticException` there.

## 5. What rules do `/` and `%` follow in Java?

For `int` and `long`, Java uses integer division with **truncation toward zero**.

~~~text
7 / 3   = 2
-7 / 3  = -2
7 / -3  = -2
-7 / -3 = 2
~~~

The `%` remainder is defined alongside the `/` quotient:

~~~text
(x / y) * y + (x % y) == x
~~~

For ordinary arithmetic, whenever `x % y` is non-zero, its sign matches **`x`**, not `y`.

~~~text
-7 % 3  = -1
7 % -3  = 1
-7 % -3 = -1
~~~

**Do not call `%` a "non-negative modulo".** In many mathematical texts and other languages, "modulo" follows a different remainder rule; in Java, `%` is accurately the **remainder operator** paired with truncating division.

### 5.1. Why does `%` easily break array indexing?

~~~java
int index = -1 % 7;     // -1
int value = array[index]; // ArrayIndexOutOfBoundsException
~~~

This is an **illustrative anti-pattern** assuming `array` is declared.

When you need a value from `0` to `length - 1` for a non-empty array, use:

~~~java
int index = Math.floorMod(-1, 7); // 6
~~~

Never use `%` when `x` can be negative and the output must lie within non-negative indices.

## 6. Definition of `floorDiv`

For a non-zero divisor:

~~~text
q = Math.floorDiv(x, y)
  = floor(x / y) under the exact mathematical quotient
~~~

`floor` means choosing the largest integer not exceeding the real quotient.

**Do not implement this via `double`** if the code needs exactness for large `long` values. `Math.floorDiv` uses integer arithmetic per contract, avoiding precision loss from casting `long` to `double`.

### 6.1. Why does `floorDiv` differ from `/` precisely where needed?

When the two numbers have opposite signs and do not divide evenly:

~~~text
x / y                 : rounds negative quotient toward 0
Math.floorDiv(x, y)  : rounds negative quotient toward -∞
~~~

Example:

~~~text
-4 / 3                = -1
Math.floorDiv(-4, 3)  = -2
~~~

If signs match or division is exact, the results normally match.

### 6.2. Do not confuse with `Math.floor(double)`

~~~java
Math.floor(-7.0 / 3.0) // double -3.0
Math.floorDiv(-7, 3)   // int -3
~~~

`Math.floor(double)` operates on `double` and returns `double`. `Math.floorDiv` operates on `int`/`long` and returns the matching integer type, suitable for bucketing and integer modulo.

## 7. Definition and range of `floorMod`

Oracle defines:

~~~text
r = Math.floorMod(x, y)
  = x - Math.floorDiv(x, y) * y
~~~

Thus within type-safe arithmetic, the quotient/remainder pair satisfies:

~~~text
Math.floorDiv(x, y) * y
    + Math.floorMod(x, y)
    == x
~~~

### 7.1. When the divisor is positive

If **`y > 0`**, then:

~~~text
0 <= Math.floorMod(x, y) < y
~~~

This holds whether `x` is negative, 0, or positive:

~~~text
floorMod(-8, 7) = 6
floorMod(-1, 7) = 6
floorMod( 0, 7) = 0
floorMod( 8, 7) = 1
~~~

Therefore `Math.floorMod(x, n)` is the natural choice to map possibly negative integers into **`0..n-1`**, provided `n > 0`.

### 7.2. When the divisor is negative

If **`y < 0`**, then:

~~~text
y < Math.floorMod(x, y) <= 0
~~~

Example:

~~~text
Math.floorMod( 7, -3) = -2
Math.floorMod(-7, -3) = -1
Math.floorMod( 6, -3) =  0
~~~

**Hence you cannot claim `Math.floorMod` always returns positive results.** The exact rule: a non-zero remainder has the **same sign as the divisor**, or else equals 0.

### 7.3. When the divisor equals `±1`

Every integer is divisible by 1 and -1, so:

~~~text
Math.floorMod(x,  1) = 0
Math.floorMod(x, -1) = 0
~~~

The quotient has a special overflow case when `x` is `MIN_VALUE` and `y` is `-1`, covered in its own section. The remainder is still 0 per API.

### 7.4. Do not blindly use `Math.abs(y)` in range checks

`Math.abs(Integer.MIN_VALUE)` stays `Integer.MIN_VALUE` due to overflow, and likewise for `Long.MIN_VALUE`. When code must handle the full integer range, checking remainder bounds with `Math.abs(y)` can fail.

**Check the sign of `y` directly**:

~~~java
if (y > 0) {
    // 0 <= r && r < y
} else {
    // y < r && r <= 0
}
~~~

Assume `y != 0` has already been verified.

## 8. Deriving the result by hand when `x` is negative and `y` is positive

Pick:

~~~text
x = -8
y = 7
~~~

We want a floor quotient and a remainder between 0 and 6:

~~~text
-8 = (-2) × 7 + 6
~~~

Hence:

~~~java
Math.floorDiv(-8, 7) == -2
Math.floorMod(-8, 7) == 6
~~~

Whereas truncating division gives:

~~~text
-8 / 7 = -1
-8 % 7 = -1

-8 = (-1) × 7 + (-1)
~~~

**If you want "week -2, day 6 of the week"**, `floorDiv`/`floorMod` fits far better than `/` and `%`.

With a positive divisor, `floorMod` acts as the **non-negative Euclidean remainder**, ideal for indexing and bucketing.

## 9. Sign of the remainder: `%` vs. `floorMod`

| Case | Non-zero `%` | Non-zero `floorMod` |
|---|---|---|
| `x > 0, y > 0` | Positive | Positive |
| `x < 0, y > 0` | Negative | Positive |
| `x > 0, y < 0` | Positive | Negative |
| `x < 0, y < 0` | Negative | Negative |

If `x` is divisible by `y`, both remainders are 0. If both share the same sign and division is inexact, `%` and `floorMod` match; if opposite signs and inexact, they differ.

### 9.1. Note on the term "modulo"

Many libraries and languages provide a mod operator whose remainder is always non-negative for a positive modulus. In Java:

- `x % n` is **not** guaranteed non-negative when `x` is negative.
- `Math.floorMod(x, n)` guarantees **`0..n-1`** when **`n > 0`**.
- For **`n < 0`**, `Math.floorMod` can be negative, matching the divisor's sign.

**Only call it "always non-negative mod" after stating the precondition `n > 0`.**

## 10. Overloads and API history still valid today

Key overloads on `Math`:

| Signature | Return type | Since |
|---|---|---|
| `Math.floorDiv(int x, int y)` | `int` | Java 8 |
| `Math.floorDiv(long x, long y)` | `long` | Java 8 |
| `Math.floorMod(int x, int y)` | `int` | Java 8 |
| `Math.floorMod(long x, long y)` | `long` | Java 8 |
| `Math.floorDiv(long x, int y)` | `long` | Java 9 |
| `Math.floorMod(long x, int y)` | `int` | Java 9 |
| `Math.floorDivExact(int x, int y)` | `int` | Java 18 |
| `Math.floorDivExact(long x, long y)` | `long` | Java 18 |

All of these overloads appear in **Java SE 26** documentation.

### 10.1. `int` overloads

~~~java
int q = Math.floorDiv(-7, 3); // -3
int r = Math.floorMod(-7, 3); //  2
~~~

### 10.2. `long` overloads

~~~java
long q = Math.floorDiv(-7L, 3L); // -3
long r = Math.floorMod(-7L, 3L); //  2
~~~

### 10.3. Mixed `long`/`int` overloads

~~~java
long quotient = Math.floorDiv(-10L, 3);
int remainder = Math.floorMod(-10L, 3);
~~~

These mixed overloads were added in **Java 9**. For projects locked to Java 8, use the **`(long,long)`** overload and narrow with overflow checking if needed.

### 10.4. Know the return types

`Math.floorMod(long, int)` returns **`int`**, because the remainder's magnitude is smaller than the `int` divisor (within valid bounds). `Math.floorMod(long,long)` returns **`long`**.

When reading code with `3` vs. `3L`, watch which overload gets selected:

~~~java
int a = Math.floorMod(-10L, 3);   // int
long b = Math.floorMod(-10L, 3L); // long
~~~

**There are no `floorDiv`/`floorMod` overloads for `double` or `BigDecimal`**. These methods target `int`/`long` integer arithmetic.

## 11. Example: `int`, `long`, and mixed overloads

Save as **`FloorDivOverloadsDemo.java`**:

~~~java
public class FloorDivOverloadsDemo {
    public static void main(String[] args) {
        int intQuotient = Math.floorDiv(-10, 3);
        int intRemainder = Math.floorMod(-10, 3);

        long longQuotient = Math.floorDiv(-10L, 3L);
        long longRemainder = Math.floorMod(-10L, 3L);

        long mixedQuotient = Math.floorDiv(-10L, 3);
        int mixedRemainder = Math.floorMod(-10L, 3);

        System.out.println("int=" + intQuotient
                + "," + intRemainder);

        System.out.println("long=" + longQuotient
                + "," + longRemainder);

        System.out.println("mixed=" + mixedQuotient
                + "," + mixedRemainder);
    }
}
~~~

~~~bash
javac -encoding UTF-8 FloorDivOverloadsDemo.java
java FloorDivOverloadsDemo
~~~

**Stdout:**

~~~text
int=-4,2
long=-4,2
mixed=-4,2
~~~

**Explanation:** `-10` floor-divided by `3` gives quotient `-4` and remainder `2` in all three cases. Only the **signatures and return types** differ, not the mathematical meaning. The program requires at least Java 9 due to the mixed `long`/`int` overloads; Java 17+ runs it directly.

## 12. Special case: division by 0

For integers, both operators and both methods:

~~~java
x / 0
x % 0
Math.floorDiv(x, 0)
Math.floorMod(x, 0)
~~~

all throw **`ArithmeticException`**.

### 12.1. Validate divisors with business meaning

In real systems:

~~~java
static int normalizedIndex(int value, int size) {
    if (size <= 0) {
        throw new IllegalArgumentException(
                "size must be positive");
    }
    return Math.floorMod(value, size);
}
~~~

This is an illustrative Java method snippet. Checking `size > 0` not only prevents division by zero, but also rejects negative sizes — essential because array indices cannot be negative.

### 12.2. Why not simply catch `ArithmeticException`?

If `size` is an array length, a negative number is **invalid input** even though `Math.floorMod(value, size)` could compute a negative remainder. Validate the contract at the boundary, then let `Math.floorMod` handle negative dividends.

### 12.3. Java exception messages are not a stable API

When `ArithmeticException` is thrown, do not build business logic around its exact message string (such as `"/ by zero"`). Catch the exception type or validate explicitly upfront.

## 13. Dangerous boundary: `Integer.MIN_VALUE / -1`

`int` has range:

~~~text
Integer.MIN_VALUE = -2147483648
Integer.MAX_VALUE =  2147483647
~~~

Mathematically:

~~~text
-2147483648 / -1 = +2147483648
~~~

This positive result **exceeds `Integer.MAX_VALUE`**, so it cannot fit in `int`.

In Java integer arithmetic:

~~~java
Integer.MIN_VALUE / -1
~~~

**does not throw `ArithmeticException` for overflow**. It returns **`Integer.MIN_VALUE`** under Java's special integer-division overflow rule.

`Math.floorDiv(Integer.MIN_VALUE, -1)` also returns **`Integer.MIN_VALUE`** per contract. `Math.floorMod(Integer.MIN_VALUE, -1)` returns **`0`**, since division is exact.

### 13.1. `Long.MIN_VALUE` behaves identically

~~~text
Long.MIN_VALUE  = -9223372036854775808
Long.MAX_VALUE  =  9223372036854775807
~~~

`Math.floorDiv(Long.MIN_VALUE, -1L)` returns `Long.MIN_VALUE` because the positive mathematical quotient exceeds `long`.

### 13.2. Do not mistake this for an exact mathematical floor quotient

This is an **integer-type overflow exception to the rule**, not a change in the definition of floor. If business logic must detect every overflow, check for it explicitly.

### 13.3. `Math.floorDivExact` (Java 18+)

Modern Java includes:

~~~java
Math.floorDivExact(Integer.MIN_VALUE, -1)
Math.floorDivExact(Long.MIN_VALUE, -1L)
~~~

This method **throws `ArithmeticException`** on the `MIN_VALUE / -1` overflow case, as well as on division by zero.

**Important version note:** `Math.floorDivExact` was added in **Java 18**, so code calling it **does not compile on Java 17**. If your project targets Java 17, guard the boundary explicitly before calling `floorDiv`, or use `BigInteger` when quotients exceeding `long` must be represented.

### 13.4. Do not confuse `floorDivExact` with `/`

`floorDivExact` still uses **floor rounding**, adding overflow detection. By contrast, `Math.divideExact` (also Java 18+) computes **truncating quotients with overflow detection**, so it does not replace `floorDiv` where rounding toward negative infinity is needed.

## 14. Overflow and divide-by-zero example in Java 17+

Save as **`FloorDivisionEdgeDemo.java`**:

~~~java
public class FloorDivisionEdgeDemo {
    public static void main(String[] args) {
        int min = Integer.MIN_VALUE;

        System.out.println("min=" + min);
        System.out.println("slash=" + (min / -1));
        System.out.println("floorDiv="
                + Math.floorDiv(min, -1));
        System.out.println("floorMod="
                + Math.floorMod(min, -1));

        long longMin = Long.MIN_VALUE;

        System.out.println("longFloorDiv="
                + Math.floorDiv(longMin, -1L));
        System.out.println("longFloorMod="
                + Math.floorMod(longMin, -1L));

        try {
            Math.floorDiv(12, 0);
        } catch (ArithmeticException ex) {
            System.out.println("zeroDiv=ArithmeticException");
        }

        try {
            Math.floorMod(12, 0);
        } catch (ArithmeticException ex) {
            System.out.println("zeroMod=ArithmeticException");
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 FloorDivisionEdgeDemo.java
java FloorDivisionEdgeDemo
~~~

**Stdout:**

~~~text
min=-2147483648
slash=-2147483648
floorDiv=-2147483648
floorMod=0
longFloorDiv=-9223372036854775808
longFloorMod=0
zeroDiv=ArithmeticException
zeroMod=ArithmeticException
~~~

**Explanation:** Both `/` and `floorDiv` share the special `MIN_VALUE/-1` overflow behavior. Both `floorDiv` and `floorMod` throw `ArithmeticException` when `y==0`. The example avoids relying on exception message text.

### 14.1. Separate Java 18+ example: `floorDivExact`

Save as **`FloorDivExactDemo.java`** and compile only on **Java 18+**:

~~~java
public class FloorDivExactDemo {
    public static void main(String[] args) {
        try {
            Math.floorDivExact(Integer.MIN_VALUE, -1);
        } catch (ArithmeticException ex) {
            System.out.println("intOverflowDetected=true");
        }

        try {
            Math.floorDivExact(Long.MIN_VALUE, -1L);
        } catch (ArithmeticException ex) {
            System.out.println("longOverflowDetected=true");
        }

        System.out.println("normal="
                + Math.floorDivExact(-7, 3));
    }
}
~~~

~~~bash
javac -encoding UTF-8 FloorDivExactDemo.java
java FloorDivExactDemo
~~~

**Stdout:**

~~~text
intOverflowDetected=true
longOverflowDetected=true
normal=-3
~~~

If your project runs on Java 17, do not put `floorDivExact` into production code without upgrading your source/runtime level. It is a current API, yet **outside the Java 8/17 API surface**.

## 15. Avoid using `Math.floor` on `double` instead of `floorDiv(long,long)`

A precision-broken formula:

~~~java
long quotient = (long) Math.floor(
        (double) x / (double) y);
~~~

For large `long` values, casting to `double` loses low-order bits. When the floor quotient sits near an integer boundary, conversion error can shift the result.

Verified example:

~~~java
long x = Long.MAX_VALUE;

long exact = Math.floorDiv(x, 2L);

long fromDouble =
        (long) Math.floor((double) x / 2.0);
~~~

Result:

~~~text
exact      = 4611686018427387903
fromDouble = 4611686018427387904
~~~

`Long.MAX_VALUE` cannot be represented exactly in `double`. Floating-point division followed by casting back to `long` gets the integer part wrong.

**Never cast `int`/`long` to `double` just to emulate floor division.** `Math.floorDiv` exists specifically with integer-exact contracts. If results can exceed `long`, use `BigInteger` with the proper division strategy.

## 16. Application 1 — circular indexing

Suppose you have a 7-slot ring with valid indices:

~~~text
0 1 2 3 4 5 6
~~~

You want to map every integer (including negatives) onto the ring:

~~~text
-1 -> 6
-2 -> 5
-7 -> 0
-8 -> 6
 0 -> 0
 7 -> 0
 8 -> 1
~~~

When **the slot count is positive**, use:

~~~java
int normalized = Math.floorMod(index, size);
~~~

### 16.1. Why isn't `%` sufficient?

~~~java
int size = 7;

System.out.println(-1 % size);               // -1
System.out.println(Math.floorMod(-1, size)); //  6
~~~

`-1` is an invalid array index, whereas `6` is the last slot in a 7-element ring.

### 16.2. Standalone demo

Save as **`CircularIndexDemo.java`**:

~~~java
public class CircularIndexDemo {
    static int normalize(int index, int size) {
        if (size <= 0) {
            throw new IllegalArgumentException(
                    "size must be positive");
        }
        return Math.floorMod(index, size);
    }

    public static void main(String[] args) {
        int size = 7;

        int[] inputs = {-10, -8, -1, 0, 7, 8, 22};

        for (int index : inputs) {
            System.out.println(index + " -> "
                    + normalize(index, size));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 CircularIndexDemo.java
java CircularIndexDemo
~~~

**Stdout:**

~~~text
-10 -> 4
-8 -> 6
-1 -> 6
0 -> 0
7 -> 0
8 -> 1
22 -> 1
~~~

**Explanation:** Because `size=7>0`, `floorMod` always returns values in `0..6`. For `index=-10`, `-10 = (-2)*7 + 4`, so the normalized slot is `4`.

### 16.3. Never write `Math.abs(index) % size`

An error-prone approach:

~~~java
int normalized = Math.abs(index) % size;
~~~

**Wrong semantics:** `-1` maps to `1`, whereas on a 7-slot ring, stepping backward one step from `0` should land on `6`.

**Wrong at `MIN_VALUE`:** `Math.abs(Integer.MIN_VALUE)` stays negative due to overflow, so `% size` can still be negative.

**Use instead:** `Math.floorMod(index, size)` with `size>0`.

### 16.4. Real arrays need additional checks

If `size = array.length`, the array must be non-empty. `Math.floorMod` cannot create elements for an empty array.

In concurrent code, **a valid index does not imply thread-safe access**. Shared ring buffers require proper synchronization or concurrent structures.

## 17. Application 2 — grouping negative numbers into buckets

Suppose you want to partition the integer line into intervals of width 10:

~~~text
Bucket -2: -20 ... -11
Bucket -1: -10 ... -1
Bucket  0:   0 ...  9
Bucket  1:  10 ... 19
~~~

Bucket formulas:

~~~java
int bucket = Math.floorDiv(value, 10);
int position = Math.floorMod(value, 10);
~~~

For `value=-1`:

~~~text
bucket = -1
position = 9

-1 = (-1) * 10 + 9
~~~

Whereas `/` and `%` produce:

~~~text
-1 / 10 = 0
-1 % 10 = -1
~~~

Putting `value=-1` into bucket `0` merges it with `0..9`, breaking uniform width-10 boundaries starting at multiples of 10.

### 17.1. Bucket table

| `value` | `floorDiv(value,10)` | `floorMod(value,10)` |
|---:|---:|---:|
| `-21` | `-3` | `9` |
| `-20` | `-2` | `0` |
| `-11` | `-2` | `9` |
| `-10` | `-1` | `0` |
| `-1` | `-1` | `9` |
| `0` | `0` | `0` |
| `9` | `0` | `9` |
| `10` | `1` | `0` |
| `21` | `2` | `1` |

**Compute buckets with `floorDiv` whenever bucket boundaries align with multiples of `width`**, especially when values can be negative.

### 17.2. Do not confuse "negative bucket ID" with array indexing

A **bucket** ID can reasonably be negative when labeling intervals on the number line. The **position** inside the bucket is always non-negative for positive `width`. If bucket IDs must index into an array, offset or map them separately as required.

## 18. 1D bucket demo

Save as **`SignedBucketDemo.java`**:

~~~java
public class SignedBucketDemo {
    public static void main(String[] args) {
        int width = 10;
        int[] values = {
                -21, -20, -11, -10,
                -1, 0, 9, 10, 21
        };

        for (int value : values) {
            int bucket = Math.floorDiv(value, width);
            int position = Math.floorMod(value, width);

            System.out.println(
                    value + " -> bucket=" + bucket
                    + ",offset=" + position);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 SignedBucketDemo.java
java SignedBucketDemo
~~~

**Stdout:**

~~~text
-21 -> bucket=-3,offset=9
-20 -> bucket=-2,offset=0
-11 -> bucket=-2,offset=9
-10 -> bucket=-1,offset=0
-1 -> bucket=-1,offset=9
0 -> bucket=0,offset=0
9 -> bucket=0,offset=9
10 -> bucket=1,offset=0
21 -> bucket=2,offset=1
~~~

**Explanation:** Every value splits cleanly into a **bucket** and a **non-negative offset** inside that bucket, using the same positive `width`.

### 18.1. Watch out for overflow when computing bucket start

To compute a bucket's starting value:

~~~java
long bucketStart =
        (long) bucket * width;
~~~

If `bucket` and `width` are `int`, casting to `long` before multiplying avoids `int` multiplication overflow. If original inputs cover the full `long` range with huge widths, the product can exceed `long`; guard for overflow or use `BigInteger` if needed.

## 19. Application 3 — negative milliseconds and the Unix epoch

A real-world problem: milliseconds from the Unix epoch (`1970-01-01T00:00:00Z`) are **negative** for timestamps before 1970.

Suppose:

~~~text
epochMillis = -1
millisPerHour = 3_600_000
~~~

Using ordinary division:

~~~text
-1 / 3_600_000 = 0
-1 % 3_600_000 = -1
~~~

That places the final millisecond **before** the epoch into hour bucket `0`, skewing time-series grouping.

With `floorDiv`/`floorMod`:

~~~text
Math.floorDiv(-1, 3_600_000) = -1
Math.floorMod(-1, 3_600_000) = 3_599_999
~~~

So `-1ms` belongs in **hour bucket -1**, at offset **3,599,999ms** within that bucket.

### 19.1. Standalone demo

Save as **`EpochBucketDemo.java`**:

~~~java
public class EpochBucketDemo {
    private static final long MILLIS_PER_HOUR =
            3_600_000L;

    public static void main(String[] args) {
        long[] timestamps = {
                -3_600_001L,
                -3_600_000L,
                -1L,
                0L,
                1L,
                3_600_001L
        };

        for (long epochMillis : timestamps) {
            long hourIndex = Math.floorDiv(
                    epochMillis, MILLIS_PER_HOUR);

            long withinHour = Math.floorMod(
                    epochMillis, MILLIS_PER_HOUR);

            System.out.println(
                    "t=" + epochMillis
                    + ",hour=" + hourIndex
                    + ",offset=" + withinHour);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 EpochBucketDemo.java
java EpochBucketDemo
~~~

**Stdout:**

~~~text
t=-3600001,hour=-2,offset=3599999
t=-3600000,hour=-1,offset=0
t=-1,hour=-1,offset=3599999
t=0,hour=0,offset=0
t=1,hour=0,offset=1
t=3600001,hour=1,offset=1
~~~

**Explanation:**

- `-3_600_001` ms lies in bucket `-2`, at the very last millisecond of that bucket.
- `-3_600_000` ms sits right at the start of bucket `-1`.
- `-1` ms sits at the end of bucket `-1`.
- `0` ms starts bucket `0`.
- `3_600_001` ms lies in bucket `1`, offset `1`.

### 19.2. Do not use this for arbitrary local civil time

This example only partitions **epoch milliseconds into exact 3,600,000ms UTC/timestamp hours**. It does **not** compute "local civil hours in a local timezone" in general, because **DST**, timezone offsets, and calendars follow separate rules.

When real local date/time is needed, use **`java.time`** (`Instant`, `ZoneId`, `ZonedDateTime`, `LocalDate`, `LocalTime`...) with proper timezone rules.

**`floorDiv`/`floorMod` are arithmetic tools**, not a replacement for the date-time API.

## 20. Application 4 — non-negative modulo in sharding and hash partitioning

An application with `N` partitions (`N > 0`) can assign an integer key to a partition:

~~~java
int partition = Math.floorMod(hash, partitionCount);
~~~

Even when `hash < 0`, the method returns an index in `0..partitionCount-1`.

### 20.1. Why not `Math.abs(hash) % N`?

`Integer.MIN_VALUE` is the case where `Math.abs` fails to return a positive number due to overflow. Whenever a hash function spans the full `int` range, `Math.abs` risks negative indices.

### 20.2. Range-safe method pattern

~~~java
static int partitionOf(int hash, int partitionCount) {
    if (partitionCount <= 0) {
        throw new IllegalArgumentException(
                "partitionCount must be positive");
    }

    return Math.floorMod(hash, partitionCount);
}
~~~

This is an illustrative Java snippet.

**A valid index does not guarantee a sound sharding strategy.** You still must evaluate hash distribution, key stability when `partitionCount` changes, key ownership, cross-node coordination, and security. `Math.floorMod` merely constrains the remainder to the right range.

### 20.3. Do not confuse hash partitioning with cryptography

Java's `hashCode()` is not a cryptographic hash. If routing untrusted inputs or defending against hash-flooding DoS attacks, pick an appropriate hash function and architecture. `floorMod` adds neither collision resistance nor uniform distribution.

## 21. Application 5 — repeating cycles, weekdays, and rotating states

Suppose we represent "position in a 7-day cycle", where day 0 is the epoch and negative indices represent days prior:

~~~java
int position = Math.floorMod(dayOffset, 7);
~~~

Examples:

~~~text
dayOffset -8 -> position 6
dayOffset -7 -> position 0
dayOffset -1 -> position 6
dayOffset  0 -> position 0
dayOffset  8 -> position 1
~~~

To count complete cycles too:

~~~java
int cycle = Math.floorDiv(dayOffset, 7);
int position = Math.floorMod(dayOffset, 7);
~~~

Both satisfy:

~~~text
dayOffset = cycle * 7 + position
~~~

**Do not label these numbers Monday–Sunday** without first defining the numbering convention, reference epoch, and domain timezone. `floorMod` handles offset arithmetic, while real calendars and weeks have their own conventions.

## 22. How does `Math.floorMod` differ from `BigInteger.mod`?

For numbers larger than `long` or overflow-free exactness, Java provides `BigInteger`.

Two methods behave differently:

~~~java
BigInteger a = BigInteger.valueOf(-7);
BigInteger m = BigInteger.valueOf(3);

a.remainder(m); // -1
a.mod(m);       //  2
~~~

- `BigInteger.remainder(...)` computes remainder matching truncating-toward-zero division.
- `BigInteger.mod(...)` requires a **positive modulus** and returns a non-negative remainder.
- `Math.floorMod(x,y)` accepts **both positive and negative divisors**; when the divisor is negative, the remainder can be negative.

### 22.1. Negative modulus in `BigInteger.mod`

~~~java
BigInteger.valueOf(-7)
        .mod(BigInteger.valueOf(-3));
~~~

Throws **`ArithmeticException`** because the modulus is non-positive, per `BigInteger.mod` contract.

**Never equate `BigInteger.mod` with `Math.floorMod` across all signs of `y`.** They agree when the modulus is positive; their behavior for negative divisors differs.

### 22.2. `BigInteger` demo

Save as **`BigIntegerModuloDemo.java`**:

~~~java
import java.math.BigInteger;

public class BigIntegerModuloDemo {
    public static void main(String[] args) {
        BigInteger x = BigInteger.valueOf(-7);
        BigInteger positive = BigInteger.valueOf(3);
        BigInteger negative = BigInteger.valueOf(-3);

        System.out.println("remainder="
                + x.remainder(positive));
        System.out.println("mod=" + x.mod(positive));

        try {
            x.mod(negative);
        } catch (ArithmeticException ex) {
            System.out.println("negativeModulusRejected=true");
        }

        BigInteger tooLargeForInt =
                BigInteger.valueOf(Integer.MIN_VALUE).negate();

        System.out.println("positiveQuotient="
                + tooLargeForInt);
    }
}
~~~

~~~bash
javac -encoding UTF-8 BigIntegerModuloDemo.java
java BigIntegerModuloDemo
~~~

**Stdout:**

~~~text
remainder=-1
mod=2
negativeModulusRejected=true
positiveQuotient=2147483648
~~~

**Explanation:** The mathematical result of `Integer.MIN_VALUE/-1` is `2147483648`, which does not fit in `int` yet fits easily in `BigInteger`.

### 22.3. When is `BigInteger` needed?

- Inputs exceed `long`.
- You must avoid integer overflow in division, multiplication, or boundary checks.
- Exact arithmetic is needed for results exceeding primitive types.
- Positive modulo per `BigInteger.mod` contract is required.

**Do not blindly use `BigInteger` for small array indices**, as primitive arithmetic is simpler and faster when bounds are controlled.

## 23. Overflow risks when computing the formula manually

The mathematical identity:

~~~text
r = x - floorDiv(x,y) * y
~~~

is a useful mental model. Yet in Java, manually multiplying and subtracting in `int` can overflow intermediate terms even when the final remainder fits.

For example, with `Integer.MIN_VALUE` and `y=3`, the floor quotient multiplied by `3` drops below `Integer.MIN_VALUE` before adding the remainder. Java uses two's-complement wraparound, so writing the formula manually easily causes mistakes if overflow checks are active.

**Call `Math.floorMod(x,y)` directly** instead of hand-writing:

~~~java
int r = x - Math.floorDiv(x, y) * y;
~~~

When verifying the invariant across the full `int` domain in tests, use `long` for reconstruction, **handling the special `MIN_VALUE / -1` unrepresentable-quotient case separately**.

### 23.1. Why can `Math.abs(y)` be wrong?

~~~java
Math.abs(Integer.MIN_VALUE)
Math.abs(Long.MIN_VALUE)
~~~

both retain their negative values because their mathematical magnitudes exceed the positive range. When checking bounds or normalizing negative divisors, **never rely on `Math.abs` while forgetting `MIN_VALUE`**.

### 23.2. Exact multiples still yield remainder 0

Regardless of operand signs (with non-zero divisor), exact multiples satisfy:

~~~text
x % y == 0
Math.floorMod(x, y) == 0
~~~

This holds even in the special `MIN_VALUE/-1` case, despite quotient overflow in the primitive type.

## 24. Property-testing arithmetic invariants with loops

Testing only `-7,3` is not enough. Cover:

- Both positive.
- Negative dividend, positive divisor.
- Positive dividend, negative divisor.
- Both negative.
- Zero dividend, non-zero divisor.
- Exact and inexact division.
- `Integer.MIN_VALUE`/`Integer.MAX_VALUE`.
- Division by 0.
- `Integer.MIN_VALUE / -1` handled separately in the mathematical check.

For normal values:

~~~text
q = Math.floorDiv(x, y)
r = Math.floorMod(x, y)

x == q * y + r
~~~

and:

~~~text
y > 0  => 0 <= r < y
y < 0  => y < r <= 0
~~~

### 24.1. Property test demo across representative sign combinations

Save as **`FloorDivisionPropertyTest.java`**:

~~~java
public class FloorDivisionPropertyTest {
    private static void assertPair(int x, int y) {
        int q = Math.floorDiv(x, y);
        int r = Math.floorMod(x, y);

        if (x == Integer.MIN_VALUE && y == -1) {
            if (q != Integer.MIN_VALUE || r != 0) {
                throw new AssertionError("MIN/-1 behavior");
            }
            return;
        }

        // Use long to avoid overflow when reconstructing q*y.
        long reconstructed = (long) q * y + r;

        if (reconstructed != x) {
            throw new AssertionError(
                    "identity: " + x + "," + y);
        }

        boolean validRange = y > 0
                ? r >= 0 && r < y
                : r > y && r <= 0;

        if (!validRange) {
            throw new AssertionError(
                    "remainder range: " + x + "," + y);
        }
    }

    public static void main(String[] args) {
        int[] values = {
                Integer.MIN_VALUE,
                -100, -10, -7, -1,
                0, 1, 7, 10, 100,
                Integer.MAX_VALUE
        };

        int[] divisors = {
                Integer.MIN_VALUE,
                -9, -3, -1,
                1, 3, 9,
                Integer.MAX_VALUE
        };

        int checked = 0;

        for (int x : values) {
            for (int y : divisors) {
                assertPair(x, y);
                checked++;
            }
        }

        System.out.println("checked=" + checked);
        System.out.println("allPassed=true");
    }
}
~~~

~~~bash
javac -encoding UTF-8 FloorDivisionPropertyTest.java
java FloorDivisionPropertyTest
~~~

**Stdout:**

~~~text
checked=88
allPassed=true
~~~

**Explanation:**

1. `11` dividends × `8` non-zero divisors = `88` pairs.
2. `q` and `r` come from `floorDiv`/`floorMod`.
3. `long` reconstructs `(long)q*y+r` without overflowing across `int` pairs.
4. `Integer.MIN_VALUE,-1` is checked separately because its mathematical quotient does not fit in `int`.
5. Remainder bounds are checked directly against the sign of **`y`**, without `Math.abs(y)`.
6. If any invariant fails, `AssertionError` is thrown and `allPassed=true` is not printed.

**Why avoid Java's `assert` keyword casually?** `assert` is disabled by default unless `-ea` is passed; this program throws `AssertionError` directly so checks always execute.

### 24.2. Do not assume formulas hold in unbounded arithmetic when primitives overflow

When primitives overflow, separate mathematical definitions from actual Java runtime rules. For example, `MIN_VALUE/-1` is a special case; `BigInteger` yields the exact quotient beyond `int`/`long`. Test boundaries explicitly rather than applying one real-arithmetic formula everywhere.

## 25. Comparison with `Math.ceilDiv` (Java 18+)

Alongside `floorDiv`, modern Java includes `Math.ceilDiv(...)` since **Java 18** for quotients rounded **toward positive infinity**, paired with `Math.ceilMod(...)`.

Examples:

~~~text
floorDiv( 7, 3) = 2
ceilDiv( 7, 3)  = 3

floorDiv(-7, 3) = -3
ceilDiv(-7, 3)  = -2
~~~

**Do not confuse floor with ceil**. When computing "minimum pages/batches to hold `N` positive items", ceiling division is often needed rather than `floorDiv`.

**`ceilDiv`/`ceilMod` do not exist in Java 17**. On Java 17, do not paste `Math.ceilDiv` into source files. This lesson focuses on `floorDiv`/`floorMod`, both available since Java 8 and recommended wherever floor semantics apply.

## 26. Choosing the right tool for the problem

| Problem | Typical right tool |
|---|---|
| Integer division truncating toward 0 | `x / y` |
| Remainder matching dividend sign | `x % y` |
| Grouping into possibly negative buckets aligned on positive multiples | `Math.floorDiv(x, width)` |
| Mapping possibly negative `x` into `0..n-1` (`n>0`) | `Math.floorMod(x, n)` |
| Bucketing negative pre-epoch milliseconds into fixed intervals | `Math.floorDiv` + `Math.floorMod` |
| Circular/ring buffer index | `Math.floorMod(index, size)` with `size>0` |
| Partitioning potentially negative hashes | `Math.floorMod(hash, partitionCount)` |
| Detecting `MIN_VALUE/-1` overflow | `Math.floorDivExact` on Java 18+ |
| Exact quotients exceeding `long` | `BigInteger` |
| Non-negative `BigInteger` modulo | `BigInteger.mod` with positive modulus |
| Local date/time in real timezones | `java.time` with `ZoneId` |
| Division rounding toward positive infinity | `Math.ceilDiv` on Java 18+ or version-compatible algorithm |

**No single method fits every case.** Identify **rounding mode**, **remainder sign**, **divisor domain**, and **overflow policy** upfront.

## 27. Common pitfalls

### Pitfall 1 — Thinking Java `/` rounds down for negative numbers

`-7/3` is `-2`, not `-3`. `/` on `int`/`long` truncates toward 0.

### Pitfall 2 — Thinking `%` is always non-negative

`-7%3` is `-1`. When non-negative remainders are needed for positive divisors, use `floorMod`.

### Pitfall 3 — Using `%` as an array index when `x` can be negative

`-1 % 7 = -1`, invalid for arrays. `Math.floorMod(-1,7)=6`.

### Pitfall 4 — Using `Math.abs(x) % n` to fix negative indices

Semantically wrong: `-1` becomes `1` instead of `n-1`, and `MIN_VALUE` overflows `abs`.

### Pitfall 5 — Thinking `floorMod` always returns a positive number

If **`y` is negative**, non-zero remainders from `floorMod` are also negative.

### Pitfall 6 — Passing negative `size` or `partitionCount`

For indexing, **`size` must be `>0`**, not merely non-zero.

### Pitfall 7 — Forgetting division by 0

`floorDiv(x,0)` and `floorMod(x,0)` both throw `ArithmeticException`.

### Pitfall 8 — Thinking `floorDiv(MIN_VALUE,-1)` throws on overflow

It **returns `MIN_VALUE`** per API contract. Use `floorDivExact` (Java 18+) or check the boundary explicitly when failure is required.

### Pitfall 9 — Using `floorDivExact` in a Java 17 project without checking version

`floorDivExact` arrived in Java 18; Java 17 target compilation lacks this method.

### Pitfall 10 — Using `Math.floor(double)` to replace `floorDiv(long,long)`

`double` cannot represent every `long` accurately. Integer results can drift near boundaries.

### Pitfall 11 — Confusing `floorDiv` with `ceilDiv`

`floor` rounds toward `-∞`, `ceil` toward `+∞`. `ceilDiv` is Java 18+ and serves a different purpose.

### Pitfall 12 — Manually computing `floorMod` via `int` multiplication/subtraction when overflow is possible

The algebraic identity is valid conceptually, yet manual intermediate code with bad casts can fail. Use the standard method.

### Pitfall 13 — Checking remainder bounds with `Math.abs(Integer.MIN_VALUE)`

`Math.abs(MIN_VALUE)` overflows. Check directly against the sign of `y`.

### Pitfall 14 — Confusing Java's `%` with Python-style modulo

Languages differ in remainder rules. Never port negative-indexing logic from another language blindly without verifying semantics.

### Pitfall 15 — Equating `Math.floorMod` with `BigInteger.mod` for negative divisors

`BigInteger.mod` requires a positive modulus; `Math.floorMod` accepts negative `y`.

### Pitfall 16 — Bucketing negative `epochMillis` with `/`

`-1/3600000` equals `0`, placing pre-epoch timestamps into bucket `0` instead of `-1`. Use `floorDiv`.

### Pitfall 17 — Using `floorDiv` to compute local calendar days across DST

Local days in timezones are not always 24 hours; use `java.time` and `ZoneId`.

### Pitfall 18 — Indexing via modulo without verifying the array is non-empty

`Math.floorMod(x,0)` still throws; validate `size > 0`.

### Pitfall 19 — Thinking modulo hashing guarantees uniform distribution or security

`floorMod` only normalizes numeric range; it neither fixes weak hashes nor balances partitions by itself.

### Pitfall 20 — Mixing `int` and `long` without knowing the overloads

`Math.floorMod(long,int)` returns `int` on Java 9+; `floorMod(long,long)` returns `long`. Choose types and check JDK versions carefully.

### Pitfall 21 — Testing positive inputs only

Differences between `/` and `floorDiv` disappear; test opposite signs, exact multiples, 0, and `MIN_VALUE/-1`.

### Pitfall 22 — Reading `floorDiv*y+floorMod` as unbounded math during overflow

Account for primitive wraparound and the `MIN_VALUE/-1` exception; in `BigInteger`, the exact quotient exceeds `int`/`long`.

### Pitfall 23 — Validating invalid inputs using `%` alone

`x % n` yields a negative value when `x` is negative without a type error, yet negative indices remain invalid.

### Pitfall 24 — Failing to document `width` units

Time buckets might use seconds, milliseconds, or microseconds. Mixing units produces wrong results even when `floorDiv`/`floorMod` are right.

## 28. Production checklist

- [ ] Checked whether **negative numbers** can occur in either dividend or divisor.
- [ ] Identified the required **rounding rule**: truncation vs. floor.
- [ ] Identified the required **remainder sign**.
- [ ] For indexing, ensured divisor/size is strictly **positive**.
- [ ] Added validation for `y != 0` or `size > 0` where appropriate.
- [ ] Aware that `MIN_VALUE/-1` overflows in ordinary `floorDiv`.
- [ ] When overflow detection is required, chose `floorDivExact` (Java 18+) or explicit boundary checks on Java 17.
- [ ] Selected `int/int`, `long/long`, or `long/int` overloads matching both types and JDK version.
- [ ] Avoided `Math.abs` to normalize arbitrary integers without checking `MIN_VALUE`.
- [ ] Avoided casting `long` to `double` to compute exact floor quotients.
- [ ] When using negative moduli, accounted for negative `floorMod` remainders.
- [ ] Tested `(-,+)`, `(+,-)`, `(-,-)`, `0`, exact multiples, and inexact cases.
- [ ] When using negative buckets, distinguished possibly negative bucket labels from non-negative intra-bucket offsets.
- [ ] For negative timestamps, distinguished fixed-duration UTC buckets from civil timezones.
- [ ] For hash partitioning, addressed hash quality, stability, and resizing separately.
- [ ] For `BigInteger`, distinguished truncating `remainder` from positive-modulus `mod`.
- [ ] When reconstructing `q*y+r`, used a wider type or `BigInteger` when overflow is possible.
- [ ] Verified that all APIs used exist in the target JDK.
- [ ] Avoided assuming divide-by-zero exception messages are fixed strings.
- [ ] Documented measurement units and divisor meaning in code review.

## 29. Self-practice exercises

### Exercise 1 — Four sign pairs

Compute `/`, `%`, `Math.floorDiv`, and `Math.floorMod` for `(11,4)`, `(-11,4)`, `(11,-4)`, `(-11,-4)`. Verify each pair with `x = q*y + r`.

### Exercise 2 — 5-element ring

Write `normalize(int index)` mapping every integer into `0..4` via `Math.floorMod(index,5)`. Test `-1`, `-5`, `-6`, and `Integer.MIN_VALUE`.

### Exercise 3 — Width-10 buckets

Define width-10 buckets along the number line. Which bucket and offset do `-1`, `-10`, `-11`, `0`, and `10` belong to?

### Exercise 4 — Negative divisor

For `x=7` and `y=-3`, explain why `%` returns `1` while `floorMod` returns `-2`. Why shouldn't `floorMod` with `size=-3` index an array?

### Exercise 5 — Exact division

If `x=-18,y=6`, compute quotient and remainder under both modes. Why do they match?

### Exercise 6 — Timestamp `-1ms`

Evaluate `Math.floorDiv(-1L, 3_600_000L)` and `Math.floorMod(-1L, 3_600_000L)`. Explain the hour bucket and offset.

### Exercise 7 — `MIN_VALUE` boundary

Predict `Math.floorDiv(Integer.MIN_VALUE,-1)` and `Math.floorMod(Integer.MIN_VALUE,-1)`. Why does `floorDivExact` throw since Java 18+?

### Exercise 8 — `long` precision

Compare `Math.floorDiv(Long.MAX_VALUE,2)` against `(long)Math.floor((double)Long.MAX_VALUE/2)`. Explain the discrepancy.

### Exercise 9 — `BigInteger`

Compute `BigInteger.valueOf(-7).remainder(BigInteger.valueOf(3))` and `.mod(...)`. How does `mod` behave if the modulus is `-3`?

### Exercise 10 — Property tests

Write a test sweeping `x` from `-100` to `100` and `y` from `-20` to `20` (skipping `y=0`). Verify `q*y+r==x` in `long` and remainder bounds per sign of `y`.

### Exercise 11 — Hash partitioning

With `partitionCount=5`, compute partitions for hashes `-10,-6,-1,0,1,6`. Why is `Math.abs(hash)%5` not equivalent?

### Exercise 12 — API versions

Classify which methods compile on Java 8, 17, and 18: `floorDiv(int,int)`, `floorMod(long,long)`, `floorMod(long,int)`, `floorDivExact(int,int)`, `ceilDiv(int,int)`.

## 30. Short quiz and answers

**1. What is `-7 / 3` in Java `int`?** — `-2`, because it truncates toward 0.

**2. `Math.floorDiv(-7,3)`?** — `-3`.

**3. `-7 % 3`?** — `-1`.

**4. `Math.floorMod(-7,3)`?** — `2`.

**5. `Math.floorDiv(7,-3)`?** — `-3`.

**6. `Math.floorMod(7,-3)`?** — `-2`.

**7. `Math.floorDiv(-7,-3)`?** — `2`.

**8. `Math.floorMod(-7,-3)`?** — `-1`.

**9. When do `/` and `floorDiv` differ?** — When the operands have opposite signs and division is inexact, aside from the separate overflow exception.

**10. When do `%` and `floorMod` differ?** — When the remainder is non-zero and the operands have opposite signs.

**11. Whose sign does `%` carry?** — The **dividend `x`** (when non-zero).

**12. Whose sign does `floorMod` carry?** — The **divisor `y`** (when non-zero).

**13. What range does `floorMod` return when `y>0`?** — `0 <= r < y`.

**14. What range does `floorMod` return when `y<0`?** — `y < r <= 0`.

**15. Is `floorMod` always non-negative?** — No; that is guaranteed only when `y` is positive.

**16. `Math.floorMod(-1,7)`?** — `6`.

**17. `Math.floorDiv(-1,7)`?** — `-1`.

**18. `Math.floorMod(-8,7)`?** — `6`.

**19. Can `y=0` be used?** — No; throws `ArithmeticException`.

**20. `floorMod(x,-1)`?** — `0` for all `x`.

**21. `floorDiv(Integer.MIN_VALUE,-1)`?** — `Integer.MIN_VALUE` due to special overflow.

**22. `floorDivExact(Integer.MIN_VALUE,-1)`?** — Throws `ArithmeticException` on Java 18+.

**23. Is `Math.abs(Integer.MIN_VALUE)` positive?** — No; it remains negative due to overflow.

**24. Which APIs have existed since Java 8?** — `Math.floorDiv(int,int)`, `Math.floorMod(int,int)`, and the `(long,long)` overloads.

**25. Which Java version added `Math.floorMod(long,int)`?** — Java 9, returning `int`.

**26. Which Java version added `Math.floorDivExact`?** — Java 18.

**27. Should you cast `long` to `double` to compute exact floor quotients?** — No, precision loss can occur.

**28. Does `BigInteger.mod` accept a negative modulus?** — No, it requires a positive modulus.

**29. Which hour bucket does 1ms before the Unix epoch belong to?** — `-1`, offset `3599999`ms in the fixed-hour example.

**30. Does `Math.floorMod` handle timezones/DST automatically?** — No; it performs integer arithmetic only.

## 31. Summary

**`Math.floorDiv` and `Math.floorMod` are Java 8 APIs that remain essential today, especially whenever integers can be negative.** They prevent a common class of bugs where `/` and `%` do not match floor semantics.

Key principles:

1. **`/` truncates toward 0**, while `Math.floorDiv` rounds toward **negative infinity**.
2. **`%` carries the dividend's sign**, while `Math.floorMod` carries the **divisor's sign** (or 0).
3. When **`y > 0`**, `Math.floorMod(x,y)` always stays in `0..y-1`, ideal for circular indexing and partitioning.
4. When **`y < 0`**, floor remainders can be negative; never use them as array indices.
5. Together, `floorDiv`/`floorMod` cleanly split any value into **bucket** and **offset**, even for negatives.
6. **Division by 0** throws `ArithmeticException`; validate divisors per business rules.
7. **`MIN_VALUE / -1`** is a special overflow boundary: ordinary `floorDiv` returns `MIN_VALUE`; Java 18+ `floorDivExact` detects and throws.
8. **Never use `Math.abs(x)%n`** instead of `floorMod(x,n)`; it fails both semantically and at `MIN_VALUE`.
9. **Never use `Math.floor` on `double` instead of `long` integer division**, as precision loss can alter results.
10. Use **`java.time`** for real civil dates/timezones; use `floorDiv`/`floorMod` for fixed-duration buckets.
11. With `BigInteger`, distinguish truncating **`remainder`** from positive-modulus **`mod`**.
12. Unit tests must include negative dividends, negative divisors, zero, exact multiples, `MIN_VALUE`, and overflow cases.

### Maintained official documentation

- [Oracle Java SE 26 — Math: `floorDiv`, `floorMod`, `floorDivExact`, `ceilDiv`, and overloads](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html)
- [Oracle Java SE 26 — StrictMath: specification of floor division/modulo](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/StrictMath.html)
- [Oracle Java SE 26 — BigInteger: `divide`, `remainder`, and `mod`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html)
- [Oracle Java SE 26 — Integer: `MIN_VALUE`/`MAX_VALUE`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Integer.html)
- [Oracle Java SE 26 — Long: `MIN_VALUE`/`MAX_VALUE`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Long.html)
- [Oracle Java SE 26 — Instant: Unix epoch and timestamps](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/Instant.html)
- [Oracle Java SE 26 — ZonedDateTime and timezone rules](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/time/ZonedDateTime.html)
- [Java Language Specification, §15.17.2 and §15.17.3 — integer division and remainder](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.17)
