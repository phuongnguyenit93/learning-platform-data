# `ArithmeticException` Instead of Wraparound Results in Java Checked Arithmetic

## Learning objectives

When performing operations on `int` or `long` integers, Java **does not automatically throw an exception** if addition, subtraction, multiplication, increment, decrement, or negation exceeds the representable range. The result can **wrap around** to a different positive or negative value. This is valid according to language rules, yet dangerous if the program uses the result as monetary amounts, inventory quantities, array sizes, transaction sequence numbers, or counters.

Java provides **checked arithmetic** methods such as `Math.addExact`, `Math.subtractExact`, `Math.multiplyExact`, `Math.incrementExact`, `Math.decrementExact`, `Math.negateExact`, and `Math.toIntExact`. They **return the exact result when representable in the target type** and **throw `ArithmeticException` when the operation exceeds the integer type's limits**, instead of silently returning a wrapped number.

After this lesson, you will be able to:

1. Explain `int`/`long` limits and why ordinary operators can wrap without throwing errors.
2. Distinguish `Math.*Exact` from `+`, `-`, `*`, `++`, `--`, and `(int)` casts.
3. Accurately identify which calculations throw `ArithmeticException` and which still produce valid results.
4. Use `Math.toIntExact` when narrowing `long` to `int`; avoid causing overflow before widening types.
5. Handle exceptions at business boundaries, avoiding continuing with corrupt data or masking errors with arbitrary defaults.
6. Distinguish **integer overflow** from **division by zero**, **`float`/`double` `Infinity`**, `MIN_VALUE / -1` division, and `BigInteger` arithmetic.
7. Compile and run a complete Java 17+ program with deterministic stdout and boundary cases tested using real exceptions.

**Current scope:** Most `Math.*Exact` methods have existed since Java 8; `Math.absExact` was added in Java 15; Java 14 also added corresponding exact methods in `StrictMath`. All remain supported on modern JDKs. The examples use **JDK 17 or newer**, require no `--enable-preview`, and do not rely on superseded APIs.

## 1. Why do ordinary integer operators not report overflow?

### Limits of the two types

| Java type | Bits | Minimum value | Maximum value |
| --- | ---: | ---: | ---: |
| `int` | 32 | `-2_147_483_648` | `2_147_483_647` |
| `long` | 64 | `-9_223_372_036_854_775_808L` | `9_223_372_036_854_775_807L` |

Java represents these signed integer types using **two's complement**. When the result of addition, subtraction, or multiplication does not fit in the result type, unrepresentable high-order bits are discarded, leaving a result determined by the low-order bits. **There is no `ArithmeticException` for overflow in ordinary `+`, `-`, `*` arithmetic operators.**

Example:

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;
System.out.println(wrapped); // -2147483648
```

This is not mathematical addition `2_147_483_647 + 1 = -2_147_483_648`. The mathematically correct result is `2_147_483_648`, which **does not fit in `int`**; the `+` operator on `int` simply retains the fitting bits and wraps.

Try multiplication:

```java
int a = 50_000;
int b = 50_000;

int wrapped = a * b;
System.out.println(wrapped); // -1794967296
```

The true mathematical product is `2_500_000_000`, exceeding `Integer.MAX_VALUE`. If the wrapped number is used as a quota limit or revenue figure, the error can propagate to later steps.

### Asymmetric negative range

`int` has **one more negative value than positive value**. Consequently, the opposite of `Integer.MIN_VALUE` is `2_147_483_648`, which also does not fit in `int`.

```java
int min = Integer.MIN_VALUE;

System.out.println(-min);          // -2147483648 (wrap)
System.out.println(Math.abs(min)); // -2147483648
```

`Math.abs(int)` **does not throw** for `Integer.MIN_VALUE`. If you need an absolute value guaranteed not to overflow, use `Math.absExact(int)` on JDK 17+.

### It is a language rule, not a JVM bug

The Java Language Specification explicitly defines integer arithmetic to wrap on overflow for those operators. Therefore, the optimizing JIT compiler **must preserve those exact semantics** and cannot change the rule to "sometimes throw an exception."

When business logic requires overflow detection, you must **choose a checked operation** or use a wider data type, rather than expecting the JVM to turn `+` into an overflow check automatically.

## 2. What do exact methods change?

Compare two snippets:

```java
int x = Integer.MAX_VALUE;
int bad = x + 1;               // -2147483648, throws no exception
```

```java
int x = Integer.MAX_VALUE;
int sum = Math.addExact(x, 1); // Throws ArithmeticException
```

`Math.addExact` requires the mathematical result to **fit within the result type**. If it fits, it returns the exact integer; otherwise, it throws `ArithmeticException`, a subclass of `RuntimeException`.

A program **does not need to declare `throws ArithmeticException`** to use exact methods, as it is an unchecked exception. However, you need to define the application policy: is overflow a data error, a domain-limit design flaw, a critical failure that should abort the transaction, or a condition handled by picking a larger type?

A practical comparison:

| Operation | Ordinary form | Checked form | On overflow |
| --- | --- | --- | --- |
| Add | `a + b` | `Math.addExact(a, b)` | Checked throws `ArithmeticException` |
| Subtract | `a - b` | `Math.subtractExact(a, b)` | Checked throws `ArithmeticException` |
| Multiply | `a * b` | `Math.multiplyExact(a, b)` | Checked throws `ArithmeticException` |
| Increment by 1 | `a++`, `++a` | `Math.incrementExact(a)` | Checked throws `ArithmeticException` |
| Decrement by 1 | `a--`, `--a` | `Math.decrementExact(a)` | Checked throws `ArithmeticException` |
| Negate | `-a` | `Math.negateExact(a)` | Checked throws `ArithmeticException` |
| Absolute value | `Math.abs(a)` | `Math.absExact(a)` | Checked throws on `MIN_VALUE` |
| Narrow long → int | `(int) x` | `Math.toIntExact(x)` | Checked throws if `long` does not fit in `int` |

**Do not confuse:** `Math.multiplyExact` has overloads for `int,int` and `long,long` (plus `long,int`). The return type depends on the overload chosen at compile time. `Math.multiplyExact(int,int)` does not "automatically return `long`" to avoid overflow; it **throws if the product does not fit in `int`**.

## 3. Key APIs and boundary examples

### 3.1. Addition: addExact

```java
int answer = Math.addExact(40, 2); // 42

Math.addExact(Integer.MAX_VALUE, 1); // ArithmeticException
Math.addExact(Long.MAX_VALUE, 1L);   // ArithmeticException
```

The two MAX calls are **illustrative snippets intentionally triggering exceptions**; in a real program, let the error propagate or catch it at a responsible boundary instead of continuing as if a result existed.

### 3.2. Subtraction: subtractExact

```java
int balance = Math.subtractExact(50, 8); // 42

Math.subtractExact(Integer.MIN_VALUE, 1);
Math.subtractExact(Long.MIN_VALUE, 1L);
```

When subtracting `1` from MIN, the true result falls outside the negative range of the type and throws `ArithmeticException`. With ordinary `a - b`, the value can wrap up to MAX without warning.

### 3.3. Multiplication: multiplyExact

```java
int small = Math.multiplyExact(7, 6); // 42

Math.multiplyExact(50_000, 50_000);       // int overflow
Math.multiplyExact(Long.MAX_VALUE, 2L);   // long overflow
```

If you want to receive `2_500_000_000` in a `long`, **widen an operand before multiplying**:

```java
int a = 50_000;
int b = 50_000;

long correct = Math.multiplyExact((long) a, b);
// correct == 2_500_000_000L
```

`Math.multiplyExact((long) a, b)` selects the `long`-returning overload. It only throws if the product **does not fit in `long`**.

### 3.4. Exact increment and decrement

```java
int next = Math.incrementExact(41); // 42
int previous = Math.decrementExact(43); // 42

Math.incrementExact(Integer.MAX_VALUE); // exception
Math.decrementExact(Integer.MIN_VALUE); // exception
```

If you need to check a `counter` before updating it, write:

```java
counter = Math.incrementExact(counter);
```

This line is **illustrative code inside a method**, assuming `counter` is a declared `int` variable. Java evaluates the right-hand expression **before** assignment. If `incrementExact` throws, this statement never assigns a wrapped value to `counter`.

Do not overgeneralize this to "all application state remains intact": if preceding statements mutated data or called external services, the exception does not automatically roll back those earlier changes. Handle transactions per business requirements.

### 3.5. Negation: negateExact

```java
int opposite = Math.negateExact(-42); // 42

Math.negateExact(Integer.MIN_VALUE); // ArithmeticException
Math.negateExact(Long.MIN_VALUE);    // ArithmeticException
```

Do not confuse this with `-Integer.MIN_VALUE`: the ordinary operator returns the wrapped value `Integer.MIN_VALUE` itself.

### 3.6. Absolute value: absExact

`Math.absExact(int)` and `Math.absExact(long)` have existed since **Java 15**, so they work when compiling with `--release 17`. These methods throw `ArithmeticException` if the input is the type's MIN value.

```java
int d = Math.absExact(-42); // 42

Math.absExact(Integer.MIN_VALUE); // ArithmeticException
Math.absExact(Long.MIN_VALUE);    // ArithmeticException
```

By contrast, `Math.abs(Integer.MIN_VALUE)` returns the negative MIN value; checking `Math.abs(x) >= 0` is not true for every `int`.

### 3.7. Narrowing values: toIntExact

Casting `long` down to `int` can **drop high-order bits** without checking:

```java
long large = (long) Integer.MAX_VALUE + 1L;
int wrapped = (int) large; // -2147483648
```

Use:

```java
long large = (long) Integer.MAX_VALUE + 1L;
int number = Math.toIntExact(large); // ArithmeticException
```

This differs from overflow in `Math.addExact`: the `long` addition is completely valid, but **the result does not fit in the target `int` type**.

When converting `BigInteger` to primitive types, dedicated methods like `intValueExact()`/`longValueExact()` also check exact representability. Never use `intValue()` hoping the JVM will report overflow; that method can silently lose information when narrowing.

## 4. Complete program running on Java 17 or newer

Create the file **`CheckedArithmeticDemo.java`**. The program intentionally exercises both wrapping and checked operations; each case expected to throw is wrapped in a test helper so stdout does not depend on JVM-specific wording in `ArithmeticException.getMessage()`.

```java
import java.math.BigInteger;

public final class CheckedArithmeticDemo {
    private CheckedArithmeticDemo() {
    }

    private static void expectArithmetic(
            String label, Runnable operation) {
        try {
            operation.run();
            throw new AssertionError(
                    "Expected ArithmeticException: " + label);
        } catch (ArithmeticException expected) {
            System.out.println(label + "=ArithmeticException");
        }
    }

    private static int divideExactOn17(int a, int b) {
        if (b == 0) {
            throw new ArithmeticException("division by zero");
        }
        if (a == Integer.MIN_VALUE && b == -1) {
            throw new ArithmeticException("int division overflow");
        }
        return a / b;
    }

    private static long itemTotalCents(
            long unitPriceCents, int quantity) {
        if (unitPriceCents < 0 || quantity < 0) {
            throw new IllegalArgumentException(
                    "price and quantity must not be negative");
        }
        return Math.multiplyExact(unitPriceCents, (long) quantity);
    }

    public static void main(String[] args) {
        int max = Integer.MAX_VALUE;
        int min = Integer.MIN_VALUE;

        System.out.println("wrapAdd=" + (max + 1));
        System.out.println("wrapMultiply=" + (50_000 * 50_000));
        System.out.println("wrapNegate=" + (-min));
        System.out.println("wrapToInt="
                + (int) ((long) max + 1L));
        System.out.println("wrapDivideMin=" + (min / -1));

        System.out.println("safeAdd=" + Math.addExact(40, 2));
        System.out.println("safeSubtract=" + Math.subtractExact(50, 8));
        System.out.println("safeMultiply=" + Math.multiplyExact(7, 6));
        System.out.println("safeIncrement=" + Math.incrementExact(41));
        System.out.println("safeDecrement=" + Math.decrementExact(43));
        System.out.println("safeNegate=" + Math.negateExact(-42));
        System.out.println("safeAbs=" + Math.absExact(-42));
        System.out.println("safeToInt=" + Math.toIntExact(42L));
        System.out.println("widenBeforeMultiply="
                + Math.multiplyExact((long) 50_000, 50_000));
        System.out.println("itemTotalCents="
                + itemTotalCents(199L, 3));
        System.out.println("bigInteger="
                + BigInteger.valueOf(Long.MAX_VALUE)
                        .add(BigInteger.ONE));

        expectArithmetic("addOverflow",
                () -> Math.addExact(max, 1));
        expectArithmetic("subtractOverflow",
                () -> Math.subtractExact(min, 1));
        expectArithmetic("multiplyOverflow",
                () -> Math.multiplyExact(50_000, 50_000));
        expectArithmetic("incrementOverflow",
                () -> Math.incrementExact(max));
        expectArithmetic("decrementOverflow",
                () -> Math.decrementExact(min));
        expectArithmetic("negateOverflow",
                () -> Math.negateExact(min));
        expectArithmetic("absOverflow",
                () -> Math.absExact(min));
        expectArithmetic("longAddOverflow",
                () -> Math.addExact(Long.MAX_VALUE, 1L));
        expectArithmetic("toIntOverflow",
                () -> Math.toIntExact((long) max + 1L));
        expectArithmetic("divideMinOverflow",
                () -> divideExactOn17(min, -1));
        expectArithmetic("divideZero",
                () -> divideExactOn17(1, 0));
    }
}
```

### Compile and run commands

Open a terminal in the directory containing the source file, using JDK 17+:

```bash
javac --release 17 CheckedArithmeticDemo.java
java CheckedArithmeticDemo
```

**Exact expected stdout:**

```text
wrapAdd=-2147483648
wrapMultiply=-1794967296
wrapNegate=-2147483648
wrapToInt=-2147483648
wrapDivideMin=-2147483648
safeAdd=42
safeSubtract=42
safeMultiply=42
safeIncrement=42
safeDecrement=42
safeNegate=42
safeAbs=42
safeToInt=42
widenBeforeMultiply=2500000000
itemTotalCents=597
bigInteger=9223372036854775808
addOverflow=ArithmeticException
subtractOverflow=ArithmeticException
multiplyOverflow=ArithmeticException
incrementOverflow=ArithmeticException
decrementOverflow=ArithmeticException
negateOverflow=ArithmeticException
absOverflow=ArithmeticException
longAddOverflow=ArithmeticException
toIntOverflow=ArithmeticException
divideMinOverflow=ArithmeticException
divideZero=ArithmeticException
```

The output in this example does not depend on wall-clock time, OS, random numbers, or a specific JDK exception message. Overflow operations have deterministic rules in Java; the program only prints the **exception type**, never comparing `getMessage()` against an unguaranteed string.

### Explaining the line groups

**The `wrap...` group** illustrates five cases where ordinary operators or casts do not report overflow:

- `max + 1` flips from the largest positive integer to `Integer.MIN_VALUE`.
- `50_000 * 50_000` yields negative `-1_794_967_296` instead of the mathematical product `2_500_000_000`.
- `-min` still yields `min` because the corresponding positive integer is unrepresentable.
- `(int) ((long) max + 1L)` drops the data that does not fit in `int` upon narrowing.
- `min / -1` is the special integer division case: division overflows, yet the ordinary operator **returns `min`** without throwing an exception.

**The `safe...` group** shows each `Math.*Exact` returning `42` accurately when the result fits in the type. Both `safeToInt=42` and `widenBeforeMultiply=2500000000` explain the difference between **checked type conversion** and **widening an operand before multiplying**.

**`itemTotalCents`** simulates a line-item total (unit price in cents, quantity). It rejects negative inputs per the business contract and uses `Math.multiplyExact` to reject products exceeding `long`. Do not use `double` for integer-cent monetary calculations.

**`bigInteger`** uses an arbitrary-precision integer type when `long` range is insufficient: `Long.MAX_VALUE + 1` is represented as `9223372036854775808` instead of wrapping or aborting the calculation.

**The `...Overflow` group** confirms exceptions are actually thrown. `expectArithmetic` throws `AssertionError` if an operation expected to overflow **fails to throw**; thus the output cannot falsely report success.

## 5. Division requires special observation

### 5.1. Division by zero already throws ArithmeticException

Even without `Math.*Exact`:

```java
int a = 10;
int zero = 0;
int result = a / zero; // ArithmeticException: / by zero
```

Similarly, dividing a `long` integer by 0 throws `ArithmeticException`. Therefore, **not every `ArithmeticException` is caused by overflow**. This exception type can represent multiple abnormal arithmetic conditions.

### 5.2. Yet MIN_VALUE / -1 does not throw with the ordinary operator

For `int`:

```java
int min = Integer.MIN_VALUE;
int result = min / -1;
// result == Integer.MIN_VALUE; does not throw ArithmeticException.
```

The true mathematical result is `2_147_483_648`, which does not fit in `int`. Java defines this case to return the dividend. `long` has the corresponding case with `Long.MIN_VALUE / -1L`.

When using **Java 17**, you can check directly:

```java
static int divideExactOn17(int a, int b) {
    if (b == 0) {
        throw new ArithmeticException("division by zero");
    }
    if (a == Integer.MIN_VALUE && b == -1) {
        throw new ArithmeticException("int division overflow");
    }
    return a / b;
}
```

This is an **illustrative method inside a class**; the program in Section 4 includes a runnable version.

### 5.3. API on newer JDKs

**`Math.divideExact(int,int)` and `Math.divideExact(long,long)` were added in Java 18**. Therefore:

- On **JDK 18 or newer**, `Math.divideExact(a, b)` can replace manual division checks, throwing `ArithmeticException` when the quotient overflows or the divisor is 0.
- On **JDK 17**, **do not use `Math.divideExact` in code compiled with `--release 17`**, because that API does not yet exist at that release level.
- `Math.floorDiv` and the `/` operator are not overflow-detecting substitutes for `divideExact`.

When implementing division in systems supporting multiple Java versions, verify the JDK baseline before choosing an API.

## 6. Overflow can occur before you cast to long

Common bug:

```java
int price = 50_000;
int quantity = 50_000;

long wrong = price * quantity;
// wrong == -1794967296L, because int multiplication overflowed before assignment.
```

Java determines the result type of `price * quantity` from **the types of the two operands**, not from the destination variable `wrong`. Multiplying two `int`s wraps first and is only then converted to `long`, so casting afterward **cannot recover lost information**.

Correct way:

```java
long correct = (long) price * quantity;
// correct == 2_500_000_000L

long checked = Math.multiplyExact((long) price, quantity);
// checked == 2_500_000_000L; still checks long limits.
```

**However, widening to `long` is not an infinite shield.** If the product exceeds `Long.MAX_VALUE`, ordinary `long` multiplication can also wrap, whereas `Math.multiplyExact(long,long)` throws `ArithmeticException`.

### An operation that already wrapped before calling exact still goes undetected

Bad example:

```java
int a = Integer.MAX_VALUE;
int b = 1;

int alreadyWrong = a + b; // wraps to Integer.MIN_VALUE
int result = Math.addExact(alreadyWrong, 0);
// Does not throw: this is a valid addition of an ALREADY WRONG number with 0.
```

Correct way:

```java
int result = Math.addExact(a, b); // Throws right at the overflowing step.
```

Rule: **every intermediate step that can overflow must be checked before corrupted data enters the next step**. `Math.*Exact` cannot look back at history to tell that an operand was miscomputed earlier.

## 7. Handling ArithmeticException at business boundaries

### Propagate out instead of using wrapped values

Suppose an application computes a shopping cart total from price/quantity lines using `long` cents:

```java
long totalCents = 0L;

for (OrderLine line : lines) {
    long subtotal = Math.multiplyExact(
            line.unitPriceCents(), (long) line.quantity());
    totalCents = Math.addExact(totalCents, subtotal);
}
```

This is **illustrative code**, assuming `OrderLine` has those two accessors and `lines` has already passed input validation. In a real application, also check for negative unit price/quantity, business limits, price-override permissions, and currency policies.

If the total exceeds `long` limits, the program throws `ArithmeticException` instead of updating the total to a negative or invalid small number.

**Separate two responsibilities:**

- **Computation layer:** throws `ArithmeticException` when arithmetic cannot be represented accurately.
- **Business/API layer:** decides how to report the error to the caller, such as "amount exceeds supported range," rejecting the transaction, or asking to adjust the input.

Do not catch and continue with `0`, `Integer.MAX_VALUE`, or another fabricated value if the contract does not permit that behavior.

### Keeping state consistent

A statement like:

```java
currentBalance = Math.addExact(currentBalance, delta);
```

does not assign a new value to the variable when `addExact` throws. However, if you already saved records, debited funds, emitted events, or written to a database earlier, **`ArithmeticException` does not automatically roll back** prior side effects.

In multi-step workflows, compute **all required results into local variables**, verify commit eligibility, and then apply updates in a transaction where appropriate.

Simplified example:

```java
long newSubtotal = Math.multiplyExact(price, quantity);
long newTotal = Math.addExact(currentTotal, newSubtotal);
// Commit result only after both steps succeed.
currentTotal = newTotal;
```

This snippet assumes `price`, `quantity`, and `currentTotal` are already declared in the method. Overflow checking does not replace concurrency protection or database transactions.

### Interpreting the exception cause accurately

`ArithmeticException` can also arise from division by zero or other arithmetic APIs. For example, `BigDecimal.divide` without a rounding policy can throw when a decimal quotient is non-terminating. Therefore, do not broadly catch every `ArithmeticException` and always tell the user "overflow."

Catch the exception tightly around **the specific operation** that can overflow, or use explicit validation to attach context. Never compare the exception message against default JVM wording: the message is not a stable business API.

## 8. Overflow checking when updating counters across multiple threads

An `AtomicInteger` counter has:

```java
counter.getAndIncrement();
```

This is an atomic increment, but **it does not mean overflow-checked**; an `int` counter can still wrap. "Atomic" concerns concurrency, while "exact" concerns representability of an arithmetic operation—two separate properties.

If both are needed:

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

int updated = counter.updateAndGet(Math::incrementExact);
```

`updateAndGet` invokes the update function in a CAS loop when needed; `Math::incrementExact` is a side-effect-free function that throws `ArithmeticException` if the `int` at update time equals MAX.

**Caution:** The function passed to `updateAndGet` may be called **multiple times due to contention**. Do not send emails, debit funds, write to a database, or create non-rollbackable side effects inside the lambda. Checked arithmetic does not replace concurrency design.

For a sequence ID or visit counter that can grow for a long time, consider `long`, realistic domain bounds, an exhaustion policy, and whether wrapping is acceptable semantics. `long` only widens the numeric range; it does not eliminate overflow in principle.

## 9. Exact arithmetic does not apply directly to float/double

`Math.addExact`, `subtractExact`, and most of the exact methods above operate on **`int`/`long`**, with no general overloads for `float`/`double`. IEEE 754 floating-point numbers follow different rules.

Example:

```java
double huge = Double.MAX_VALUE;
double sum = huge + huge;

System.out.println(sum);               // Infinity
System.out.println(Double.isInfinite(sum)); // true
```

This snippet does not throw `ArithmeticException`; for results that cannot be represented as a finite number, `double` can yield `Infinity`, or `NaN` in other cases.

**Do not use `Math.addExact` to "fix `double` rounding errors."** Integer overflow and decimal representation error are two separate problems.

If you must calculate money with fractional units, consider `BigDecimal` with an explicit scale/rounding policy; if using **integer cents**, you can use `long` + `Math.*Exact` and enforce conversions at boundaries. Never convert all monetary values to `double` merely to avoid exceptions, as rounding errors and business constraint violations can result.

## 10. If int/long range is not enough: BigInteger

`BigInteger` is an arbitrary-precision integer type, able to represent values far beyond `long` within the machine's resource limits.

```java
import java.math.BigInteger;

BigInteger big = BigInteger.valueOf(Long.MAX_VALUE)
        .add(BigInteger.ONE);
// big == 9223372036854775808
```

This is an illustrative snippet to place inside a method. Advantage: `add`/`subtract`/`multiply` do not wrap at 32/64 bits like primitives. Trade-off: allocation and large-number processing overhead; the program remains bounded by actual memory and resources.

Choose a strategy based on requirements:

| Requirement | Suitable approach |
| --- | --- |
| Result guaranteed to fit `int` | `int` with validation and checked operations at risky steps |
| Result may exceed `int` but fits `long` | Widen operands before computing; use `long` and `Math.*Exact` |
| Result may exceed `long` yet exact integer needed | `BigInteger` |
| Decimal financial data with scale/rounding | `BigDecimal` / smallest-unit integers with business rules |
| Wraparound is intentional, e.g., bitmasks or fixed-width ring buffers | Use intentional wrapping operators, **document the contract**, and test |

A `BigInteger` addition does not automatically throw `ArithmeticException` just because the result exceeds `Long.MAX_VALUE`; however, `big.longValueExact()` will throw if converting back to `long` loses information. Thus **narrowing at boundaries must still be checked**.

## 11. Easy-to-miss points about signs, types, and literals

### Assigning to a wider variable does not widen the calculation

```java
int a = 50_000;
int b = 50_000;

long wrong = a * b;        // int * int -> int, wraps first
long right = (long) a * b; // long * int -> long
```

Assigning to `long` on the left does not cause Java to change the expression type on the right before computing.

### Casting after the operation does not fix the bug

```java
long stillWrong = (long) (a * b); // already wrapped
long correct = ((long) a) * b;    // widened before multiplying
```

Parentheses clarify evaluation order. This bug is very common in price × quantity or width × height calculations.

### Math.abs(min) does not report overflow

```java
int min = Integer.MIN_VALUE;

int notPositive = Math.abs(min); // still negative
int safe = Math.absExact(min);    // ArithmeticException
```

### Minus sign in special division

```java
int min = Integer.MIN_VALUE;

int result = min / -1; // wraps, does not throw
```

Use a manual guard on JDK 17 or `Math.divideExact` once the application's baseline moves to Java 18+.

### Converting long to int

```java
long count = 3_000_000_000L;

int wrapped = (int) count;          // information lost
int exact = Math.toIntExact(count); // ArithmeticException
```

### Do not check overflow only at the final step

```java
int a = Integer.MAX_VALUE;
int b = 1;
int c = 0;

int wrong = Math.addExact(a + b, c); // a+b already wrapped
int correct = Math.addExact(Math.addExact(a, b), c);
```

The second line throws right at the overflowing addition. For any compound expression, ensure **every operation that can overflow** is checked, not just the outermost one.

## 12. Comparing ArithmeticException with alternative approaches

| Approach | On overflow | Best suited for |
| --- | --- | --- |
| `a + b` on `int`/`long` | Wraps, no exception | When wraparound is a controlled design choice |
| `Math.addExact(a, b)` | Throws `ArithmeticException` | When *fail-fast* behavior is needed if unrepresentable |
| `Math.multiplyExact(a, b)` | Throws `ArithmeticException` | Price × quantity, byte totals, capacities, offsets |
| `Math.toIntExact(long)` | Throws `ArithmeticException` on narrowing | APIs/arrays/DB columns requiring `int` |
| `Math.absExact(a)` | Throws when `a == MIN_VALUE` | Distances/magnitudes requiring non-negative results |
| Widen `int` → `long` before computing | Avoids `int` overflow if `long` is wide enough | Problems whose range exceeds `int` |
| `BigInteger` | Does not wrap at `int`/`long` | Large exact integers |
| `double` | May produce `Infinity`/`NaN` and rounding drift | Floating-point IEEE 754 semantics, **not** integer checked math |
| Custom saturating arithmetic | Returns code-defined min/max | Only when the contract explicitly wants clamping, not error checking |
| `Math.divideExact` (Java 18+) | Throws when integer quotient overflows | Checked division on supporting JDK baselines |

**No single choice can be labeled "safest" for every problem.** Overflow detection is ideal when wrapping is forbidden. Conversely, a checksum or modular arithmetic algorithm may deliberately require wrapping. What matters is **choosing semantics intentionally**, rather than letting accidental wraparound corrupt business data.

## 13. Testing the true domain and boundary cases

Do not test only numbers like `1 + 2` or `5 × 6`. Most overflow bugs occur only at extremes and when inputs combine unexpectedly.

Test matrix:

| Case | Input | Expected |
| --- | --- | --- |
| Safe addition | `Math.addExact(40, 2)` | `42` |
| `int` addition overflow | `Math.addExact(Integer.MAX_VALUE, 1)` | `ArithmeticException` |
| `long` addition overflow | `Math.addExact(Long.MAX_VALUE, 1L)` | `ArithmeticException` |
| Negative subtraction overflow | `Math.subtractExact(Integer.MIN_VALUE, 1)` | `ArithmeticException` |
| Safe multiplication | `Math.multiplyExact(50_000L, 50_000L)` | `2_500_000_000L` |
| `int` multiplication overflow | `Math.multiplyExact(50_000, 50_000)` | `ArithmeticException` |
| Increment past MAX | `Math.incrementExact(Integer.MAX_VALUE)` | `ArithmeticException` |
| Decrement below MIN | `Math.decrementExact(Integer.MIN_VALUE)` | `ArithmeticException` |
| Negate MIN | `Math.negateExact(Integer.MIN_VALUE)` | `ArithmeticException` |
| Absolute value of MIN | `Math.absExact(Integer.MIN_VALUE)` | `ArithmeticException` |
| Valid narrowing | `Math.toIntExact(42L)` | `42` |
| Narrowing too large | `Math.toIntExact(3_000_000_000L)` | `ArithmeticException` |
| `int` division by 0 | `divideExactOn17(1, 0)` | `ArithmeticException` |
| Divide MIN by -1 | `divideExactOn17(Integer.MIN_VALUE, -1)` | `ArithmeticException` |
| Ordinary addition past MAX | `Integer.MAX_VALUE + 1` | `Integer.MIN_VALUE` (wrap) |

If using JUnit 5 in a project with test dependencies, you can write `assertThrows(ArithmeticException.class, () -> Math.addExact(Integer.MAX_VALUE, 1))`. This is only an example for JUnit-configured environments; JUnit is not bundled with the JDK and is unnecessary to run the Java SE program in Section 4.

### Test both non-overflow and overflow cases

If you check the exception type but forget to test valid inputs, you could miss broken logic that throws on every input. The demo program prints valid operations and also verifies that overflowing cases throw the expected exception type.

### Do not depend on exception messages

`ArithmeticException.getMessage()` can vary by method, JVM, JDK, or custom code. Test using **exception type and behavior**, without hardcoding `"integer overflow"` or `"/ by zero"` unless it is a **contract message owned by your application itself**.

## 14. Twelve common misconceptions

**1. "Java automatically throws `ArithmeticException` on `int` overflow."** False. Addition, subtraction, and multiplication on `int`/`long` wrap by language specification; only certain other operations like division by zero throw automatically.

**2. "Declaring `long` on the left-hand side saves `int` multiplication."** False. `long x = a * b` still computes `int * int` if `a` and `b` are `int`. Widen before computing.

**3. "`Math.addExact(a + b, 0)` catches all overflows."** False. `a + b` may have already wrapped; `addExact` only checks the final addition with `0`.

**4. "Casting `(int) longVal` reports overflow."** False. A narrowing cast can discard high bits; use `Math.toIntExact`.

**5. "`Math.abs(x)` is always non-negative."** False for `Integer.MIN_VALUE` and `Long.MIN_VALUE`. Use `Math.absExact` when this case must be rejected.

**6. "Division `MIN_VALUE / -1` always throws."** False for `/` on `int`/`long`. Use an explicit guard on JDK 17 or `Math.divideExact` on JDK 18+.

**7. "`Math.divideExact` works with `--release 17`."** False. The API was introduced in Java 18.

**8. "`Math.multiplyExact(int, int)` returns `long` to hold the product."** False. The `int`/`int` overload returns `int` or throws. Cast an operand to `long` to select the `long` overload.

**9. "Every `ArithmeticException` proves overflow."** False. Integer division by zero and other arithmetic conditions can also throw it.

**10. "Replacing all operations with `double` avoids every error."** False. `double` has precision limits, rounding drift, `Infinity`, and `NaN`; it is usually unsuitable for money, IDs, or exact counters.

**11. "Catching `ArithmeticException` and returning `0` is safe error handling."** False if the contract does not permit discarding the real value. That can mask serious data errors.

**12. "Exact makes every data update transactional."** False. It only verifies **the invoked arithmetic operation**. Prior side effects, concurrency, and database transactions still need independent design.

## 15. Practice exercises

### Exercise 1 — Boundary addition

Write a method `int checkedNext(int current)` using `Math.incrementExact`. Test `current=0`, `current=Integer.MAX_VALUE-1`, and `current=Integer.MAX_VALUE`. Explain why only the last case throws an exception.

### Exercise 2 — Summing multiple items

Create a `List<Integer>` and sum elements sequentially with `Math.addExact`. Use two test sets: one whose sum fits in `int`, and one whose sum exceeds MAX. Demonstrate that the exception is caught **right at the overflowing step**, without waiting for the final element.

### Exercise 3 — Price × quantity

Suppose `unitPriceCents` is `long` and `quantity` is `int`. Write `Math.multiplyExact(unitPriceCents, (long) quantity)`, checking for negative price/quantity and products exceeding `Long.MAX_VALUE`. If summing multiple lines, continue using `Math.addExact`.

### Exercise 4 — Find the late-widening bug

Compare:

```java
int a = 50_000;
int b = 50_000;

long first = (long) (a * b);
long second = (long) a * b;
```

Predict and then run the program: `first == -1_794_967_296L`, `second == 2_500_000_000L`. Clearly explain whether Java determines the expression type **before or after** the cast.

### Exercise 5 — Special division

Write `divideExactOn17(int,int)` with two guards: division by zero and `Integer.MIN_VALUE/-1`. On JDK 18+, compare its behavior with `Math.divideExact` if available. Do not call the newer method when compiling for target JDK 17.

### Exercise 6 — Comparing data domains

Choose `int`, `long`, or `BigInteger` for: active users in a session, total cents in an account, potentially huge combinatorial counts, and a continuously incrementing counter. State the **domain bounds** and the overflow handling policy.

### Exercise 7 — Preventing partial updates

Simulate a cart with two lines where the second line overflows the total. Update the total only after intermediate calculations have been verified. If using a real database, add a transaction to avoid persisted side effects before an exception.

### Exercise 8 — Concurrency and counters

Use `AtomicInteger.updateAndGet(Math::incrementExact)` to create a non-wrapping counter. Test near MAX, observe the exception, and confirm the update does not wrap the counter to MIN. Explain why the updater function must have **no side effects** during CAS retries.

**Completion criteria:** The learner accurately describes the difference between wraparound and checked arithmetic, applies `Math.*Exact` at the exact operations at risk of overflow, spots faulty narrowing, handles `MIN/-1`, distinguishes overflow from division by zero, and selects appropriate data types and error policies.

## 16. Official documentation

- [Oracle Java SE 17 — Math](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Math.html): `addExact`, `subtractExact`, `multiplyExact`, `incrementExact`, `decrementExact`, `negateExact`, `toIntExact`, and `absExact`.
- [Oracle Java SE 26 — Math](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html): current exact APIs and additions like `divideExact` on modern JDKs.
- [Oracle Java SE 17 — ArithmeticException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ArithmeticException.html): unchecked arithmetic exception type.
- [Java Language Specification SE 17 — Operators and expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html): integer addition/subtraction/multiplication overflow and special division cases.
- [Oracle Java SE 17 — StrictMath](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/StrictMath.html): exact methods present in `StrictMath` since Java 14, still supported though not required instead of `Math` in ordinary applications.
- [Oracle Java SE 17 — BigInteger](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigInteger.html): arbitrary-precision integers and `intValueExact`/`longValueExact`.
- [Oracle Java SE 17 — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html): decimal arithmetic, scale, and rounding when required by the problem domain.

**Takeaway:** Operators on `int`/`long` can **wrap bitwise** without throwing exceptions; `Math.*Exact` methods return exact numbers or **throw `ArithmeticException` immediately when the operation does not fit the target type**. Check at **every step at risk of overflow**, handle errors per the data contract, and use wider types when the value domain truly requires them—rather than letting corrupted results slip through silently.