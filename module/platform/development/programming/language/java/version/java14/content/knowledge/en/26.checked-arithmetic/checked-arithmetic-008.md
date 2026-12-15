# Boundary Testing and Avoiding Overflow Before Calling Checked Arithmetic Methods

## 1. Core problem

In Java, addition, subtraction, and multiplication on `int` and `long` integers **do not automatically throw an exception on overflow**. Values are computed using fixed-width binary arithmetic and can *wrap around*. Thus, an apparently simple calculation can silently produce corrupted numbers.

`Math.addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, `negateExact`, `absExact`, and `toIntExact` can detect overflow **within the scope of the operation they themselves perform**, or during conversion from `long` to `int`.

**However:** if an addition or multiplication already happened **before the argument was passed to the checking method**, that method only sees the **already overflowed value**. It cannot recover the original mathematical value.

```java
int a = 50_000;
int b = 50_000;

long wrong = (long) (a * b);         // -1_794_967_296: int already overflowed
long right = (long) a * b;           //  2_500_000_000: widened BEFORE multiplying
long checked = Math.multiplyExact((long) a, b); // 2_500_000_000
```

`wrong`, `right`, and `checked` are all `long`, yet only the last two expressions calculate accurately because multiplication runs in the `long` domain. `Math.multiplyExact(a,b)` with **two `int` operands** throws `ArithmeticException` because 2.5 billion lies outside the `int` range.

**Lesson objectives:** design calculations that **do not overflow prior to method calls**, test values **right next to boundaries**, build tests with an **independent oracle** such as `BigInteger`, detect intermediate overflows even when the final result fits the type, and apply these practices to memory sizes, indices, offsets, counters, and totals.

**Version context:** this topic belongs to the Java 14 module, though most `Math.*Exact` methods have existed since Java 8, `Math.multiplyFull(int,int)` since Java 9, and `Math.absExact` is available in Java 17+. All of this knowledge **still applies in modern Java**. The standalone code below is verified with `javac --release 17`, without using APIs newer than Java 17 in runnable programs.

## 2. Understanding `int` and `long` limits accurately

| Type | Bits | Minimum value | Maximum value |
| --- | ---: | ---: | ---: |
| `int` | 32 | -2,147,483,648 | 2,147,483,647 |
| `long` | 64 | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

In code:

```java
int min = Integer.MIN_VALUE;
int max = Integer.MAX_VALUE;
long minLong = Long.MIN_VALUE;
long maxLong = Long.MAX_VALUE;
```

Scenarios that need testing are not just `MAX + 1`, but also:

- `MIN - 1` and `MAX - (-1)` for subtraction.
- `MIN * (-1)` and `MAX * 2` for multiplication.
- `-MIN` and `Math.abs(MIN)` for negation/absolute value.
- `MAX++` and `MIN--` for increment/decrement.
- `MIN / -1`: integer division **can overflow even with a non-zero divisor**.
- `(a + b) / 2`, `n * (n + 1) / 2`, `row * width + col`: intermediate operations overflowing before division, casting, or checking.
- `offset + length`: can wrap negative and bypass unsafe range checks.
- `long` overflow when computing byte offsets, timestamp deltas, large quantities, or money stored in integer units.

Per the Java Language Specification (JLS), `int`/`long` arithmetic follows wraparound rules and does not automatically signal overflow exceptions. A wrapped calculation **does not fix itself** simply by being assigned to a wider type afterward.

Example:

```java
int x = Integer.MAX_VALUE;
int wrapped = x + 1;            // Integer.MIN_VALUE
long stillWrong = x + 1;        // Overflows in int, THEN widens
long correct = (long) x + 1;    // 2_147_483_648
```

Do not confuse integer overflow with division by zero: `x / 0` throws `ArithmeticException`, whereas `Integer.MIN_VALUE / -1` produces a wrapped result without ordinary division throwing.

## 3. Core rule: expressions are evaluated **before** the method call

Java evaluates argument expressions **before** the method receives them. Look closely:

```java
int a = 50_000;
int b = 50_000;

// WRONG: int multiplication occurs before Math.toIntExact.
int broken = Math.toIntExact(a * b);

// RIGHT: one operand is long before multiplication.
int checkedNarrowing = Math.toIntExact((long) a * b);
```

**Step-by-step execution:**

1. In `Math.toIntExact(a * b)`, operands `a` and `b` are both `int`; multiplication produces an `int` that overflows to `-1_794_967_296`.
2. Because `Math.toIntExact` takes `long`, the JVM widens that **already wrong `int` value** to `long`.
3. That negative number still fits in `int`, so `toIntExact` **does not throw**.
4. In `Math.toIntExact((long) a * b)`, `(long)a` casts **before** multiplying, producing the accurate `2_500_000_000L`; `toIntExact` then throws `ArithmeticException` because it cannot narrow to `int`.

**Therefore, `toIntExact` only checks the `long → int` conversion, not calculations performed elsewhere.**

Comparison table:

| Expression | Multiplication type | Result/behavior |
| --- | --- | --- |
| `a * b` | `int` | Silent overflow |
| `(long)(a * b)` | `int` first, then cast | Still wrong |
| `1L * a * b` | `long` from the first multiplication | Correct for example; still watch for `long` overflow |
| `(long)a * b` | `long` | Correct for example |
| `Math.multiplyExact(a,b)` | `int` | Throws if outside `int` range |
| `Math.multiplyExact((long)a,b)` | `long` | Returns exact if within `long` range |
| `Math.toIntExact((long)a*b)` | `long`, then checks narrowing | Throws if result outside `int` range |
| `Math.toIntExact((long)(a*b))` | Overflowed `int` | **Fails to detect** the error that already occurred |

### 3.1. Casting after the operation is too late

A frequent mistake when fixing code:

```java
long total = (long) (count * unitSize);
```

If both inputs are `int`, `count * unitSize` is still `int`. Better:

```java
long total = (long) count * unitSize;
```

For values that could genuinely overflow `long`, use:

```java
long total = Math.multiplyExact((long) count, unitSize);
```

The target variable type of `total` does not force the right-hand calculation to run in `long`; **numeric promotion of the operands at the operator itself** decides.

### 3.2. Never pass **an already corrupted expression** to `*Exact`

```java
// WRONG: the first argument contains an unchecked int addition.
int corrupted = Math.addExact(a + b, -1);

// RIGHT: every addition/subtraction step is checked.
int safe = Math.subtractExact(Math.addExact(a, b), 1);
```

This is an **illustrative snippet**; `a`/`b` must be existing `int` variables. In multi-step formulas, **any unchecked step can corrupt the data before reaching the final exact method**.

Another valid approach if the calculation needs a wider type is:

```java
long sum = Math.addExact((long) a, b);
long result = Math.subtractExact(sum, 1L);
```

When `int` is truly required afterward, call `Math.toIntExact(result)` **after computing accurately**.

### 3.3. Binary numeric promotion and operator associativity

Per JLS 5.6, for `+`, `-`, `*`, if both operands are `int`, the operation executes in `int`; if at least one operand is `long`, the other is promoted to `long` prior to the operation.

```java
int x = 50_000, y = 50_000;

long wrong = x * y * 1L; // x * y already overflowed BEFORE multiplying by 1L
long right = 1L * x * y; // first operand is long from the very first operation
```

Because `*` associates left-to-right, placing `1L` **at the end** does not rescue the first multiplication. However, placing `1L` first also **does not** check `long` overflow; use `Math.multiplyExact(long,long)` if `long` range may be insufficient.

Furthermore, bit-shift operators like `<<` do not use binary numeric promotion from the right-hand operand: `1 << 31` is still a negative `int`, while `1L << 31` is a positive `long`. When computing sizes, never use unchecked shifts assuming the result is guaranteed positive/valid.

## 4. Appropriate exact tools in modern Java

| Method | Common signatures | When `ArithmeticException` is thrown |
| --- | --- | --- |
| `Math.addExact` | `int,int`; `long,long` | Sum exceeds result range |
| `Math.subtractExact` | `int,int`; `long,long` | Difference exceeds result range |
| `Math.multiplyExact` | `int,int`; `long,long`; `long,int` | Product exceeds result range |
| `Math.incrementExact` | `int` or `long` | Incrementing by 1 exceeds `MAX_VALUE` |
| `Math.decrementExact` | `int` or `long` | Decrementing by 1 falls below `MIN_VALUE` |
| `Math.negateExact` | `int` or `long` | Negating `MIN_VALUE` |
| `Math.absExact` | `int` or `long` | Absolute value of `MIN_VALUE` unrepresentable |
| `Math.toIntExact` | `long` → `int` | Argument outside `int` range |
| `Math.multiplyFull` | `int,int` → `long` | **Never throws because the product of two `int`s always fits in `long`** |
| `BigInteger.*` + `intValueExact()/longValueExact()` | Arbitrary-precision integers | Only fails when narrowing result to too small a target type |

`Math.*Exact` methods only handle overflow of the specified operation. They do not validate array lengths, negative quantities, unparsed input, file syntax, access permissions, or business limits smaller than `Integer.MAX_VALUE`.

### 4.1. `Math.multiplyFull(int,int)` is the right choice for the product of two `int`s

```java
int a = 50_000;
int b = 50_000;

long product = Math.multiplyFull(a, b); // 2_500_000_000
```

`multiplyFull` returns the exact **`long` product** of two `int` integers, unlike `Math.multiplyExact(int,int)` which rejects results outside `int`. It is not an arbitrary-overflow-free multiplier for **two `long`s**. If results can exceed `long`, use `BigInteger` or redesign the calculation.

### 4.2. `Math.abs(Integer.MIN_VALUE)` is a dangerous edge case

```java
int value = Integer.MIN_VALUE;
int wrong = Math.abs(value); // Still negative: Integer.MIN_VALUE

// Java 17+: throws ArithmeticException instead of returning a negative number.
int checked = Math.absExact(value);
```

This is an **illustrative snippet**; `absExact` throws and must be handled at an appropriate boundary. `-Integer.MIN_VALUE` also wraps back to `Integer.MIN_VALUE`; `Math.negateExact` checks it properly instead.

### 4.3. Division `MIN_VALUE / -1` and Java 17

`Integer.MIN_VALUE / -1` or `Long.MIN_VALUE / -1` is a special case: **the mathematical result does not fit the numeric range**, yet Java's `/` operator returns `MIN_VALUE` per integer arithmetic rules without reporting overflow.

On Java 17, you can check this case before dividing:

```java
static int safeDivide(int a, int b) {
    if (b == 0) {
        throw new ArithmeticException("division by zero");
    }
    if (a == Integer.MIN_VALUE && b == -1) {
        throw new ArithmeticException("division overflow");
    }
    return a / b;
}
```

This method can be placed in a class. **Java 18+** provides `Math.divideExact` and `Math.floorDivExact` to catch this overflow case, but **do not use them in programs compiled with `--release 17`** because they are not part of the Java 17 API. This is a **compatibility distinction**, not a recommendation for obsolete APIs.

## 5. Runnable program: seeing pre-call overflow and dangerous bounds clearly

**File `CheckedArithmeticDemo.java` — Java 17+:**

```java
public class CheckedArithmeticDemo {
    static void expectOverflow(String label, Runnable operation) {
        try {
            operation.run();
            System.out.println(label + "=MISSED");
        } catch (ArithmeticException ex) {
            System.out.println(label + "=OVERFLOW");
        }
    }

    static int safeDivide(int a, int b) {
        if (b == 0) {
            throw new ArithmeticException("division by zero");
        }
        if (a == Integer.MIN_VALUE && b == -1) {
            throw new ArithmeticException("division overflow");
        }
        return a / b;
    }

    public static void main(String[] args) {
        int a = 50_000;
        int b = 50_000;

        System.out.println("plainIntProduct=" + (a * b));
        System.out.println("lateWidening=" + ((long) (a * b)));
        System.out.println("earlyWidening=" + ((long) a * b));

        expectOverflow("multiplyExactInt",
                () -> Math.multiplyExact(a, b));
        System.out.println("multiplyExactLong=" +
                Math.multiplyExact((long) a, b));
        System.out.println("multiplyFull=" + Math.multiplyFull(a, b));

        expectOverflow("toIntExactAfterWiden",
                () -> Math.toIntExact((long) a * b));
        System.out.println("toIntExactAfterOverflow=" +
                Math.toIntExact((long) (a * b)));

        expectOverflow("addExact",
                () -> Math.addExact(Integer.MAX_VALUE, 1));
        expectOverflow("subtractExact",
                () -> Math.subtractExact(Integer.MIN_VALUE, 1));
        expectOverflow("negateExact",
                () -> Math.negateExact(Integer.MIN_VALUE));
        expectOverflow("incrementExact",
                () -> Math.incrementExact(Integer.MAX_VALUE));
        expectOverflow("decrementExact",
                () -> Math.decrementExact(Integer.MIN_VALUE));
        expectOverflow("absExact",
                () -> Math.absExact(Integer.MIN_VALUE));

        int n = 65_535;
        System.out.println("triangleWrong=" + (n * (n + 1) / 2));
        System.out.println("triangleCorrect=" + ((long) n * (n + 1) / 2));
        expectOverflow("triangleExactIntermediate",
                () -> Math.multiplyExact(n, Math.addExact(n, 1)));
        System.out.println("triangleNextLong=" +
                ((long) (n + 1) * (n + 2) / 2));
        expectOverflow("triangleNextToIntExact",
                () -> Math.toIntExact((long) (n + 1) * (n + 2) / 2));

        int low = 2_000_000_000;
        int high = 2_100_000_000;
        System.out.println("midpointWrong=" + ((low + high) / 2));
        System.out.println("midpointSafe=" +
                (low + (high - low) / 2));

        System.out.println("divideMinByMinusOnePlain=" +
                (Integer.MIN_VALUE / -1));
        expectOverflow("divideMinByMinusOneChecked",
                () -> safeDivide(Integer.MIN_VALUE, -1));
        System.out.println("safeDivideNormal=" + safeDivide(10, 3));

        System.out.println("absMinPlain=" + Math.abs(Integer.MIN_VALUE));
        System.out.println("longOverflowWrap=" + (Long.MAX_VALUE + 1L));
        expectOverflow("longAddExact",
                () -> Math.addExact(Long.MAX_VALUE, 1L));
    }
}
```

Run command:

```bash
javac --release 17 -encoding UTF-8 CheckedArithmeticDemo.java
java CheckedArithmeticDemo
```

**Exact stdout verified on JDK 24 targeting Java 17:**

```text
plainIntProduct=-1794967296
lateWidening=-1794967296
earlyWidening=2500000000
multiplyExactInt=OVERFLOW
multiplyExactLong=2500000000
multiplyFull=2500000000
toIntExactAfterWiden=OVERFLOW
toIntExactAfterOverflow=-1794967296
addExact=OVERFLOW
subtractExact=OVERFLOW
negateExact=OVERFLOW
incrementExact=OVERFLOW
decrementExact=OVERFLOW
absExact=OVERFLOW
triangleWrong=-32768
triangleCorrect=2147450880
triangleExactIntermediate=OVERFLOW
triangleNextLong=2147516416
triangleNextToIntExact=OVERFLOW
midpointWrong=-97483648
midpointSafe=2050000000
divideMinByMinusOnePlain=-2147483648
divideMinByMinusOneChecked=OVERFLOW
safeDivideNormal=3
absMinPlain=-2147483648
longOverflowWrap=-9223372036854775808
longAddExact=OVERFLOW
```

Explanation of key findings:

1. `50_000 * 50_000` equals **2,500,000,000** mathematically, exceeding `Integer.MAX_VALUE`. In `int`, the result wraps to `-1_794_967_296`.
2. `(long)(a*b)` has no way to recover `2_500_000_000` because overflow already occurred.
3. `Math.multiplyExact(a,b)` throws properly because the target is `int`; `Math.multiplyExact((long)a,b)` returns the exact `long` result.
4. `Math.multiplyFull(a,b)` computes the exact `long` product of two `int`s.
5. `toIntExactAfterOverflow` does not report an error: proof that **calling a checked conversion too late cannot fix an intermediate overflow**.
6. `Integer.MAX_VALUE+1`, `Integer.MIN_VALUE-1`, negation/absolute value of `MIN_VALUE`, and increments/decrements across bounds are all caught by their respective methods.
7. The triangular formula `n*(n+1)/2` can **overflow in the numerator even when the final result fits in `int`**.
8. Midpoint computation via `(low+high)/2` overflows, whereas the safe formula for the given non-negative range returns the exact answer.
9. Dividing `MIN_VALUE/-1` with `/` wraps around, so overflow checking requires explicit handling on Java 17.
10. `Long.MAX_VALUE+1L` also wraps to `Long.MIN_VALUE`. Use `Math.addExact(long,long)` when an exact result or exception is required.

**There is no `--release 17` compiler flag that turns ordinary `+`/`*` operators into checked arithmetic.** `--release` configures the language/API/bytecode target; you must choose **safe expressions or methods**.

## 6. Intermediate overflow even when the final result fits the type

A subtler bug than "final value exceeds `int`" is **an intermediate step exceeding `int` while the final answer fits**. Because the final answer is valid, end-only checks miss the defect.

### 6.1. Triangular number formula

For `n = 65_535`:

\[
T(n) = \frac{n(n+1)}{2}
     = \frac{65\,535\times65\,536}{2}
     = 2\,147\,450\,880
\]

The answer **2,147,450,880** fits in `int`, yet the numerator `65_535 * 65_536 = 4_294_901_760` exceeds `Integer.MAX_VALUE`.

```java
int n = 65_535;

int broken = n * (n + 1) / 2; // -32_768: wrong
long exact = (long) n * (n + 1) / 2; // 2_147_450_880
int checked = Math.toIntExact(exact); // valid since final answer fits int
```

**Note:** for an `int` `n` near `MAX_VALUE`, even `n + 1` risks overflowing before use. A careful calculation widens **before the addition step as well**:

```java
static long triangular(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    long next = Math.addExact(n, 1L);
    long numerator = Math.multiplyExact(n, next);
    return numerator / 2L;
}
```

However, for very large `long` values of `n`, **the `long` numerator can overflow even though half of it fits in `long`**. In that case, **reduce before multiplying**, for non-negative `n`:

```java
static long triangularWithoutIntermediateOverflow(long n) {
    if (n < 0) {
        throw new IllegalArgumentException("n must be nonnegative");
    }
    long next = Math.addExact(n, 1L);
    long left = n;
    long right = next;
    if ((left & 1L) == 0L) {
        left /= 2L;
    } else {
        right /= 2L;
    }
    return Math.multiplyExact(left, right);
}
```

This divides the even factor by 2 **before multiplying**, then uses `multiplyExact` to verify the final result fits in `long`. This is an example of **reworking the algorithm to avoid oversized intermediates**, not just widening to another type.

For `n` so huge that `n+1` does not fit in `long`, the method still throws in `addExact`, though the mathematical value of `T(n)` definitely exceeds `long` in those cases anyway. If the problem requires results beyond 64 bits, switch to `BigInteger`.

### 6.2. Computing midpoints

`(low + high) / 2` can overflow in the addition. If `0 <= low <= high` and `high - low` is known to fit in `int`, use:

```java
int mid = low + (high - low) / 2;
```

In the example `low=2_000_000_000`, `high=2_100_000_000`, the answer is `2_050_000_000`, while the broken formula returns `-97_483_648`.

**Limitation of `low + (high-low)/2`:** if values can span from `Integer.MIN_VALUE` to `Integer.MAX_VALUE`, `high-low` **can also** overflow `int`. For arbitrary `int` inputs, add in `long`:

```java
int mid = Math.toIntExact(((long) low + high) / 2L);
```

This uses **truncation toward 0** per Java integer division. If an algorithm requires floor rounding for negative numbers too, use `Math.floorDiv((long) low + high, 2L)` followed by `Math.toIntExact`. Never alter formulas for negative inputs without defining the rounding policy.

### 6.3. Multi-step expressions must be checked at each step

Suppose total size is:

\[
\text{bytes} = \text{recordCount} \times \text{recordSize} + \text{headerSize}
\]

Safe pattern:

```java
long payloadBytes = Math.multiplyExact(recordCount, recordSize);
long totalBytes = Math.addExact(payloadBytes, headerSize);
```

In this snippet, the variables are pre-validated `long`s. If all three are `int`s and the result may exceed `int`, widen at least one operand to `long` **before the first multiplication**. If the design mandates `int`, call `Math.toIntExact(totalBytes)` **only after** every step has been computed accurately.

## 7. Boundary checks and avoiding overflow inside range conditions

Overflow bugs do not only appear when computing totals; they also create **bounds-check vulnerabilities**. For example, logic reading a data slice:

```java
// WRONG: offset + length can overflow to a negative number.
boolean accepted = offset + length <= total;
```

When `offset = Integer.MAX_VALUE-5`, `length=10`, and `total=100`, the sum wraps to a negative number, making `<=100` evaluate to **true**, even though the requested slice lies far beyond the buffer.

How to check without adding numbers that can overflow:

```java
static boolean validSlice(int offset, int length, int total) {
    return offset >= 0 && length >= 0 && total >= 0
            && offset <= total && length <= total - offset;
}
```

Because Java uses **short-circuit `&&`**, `total - offset` is evaluated **only after** verifying `offset <= total` and both are non-negative; hence the difference lies in `[0,total]` and cannot overflow for valid `int`s.

**Do not mechanically rewrite to `length <= total - offset` while dropping the guards**: if `offset` is negative or greater than `total`, the subtraction or range semantics can break. Validate **every quantity and the order of checks**.

### 7.1. Computing matrix/buffer sizes

Common code:

```java
int bytes = rows * columns; // Wrong if product exceeds int.
```

When element count serves as a Java array size, it must be non-negative and fit in `int`. Example:

```java
static int checkedElements(int rows, int columns) {
    if (rows < 0 || columns < 0) {
        throw new IllegalArgumentException("negative dimension");
    }
    long elements = Math.multiplyExact((long) rows, (long) columns);
    return Math.toIntExact(elements);
}
```

This checks **representation bounds**; it does not guarantee the JVM actually has enough RAM or can allocate an array near `Integer.MAX_VALUE` elements. Real arrays also face implementation limits, heap space, GC, and `OutOfMemoryError`.

### 7.2. Computing byte offsets

A common layout has `row`, `stride`, and `column`:

```java
static long checkedOffset(long row, long stride, long column) {
    if (row < 0 || stride < 0 || column < 0 || column >= stride) {
        throw new IllegalArgumentException("invalid coordinates");
    }
    long base = Math.multiplyExact(row, stride);
    return Math.addExact(base, column);
}
```

Validate non-negative coordinates and `column < stride` **before** multiplying/adding. `Math.multiplyExact` and `Math.addExact` ensure no `long` overflow. However, the method does not verify `row < rowCount` or that the offset actually lies inside the file—the application must check **total row count and file size** per its contract.

**Note:** client-supplied values must also be checked against business limits, not only JVM limits. For instance, a request for 2 billion bytes might theoretically fit in `int` yet exceed application quotas.

## 8. Runnable program: testing slices, sizes, and offsets

**File `SafeBoundsDemo.java` — Java 17+:**

```java
public class SafeBoundsDemo {
    static boolean validSlice(int offset, int length, int total) {
        return offset >= 0 && length >= 0 && total >= 0
                && offset <= total && length <= total - offset;
    }

    static int checkedElements(int rows, int columns) {
        if (rows < 0 || columns < 0) {
            throw new IllegalArgumentException("negative dimension");
        }
        long elements = Math.multiplyExact((long) rows, (long) columns);
        return Math.toIntExact(elements);
    }

    static long checkedOffset(long row, long stride, long column) {
        if (row < 0 || stride < 0 || column < 0 || column >= stride) {
            throw new IllegalArgumentException("invalid coordinates");
        }
        long base = Math.multiplyExact(row, stride);
        return Math.addExact(base, column);
    }

    public static void main(String[] args) {
        int offset = Integer.MAX_VALUE - 5;
        int length = 10;
        int total = 100;

        System.out.println("naiveRangeResult=" + (offset + length <= total));
        System.out.println("safeRangeResult=" + validSlice(offset, length, total));
        System.out.println("validRangeResult=" + validSlice(20, 5, 100));
        System.out.println("checkedElementCount=" +
                checkedElements(40_000, 50_000));

        try {
            checkedElements(60_000, 40_000);
            System.out.println("oversizeElementCount=MISSED");
        } catch (ArithmeticException ex) {
            System.out.println("oversizeElementCount=OVERFLOW");
        }

        System.out.println("checkedByteOffset=" +
                checkedOffset(4_000_000_000L, 8L, 7L));

        try {
            checkedOffset(Long.MAX_VALUE, 2L, 1L);
            System.out.println("offsetOverflow=MISSED");
        } catch (ArithmeticException ex) {
            System.out.println("offsetOverflow=OVERFLOW");
        }
    }
}
```

Compile/run:

```bash
javac --release 17 -encoding UTF-8 SafeBoundsDemo.java
java SafeBoundsDemo
```

**Verified stdout:**

```text
naiveRangeResult=true
safeRangeResult=false
validRangeResult=true
checkedElementCount=2000000000
oversizeElementCount=OVERFLOW
checkedByteOffset=32000000007
offsetOverflow=OVERFLOW
```

Analysis:

- `naiveRangeResult=true` is a **validation bug** because `offset + length` overflowed.
- `safeRangeResult=false` rejects the invalid range.
- `validRangeResult=true` handles the valid case.
- `checkedElements(40_000,50_000)` returns `2_000_000_000`, which still fits in `int`.
- `checkedElements(60_000,40_000)` has product `2_400_000_000L`: the `long` product is exact, and `toIntExact` throws when narrowing to `int`.
- `checkedOffset(4_000_000_000L,8L,7L)` yields offset `32_000_000_007L`.
- `checkedOffset(Long.MAX_VALUE,2L,1L)` throws at `multiplyExact` before `addExact` executes.

**Scope limitation of the test:** the program does not allocate a 2-billion-element array or write a file at offset 32 billion. It only tests the **calculations and guards**, without needing huge RAM/disk resources to verify.

## 9. Systematic boundary test design, not just one oversized value

Testing `Integer.MAX_VALUE + 1` is necessary but **insufficient**. Choose test data to cover both **arithmetic boundaries** and **business contract boundaries**.

### 9.1. Suggested boundary input list

**For `int`:**

```text
Integer.MIN_VALUE
Integer.MIN_VALUE + 1
-65536
-46341
-1
0
1
2
46340
46341
65535
Integer.MAX_VALUE - 1
Integer.MAX_VALUE
```

Why these special values are useful:

- **`MIN`/`MAX` and neighbors:** catch edge crossings, negation, and increment/decrement.
- **`-1`, `0`, `1`:** sign boundaries, identity elements, division by zero.
- **`46340` and `46341`:** `46340^2` still fits in `int`, while `46341^2` exceeds the limit.
- **`65535` and `65536`:** values exposing overflow in triangular formulas and 16-bit/32-bit representations.
- **Negative values:** ensure subtraction and signed multiplication are tested in both directions.

**For `long`:** `Long.MIN_VALUE`, `MIN+1`, `-1`, `0`, `1`, `2`, `MAX-1`, `Long.MAX_VALUE`. Add domain-specific boundary neighbors, such as values near byte-offset or time-unit limits.

### 9.2. Matrix of operations to test

| Operation | Boundary-adjacent valid cases | Cases that must report overflow |
| --- | --- | --- |
| `addExact(int,int)` | `MAX + 0`, `MIN + 0` | `MAX + 1`, `MIN + (-1)` |
| `subtractExact(int,int)` | `MIN - 0`, `MAX - 0` | `MIN - 1`, `MAX - (-1)` |
| `multiplyExact(int,int)` | `46340 * 46340` | `46341 * 46341`, `MIN * -1` |
| `negateExact(int)` | `-MAX` | `-MIN` |
| `absExact(int)` | `abs(-MAX)` | `abs(MIN)` |
| `incrementExact(int)` | `MAX-1` incremented by 1 | `MAX` incremented by 1 |
| `decrementExact(int)` | `MIN+1` decremented by 1 | `MIN` decremented by 1 |
| `toIntExact(long)` | `(long)MAX` | `(long)MAX+1`, `(long)MIN-1` |
| `safeDivide(int,int)` | `MIN / 1`, `10 / -2` | `MIN / -1`, divisor `0` |
| `validSlice` | `offset=total,length=0` | negative offset, negative length, oversized offset or wrapping sum |
| `checkedElements` | product fitting `int` | product larger than `int`, negative dimensions |

For `multiplyExact`, check both signs: `(-46341)*46341` falls below `Integer.MIN_VALUE`, whereas `(-46340)*46340` stays in range if within the negative bound. For `long`, include `Long.MAX_VALUE*2` and `Long.MIN_VALUE*(-1)`.

### 9.3. Off-by-one is an essential part of boundary testing

Conditions like `n <= max` typically break right at `max+1`. Include at least:

- `max-1`, `max`, `max+1` when the type can hold them.
- `min-1`, `min`, `min+1` when the input can be represented in a wider type.
- `length=0`, `length=1`, `length=remaining`, `length=remaining+1` in slices.
- `row=0`, `row=height-1`, `row=height` for row indices.
- `column=0`, `column=stride-1`, `column=stride`.
- `n=65535`, `n=65536` for formulas involving multiplication/subtraction.

If `max` is already `Integer.MAX_VALUE`, **do not write `max + 1` in `int` to construct a test input** because you will overflow **right inside the test fixture**. Construct it in `long`: `((long) Integer.MAX_VALUE) + 1L`.

### 9.4. Test fixtures must not overflow

Wrong:

```java
long expected = 50_000 * 50_000; // expected is already wrong!
```

Right:

```java
long expected = 50_000L * 50_000;
```

Even better, use a `BigInteger.valueOf(50_000).multiply(...)` oracle built from **original operands**, never `BigInteger.valueOf(a*b)` from an already overflowed result.

## 10. Independent oracle using `BigInteger` and property-style tests

Comparing `Math.*Exact` against a similar `int` expression is **checking a bug with two ways of making the same bug**. Use `BigInteger` as a **reference oracle**, because its addition, subtraction, and multiplication are not limited to 32/64 bits (though machine resources remain finite).

Testing rules:

1. Generate `int` operands `x` and `y`.
2. Compute the mathematical result using `BigInteger.valueOf(x)` and `BigInteger.valueOf(y)`.
3. If the oracle lies in `[Integer.MIN_VALUE, Integer.MAX_VALUE]`, the exact method must return **the exact same value**.
4. If the oracle lies outside that interval, the exact method must throw **`ArithmeticException`**.
5. Do not match exception message strings: that is not an error-message contract to rely upon.
6. Repeat with `long` and `Long.MIN_VALUE/Long.MAX_VALUE` bounds.
7. Combine an intentional **edge matrix** with **seeded random inputs**. Random testing does not replace known corner cases.

### 10.1. Complete test program without JUnit

**File `CheckedArithmeticTableTest.java` — Java 17+:**

```java
import java.math.BigInteger;
import java.util.Random;
import java.util.function.IntBinaryOperator;
import java.util.function.LongBinaryOperator;

public class CheckedArithmeticTableTest {
    static final BigInteger INT_MIN = BigInteger.valueOf(Integer.MIN_VALUE);
    static final BigInteger INT_MAX = BigInteger.valueOf(Integer.MAX_VALUE);
    static final BigInteger LONG_MIN = BigInteger.valueOf(Long.MIN_VALUE);
    static final BigInteger LONG_MAX = BigInteger.valueOf(Long.MAX_VALUE);
    static int intCases;
    static int longCases;

    static void checkInt(int x, int y, String name) {
        BigInteger a = BigInteger.valueOf(x);
        BigInteger b = BigInteger.valueOf(y);
        BigInteger oracle;
        IntBinaryOperator checked;
        switch (name) {
            case "add" -> {
                oracle = a.add(b);
                checked = Math::addExact;
            }
            case "subtract" -> {
                oracle = a.subtract(b);
                checked = Math::subtractExact;
            }
            case "multiply" -> {
                oracle = a.multiply(b);
                checked = Math::multiplyExact;
            }
            default -> throw new AssertionError("unknown operation");
        }

        boolean fits = oracle.compareTo(INT_MIN) >= 0
                && oracle.compareTo(INT_MAX) <= 0;
        try {
            int actual = checked.applyAsInt(x, y);
            if (!fits || actual != oracle.intValueExact()) {
                throw new AssertionError(name + " " + x + ", " + y);
            }
        } catch (ArithmeticException ex) {
            if (fits) {
                throw new AssertionError("unexpected overflow: " + name, ex);
            }
        }
        intCases++;
    }

    static void checkLong(long x, long y, String name) {
        BigInteger a = BigInteger.valueOf(x);
        BigInteger b = BigInteger.valueOf(y);
        BigInteger oracle;
        LongBinaryOperator checked;
        switch (name) {
            case "add" -> {
                oracle = a.add(b);
                checked = Math::addExact;
            }
            case "subtract" -> {
                oracle = a.subtract(b);
                checked = Math::subtractExact;
            }
            case "multiply" -> {
                oracle = a.multiply(b);
                checked = Math::multiplyExact;
            }
            default -> throw new AssertionError("unknown operation");
        }

        boolean fits = oracle.compareTo(LONG_MIN) >= 0
                && oracle.compareTo(LONG_MAX) <= 0;
        try {
            long actual = checked.applyAsLong(x, y);
            if (!fits || actual != oracle.longValueExact()) {
                throw new AssertionError(name + " " + x + ", " + y);
            }
        } catch (ArithmeticException ex) {
            if (fits) {
                throw new AssertionError("unexpected overflow: " + name, ex);
            }
        }
        longCases++;
    }

    public static void main(String[] args) {
        int[] boundaries = {
                Integer.MIN_VALUE, Integer.MIN_VALUE + 1, -65_536,
                -46_341, -1, 0, 1, 2, 46_340, 46_341, 65_535,
                Integer.MAX_VALUE - 1, Integer.MAX_VALUE
        };

        for (int x : boundaries) {
            for (int y : boundaries) {
                checkInt(x, y, "add");
                checkInt(x, y, "subtract");
                checkInt(x, y, "multiply");
            }
        }

        Random random = new Random(20261107L);
        for (int i = 0; i < 3_000; i++) {
            int x = random.nextInt();
            int y = random.nextInt();
            checkInt(x, y, "add");
            checkInt(x, y, "subtract");
            checkInt(x, y, "multiply");
        }

        long[] longBoundaries = {
                Long.MIN_VALUE, Long.MIN_VALUE + 1, -1L, 0L, 1L, 2L,
                Long.MAX_VALUE - 1, Long.MAX_VALUE
        };
        for (long x : longBoundaries) {
            for (long y : longBoundaries) {
                checkLong(x, y, "add");
                checkLong(x, y, "subtract");
                checkLong(x, y, "multiply");
            }
        }

        System.out.println("checkedIntCases=" + intCases);
        System.out.println("checkedLongCases=" + longCases);
        System.out.println("allMatchedBigInteger=true");
    }
}
```

Compile/run commands:

```bash
javac --release 17 -encoding UTF-8 CheckedArithmeticTableTest.java
java CheckedArithmeticTableTest
```

**Verified exact stdout:**

```text
checkedIntCases=9507
checkedLongCases=192
allMatchedBigInteger=true
```

Count breakdown:

- 13 `int` boundary values → `13 × 13 × 3 = 507` cases across three operations.
- 3,000 fixed-seed random `int` pairs → `3,000 × 3 = 9,000` cases.
- Total `507 + 9,000 = 9,507`.
- Eight `long` boundary values → `8 × 8 × 3 = 192`.
- Not a single case disagreed with the `BigInteger` oracle.

**What this test suite actually proves:** across the chosen values, the exact methods return accurate results when in range and throw when out of range. It **does not** prove that your own complex business formula cannot overflow at another step, because the test only exercises individual exact calls. Business tests must still exercise **the full real calculation pipeline**, not just isolated `Math` calls.

### 10.2. Property-based tests and metamorphic properties

With JUnit 5 (Jupiter) or a modern property-based testing library, you can adapt the same oracle into parameterized or randomized tests without changing the math logic. Properties worth checking:

- If the oracle fits in range, `Math.addExact(x,y)` == oracle; otherwise, `ArithmeticException` must occur.
- `Math.addExact(x,0) == x` for all `x`.
- `Math.multiplyExact(x,1) == x`; `multiplyExact(x,0) == 0`.
- `Math.negateExact(Math.negateExact(x)) == x` **whenever `x != MIN_VALUE`**.
- `Math.toIntExact((long)x) == x` for every `int x`.
- Index calculations must reject `row<0`, `col<0`, or out-of-bounds dimensions rather than returning a valid `int` after overflow.
- For `validSlice`, a `true` result must imply `offset>=0`, `length>=0`, and `offset+length <= total` **when summing in `long` to avoid overflowing inside the check itself**.

**Never write property tests using an operation with the same bug as production code.** For example, asserting `actual == (int)(a*b)` is not a valid reference when the oracle needs to catch overflow.

### 10.3. Determinism and reproducing failures

`Random(20261107L)` produces the exact same pseudo-random sequence under the same Java algorithm here. When a case fails:

- Record the `seed`, both operands, the operation, the oracle value, and the actual exception.
- Shrink the input down to simpler boundary values.
- Add that pair as a **fixed regression test**.
- Keep tests independent of thread scheduling or network data.
- For multi-step operations, log inputs and identify the **first step** that fails or overflows.

Do not use `Random` as a security source; it is used here solely for reproducible testing.

## 11. Applying to real application code

### 11.1. Array sizes, network packets, and file lengths

When computing `headerBytes + itemCount * itemBytes`, validate `itemCount` non-negative, `itemBytes` positive, total within quota, and use `Math.multiplyExact`/`Math.addExact` in `long`. Only after getting an accurate total call `toIntExact` if the API requires `int`.

If there is a requirement like "must not exceed 16 MiB," check the **16 MiB business limit** rather than just checking `Integer.MAX_VALUE`. A value can be arithmetically valid yet dangerous for memory resources.

### 11.2. Computing offsets/indices

Do not compute `row * width + col` in `int` when `row` and `width` are large. If the index genuinely must fit in `int`:

```java
long offset = Math.addExact(
        Math.multiplyExact((long) row, width), col);
int index = Math.toIntExact(offset);
```

Afterward, still verify `0 <= row < height` and `0 <= col < width` **per the contract**, and ensure the array/buffer is actually longer than `index`. Exact arithmetic only protects the **arithmetic result**, not the bounds of the accessed object.

### 11.3. Money, unit prices, and quantities

If storing money as **integer cents**, `unitPriceCents * count` must check both units and overflow. One overflow can cause financial discrepancies:

```java
long totalCents = Math.multiplyExact(unitPriceCents, quantity);
```

This is a **snippet** with two pre-validated `long` variables. If fractional cents or decimal calculations are needed per business rules, use `BigDecimal` with an explicit **rounding policy**; never use `double` thinking `Math.multiplyExact` will solve it.

### 11.4. Counters and time values

`counter++` and `counter += delta` do not check overflow. For counters that must not exceed their range:

```java
counter = Math.incrementExact(counter);
counter = Math.addExact(counter, delta);
```

When multiple threads update concurrently, those statements **do not automatically make shared variable updates atomic**; proper concurrency control is required. Even an atomic counter like `AtomicInteger.incrementAndGet` is atomic for concurrency, yet **does not guarantee checked arithmetic overflow** for arithmetic contracts.

For durations/timestamps, do not assume `endNanos - startNanos` is always safe across all ranges; understand clock sources, value spans, rollover semantics, and timing contracts. Never store absolute wall-clock time as `long` nanoseconds where it might overflow.

### 11.5. Where should exceptions be handled?

`ArithmeticException` is a **signal that a calculation is unrepresentable**, not an HTTP status code by itself. If input violates known bounds, validate upfront and return a meaningful business error. If overflow happens in an internal invariant (such as an internal backend byte total), it may be a **bug to monitor**. Never catch broadly and silently turn overflow into 0 or negative values.

A reasonable handling block:

```java
try {
    long bytes = Math.multiplyExact(recordCount, recordSize);
    // Use bytes only if the calculation completes without overflow.
} catch (ArithmeticException ex) {
    // Per contract: reject input or report calculation error.
    // Never use an overflowed value to allocate or pick an offset.
}
```

This is a **snippet**, requiring input variables and appropriate error handling. Catching `ArithmeticException` does not replace input and quota validation, and errors must not be swallowed so code continues with untrustworthy data.

## 12. Common mistakes and fixes

### Mistake 1 — Overflow before `Math.toIntExact`

Wrong: `Math.toIntExact(a*b)` when both are `int`. Right: `Math.toIntExact((long)a*b)` if the product may exceed `int` yet fits in `long`.

### Mistake 2 — Casting after multiplication

Wrong: `(long)(a*b)`. Right: `(long)a*b` or `Math.multiplyExact((long)a,b)`.

### Mistake 3 — Putting `1L` at the end of a multiplication chain

Wrong: `a*b*1L` because `a*b` can overflow first. Right: `1L*a*b` when the product is guaranteed to fit in `long`; if unsure, use exact arithmetic in `long`.

### Mistake 4 — Checking only the last operation in a formula

Wrong: `Math.addExact(a*b,header)`. Right: `Math.addExact(Math.multiplyExact(a,b),header)` if all are `int`, or use `long` from the start and check.

### Mistake 5 — Assuming triangular intermediates fit because the final result fits `int`

Wrong: `n*(n+1)/2` with `n=65535`. Right: widen before computing or divide an even factor by two before multiplying.

### Mistake 6 — Using `(low+high)/2` near MAX

Wrong: the sum can overflow. Right: use a midpoint formula fitting the domain, or add in `long` first.

### Mistake 7 — Using `offset+length<=total` as the sole guard

Wrong: addition can overflow to negative. Right: validate non-negative, `offset<=total`, and `length<=total-offset`.

### Mistake 8 — Forgetting negative `MIN_VALUE`

`Math.abs(MIN_VALUE)` or `-MIN_VALUE` does not yield the expected positive number. Use `Math.absExact`/`Math.negateExact` when the contract requires overflow detection.

### Mistake 9 — Trusting `x / -1` is always safe

`MIN_VALUE / -1` overflows despite a non-zero divisor. Java 17 needs a dedicated guard; Java 18+ provides `Math.divideExact`.

### Mistake 10 — Using `BigInteger.valueOf(a*b)` as an oracle

Wrong: `BigInteger` receives an already wrapped value. Right: `BigInteger.valueOf(a).multiply(BigInteger.valueOf(b))`.

### Mistake 11 — Picking random cases while omitting MAX/MIN

Random generation may never hit `MIN*-1` or `MAX+1`. Right: test a **fixed** boundary matrix, then add seeded random cases.

### Mistake 12 — Constructing `Integer.MAX_VALUE + 1` in `int` inside tests

The test input wraps right before the call. Right: construct using `(long) Integer.MAX_VALUE + 1L` or `BigInteger`.

### Mistake 13 — Value fits `int` yet violates application quota

`2_000_000_000` is a valid `int`, yet such a large array may be unallocatable and exceed quota. Right: validate business limits, RAM/size policies, and real bounds too.

### Mistake 14 — Thinking `Math.multiplyFull` reports `int` overflow via exception

No. It returns the `long` product of two `int`s. If `int` is genuinely required, call `Math.toIntExact(Math.multiplyFull(a,b))`.

### Mistake 15 — Using `Math.pow` with `double` and casting to compute integer totals

`Math.pow` returns `double`, risking precision loss, and type conversion is not checked integer arithmetic. Right: use integer math with `BigInteger` or an appropriate checked algorithm.

### Mistake 16 — Using `++`/`+=` on sensitive indices or counters

These operators do not throw on overflow; `+=` can include implicit narrowing conversions. Right: use exact methods and validate outputs before saving.

### Mistake 17 — Assuming `Math.*Exact` validates domains or buffer lengths

These methods only check arithmetic bounds. Right: combine range/domain validation with exact arithmetic.

### Mistake 18 — Computing expected values with the suspect operation itself

Wrong: `assertEquals(a*b, actual)` when `a*b` can overflow. Right: use a `BigInteger` oracle, or a `long` value computed accurately from original operands.

### Mistake 19 — Treating exception message text as a contract

Do not match `"integer overflow"` or `"long overflow"`. Right: test the `ArithmeticException` type and success/failure semantics.

### Mistake 20 — Testing a few lines and declaring all formulas safe

Testing `Math` does not prove other code avoids intermediate overflow. Right: test **every full business formula**, cast sites, pre-call expressions, and downstream usages.

## 13. Pre-release review and QA checklist

- [ ] Identify required types and mathematical ranges for all intermediate variables.
- [ ] Ensure no `int` multiplication/addition prone to overflow runs before arguments enter `Math.*Exact`.
- [ ] Ensure casts or `1L` appear **before** risky operations, not at the end of an expression.
- [ ] When checking `long`, call `Math.multiplyExact`/`addExact` with matching `long` types.
- [ ] When `int` is needed, call `Math.toIntExact` **after** computing the result accurately.
- [ ] Test `Integer.MIN_VALUE`, `MAX_VALUE`, `Long.MIN_VALUE`, `MAX_VALUE`, and their neighbors.
- [ ] Test operations with `-1`, `0`, `1`, `2`, and sign flips.
- [ ] Test squares just below and above limits, e.g., `46340`/`46341`.
- [ ] Test multi-step formulas prone to **intermediate overflow** even when the final result fits.
- [ ] Test `MIN_VALUE / -1`, negation, and absolute value.
- [ ] Ensure no `(a+b)/2` prone to overflow when indices approach MAX.
- [ ] Ensure `offset/length` guards do not use an overflowing addition before comparing.
- [ ] Validate quantities, sizes, quotas, indices, and access permissions separately from overflow checks.
- [ ] Include an independent `BigInteger` oracle computed from original operands.
- [ ] Combine an edge-case matrix, deterministic tests, and seeded random/property tests.
- [ ] Verify both **accurate values** when in range and **proper exceptions** when out of range.
- [ ] For multi-step calculations, run tests through the real code path, not just isolated `Math` calls.
- [ ] Ensure tests do not compute expected values using an overflow-prone `int`/`long` expression.
- [ ] When targeting Java 17, ensure no APIs newer than Java 17 are called in runnable code.
- [ ] Monitor errors and never use corrupted data for allocations, payments, or offsets.

## 14. Practice exercises

1. Given `a=50_000`, `b=50_000`, predict the results of `a*b`, `(long)(a*b)`, and `(long)a*b`; explain where overflow occurs.
2. Compare `Math.toIntExact(a*b)` and `Math.toIntExact((long)a*b)`. Why does one **not throw** while the other throws?
3. Write `Math.multiplyExact(int,int)` and `Math.multiplyExact(long,long)` for the same two operands. When do their outcomes differ?
4. Test `Math.addExact(MAX,0)`, `Math.addExact(MAX,1)`, and `Math.subtractExact(MIN,1)`.
5. Compare `Math.multiplyExact(46340,46340)` with `Math.multiplyExact(46341,46341)`.
6. Write cases for `Math.negateExact(Integer.MIN_VALUE)` and `Math.absExact(Integer.MIN_VALUE)`, contrasting with `-` and ordinary `Math.abs`.
7. Why does `Integer.MIN_VALUE/-1` need an extra guard in Java 17?
8. For `n=65_535`, accurately compute `n(n+1)/2` and prove the final result fits in `int` while the numerator exceeds `int`.
9. Rewrite `triangular(n)` to divide an even factor by 2 **before `multiplyExact`**.
10. With `low=2_000_000_000` and `high=2_100_000_000`, compare the wrong and right midpoint formulas; then test over `[Integer.MIN_VALUE,Integer.MAX_VALUE]`.
11. Write a `validSlice` that rejects `offset=Integer.MAX_VALUE-5,length=10,total=100`.
12. Compute the element count `rows*columns` in `long`, then narrow to `int` with checking.
13. Write `checkedOffset(row,stride,column)` with validation and `Math.*Exact` at every step that can overflow.
14. Build a `BigInteger` oracle for one overflowing `int` pair and one non-overflowing pair; compare both values and exceptions.
15. Use the set `Integer.MIN/MAX`, `-1`, `0`, `1`, `46340`/`46341`, and seeded random pairs to design tests.
16. Write a test that fails if business code uses `Math.toIntExact((long)(a*b))` instead of `Math.toIntExact((long)a*b)`.
17. Test business-quota logic for a byte total that fits in `int` yet exceeds a 16 MiB limit.
18. Create an overflow case at `Long.MAX_VALUE+1L` and compare it with `Math.addExact(Long.MAX_VALUE,1L)`.
19. Distinguish `Math.multiplyFull(int,int)` from `Math.multiplyExact(int,int)`.
20. When switching to `BigInteger` to avoid overflow, identify when `intValueExact` or `longValueExact` should be called.

**Guided answers:** (1–2) `int` overflow happens before the cast/method; (3) different result ranges; (4–6) boundaries must be tested; (7) `MIN/-1` wraps around; (8) `2_147_450_880` is the answer, numerator does not fit in `int`; (9) divide before multiplying; (10) add in `long` for full range; (11) guard via validated subtraction; (12) `Math.toIntExact` after accurate `long` multiplication; (13) `multiplyExact` then `addExact`; (14–15) oracle and matrix; (16) test must catch misplaced cast; (17) quota differs from type limit; (18) `long` also overflows; (19) one widens the result, one detects `int` overflow; (20) check when forced to return a finite-width type.

## 15. Official and still-applicable documentation

- **Oracle Java SE 17 `Math` API:** `addExact`, `subtractExact`, `multiplyExact`, `multiplyFull`, `toIntExact`, `absExact`, and other still-used overflow-checking methods: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html
- **Oracle Java SE 25 `Math` API:** the same methods in modern JDKs; `divideExact`/`floorDivExact` appeared only in Java 18: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html
- **Java Language Specification SE 25, `5.6 — Numeric Contexts`:** operand promotion determines operation type: https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.6
- **Java Language Specification SE 25, `15.17 — Multiplicative Operators`:** integer arithmetic, overflow, and special division cases: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.17
- **Java Language Specification SE 25, `15.18.2 — Additive Operators`:** results when addition/subtraction overflows: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.18.2
- **Java Language Specification SE 25, `15.12.4.2 — Evaluate Arguments`:** arguments are evaluated before the method call actually executes: https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.2
- **Oracle Java SE 17 `BigInteger` API:** arbitrary-precision integers, `intValueExact()` and `longValueExact()` as an oracle and for safe narrowing: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigInteger.html
- **SEI CERT Java Coding Standard — Numeric Types and Operations:** principles for controlling promotion, overflow, and input validation: https://wiki.sei.cmu.edu/confluence/display/java/Numeric+Types+and+Operations

**Takeaway:** Do not merely pick a method with `Exact` in its name—also **prevent any unchecked computation from running before the method receives its arguments**. If there is a risk of exceeding `int`, widen **before the operation** or use `Math.multiplyFull`/`Math.*Exact` with the right overload. If `long` is also insufficient, compute with `BigInteger` from the **original operands**. Boundary tests must cover `MIN/MAX`, intermediate steps, multi-step formulas, indices/lengths, and exceptions; an independent oracle catches bugs that a flawed expected-value calculation would also suffer from.