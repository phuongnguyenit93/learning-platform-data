# `StrictMath` `decrementExact` Additions in Java 14

## 1. The problem: subtracting one without detecting overflow

For signed integers in Java, the expression `value - 1` can yield a mathematically incorrect result if the value is already at the **lower bound** of its type. For example, `int` uses 32 signed bits, holding values from `-2_147_483_648` to `2_147_483_647`. There is no `int` value that can represent:

```text
-2_147_483_648 - 1 = -2_147_483_649
```

Ordinary Java integer subtraction **does not automatically throw an exception** on overflow; it uses fixed-width arithmetic and the result can *wrap around*:

```java
int value = Integer.MIN_VALUE;
int wrapped = value - 1;
System.out.println(wrapped); // 2147483647
```

This snippet belongs inside a method. Obtaining the maximum `int` value is the exact opposite of intending to "decrement by one."

**`StrictMath.decrementExact`** solves this exact problem: it returns `a - 1` if representable in `int` or `long`; otherwise, it **throws `ArithmeticException`** instead of returning an overflowed value.

**Version milestone:** Both `StrictMath.decrementExact(int)` and `StrictMath.decrementExact(long)` were **added in Java 14**. They remain standard APIs maintained in current Java SE documentation, not preview features. This lesson uses Java 17+ to run the full example, while also verifying compilation with `--release 14`.

**Early reminder:** The word `Exact` in the method name refers to **integer overflow checking**, not an atomic decrement across threads, a transaction, or a business-value validation rule.

## 2. What API was added?

Two static methods in `java.lang.StrictMath`:

```java
public static int decrementExact(int a)
public static long decrementExact(long a)
```

Behavior table:

| Overload | Input | Valid result | Throw condition |
| --- | --- | --- | --- |
| `StrictMath.decrementExact(int a)` | An `int` | `a - 1` as `int` | `a == Integer.MIN_VALUE` |
| `StrictMath.decrementExact(long a)` | A `long` | `a - 1` as `long` | `a == Long.MIN_VALUE` |

Both methods:

- Are **`static` methods**: called directly via the class name, without creating `new StrictMath()`.
- Take **one argument**, unlike two-argument `subtractExact(x, y)`.
- **Do not mutate the argument variable**. Java passes primitive variable values by value; the decremented value is **returned**.
- Throw **`java.lang.ArithmeticException`** if subtracting one produces a result outside the representable range.
- Are part of **`java.base`**, requiring no external dependencies or `--enable-preview`.

### Quick verification example

```java
int count = 5;
int next = StrictMath.decrementExact(count);

System.out.println(count); // 5
System.out.println(next);  // 4
```

These are two separate variables. `count` **remains `5`** because `decrementExact` returns the result instead of modifying the argument like the `--` operator.

To update a variable, you must reassign it:

```java
int remaining = 5;
remaining = StrictMath.decrementExact(remaining);
System.out.println(remaining); // 4
```

## 3. Why does overflow only occur at `MIN_VALUE`?

For the "subtract exactly one" operation on signed integer types:

- If `a > MIN_VALUE`, `a - 1` remains within the representable range.
- If `a == MIN_VALUE`, `a - 1` falls below the lower bound and cannot be represented in the same type.
- A value at `MAX_VALUE` does not overflow when **decrementing** by one.

Boundary table:

| Expression | Result |
| --- | --- |
| `StrictMath.decrementExact(5)` | `4` |
| `StrictMath.decrementExact(1)` | `0` |
| `StrictMath.decrementExact(0)` | `-1` |
| `StrictMath.decrementExact(-5)` | `-6` |
| `StrictMath.decrementExact(Integer.MAX_VALUE)` | `2147483646` |
| `StrictMath.decrementExact(Integer.MIN_VALUE + 1)` | `Integer.MIN_VALUE` |
| `StrictMath.decrementExact(Integer.MIN_VALUE)` | Throws `ArithmeticException` |
| `StrictMath.decrementExact(10L)` | `9L` |
| `StrictMath.decrementExact(Long.MIN_VALUE + 1)` | `Long.MIN_VALUE` |
| `StrictMath.decrementExact(Long.MIN_VALUE)` | Throws `ArithmeticException` |

**Common misconception:** `decrementExact(0)` **does not throw an exception**. `-1` is completely valid for `int` and `long`. The method checks **integer representation bounds**, not business rules such as "inventory stock must be non-negative" or "remaining tickets cannot be negative."

### Minimum values

```java
int minInt = Integer.MIN_VALUE;  // -2147483648
long minLong = Long.MIN_VALUE;   // -9223372036854775808L

// Both calls throw ArithmeticException:
StrictMath.decrementExact(minInt);
StrictMath.decrementExact(minLong);
```

This snippet **intentionally triggers exceptions** at runtime and is not meant to run sequentially without error handling. Do not assert that `ArithmeticException.getMessage()` text is identical across all JVMs; the **exception type** is what the API guarantees.

## 4. Comparing `decrementExact` with `--`, `- 1`, and `subtractExact`

| Syntax | Mutates variable? | Detects overflow at `MIN_VALUE`? | Meaning |
| --- | --- | --- | --- |
| `x - 1` | No | No | Computes `x - 1` using ordinary `int`/`long` arithmetic |
| `x--` | Yes | No | Returns old value, then decrements variable |
| `--x` | Yes | No | Decrements variable, then returns new value |
| `StrictMath.decrementExact(x)` | No | **Yes** | Returns exact decremented value or throws |
| `Math.decrementExact(x)` | No | **Yes** | Equivalent integer semantics |
| `StrictMath.subtractExact(x, 1)` | No | **Yes** | Exact subtraction of two numbers via matching overload |

Here `x` is an `int` variable for the `- 1` and `subtractExact(x, 1)` examples, or `long` for the corresponding argument/overload. Choosing the right type is crucial: `int` and `long` arithmetic have different bounds.

### Both postfix and prefix can wrap around

```java
int a = Integer.MIN_VALUE;
a--;
System.out.println(a); // 2147483647

int b = Integer.MIN_VALUE;
--b;
System.out.println(b); // 2147483647
```

The `--` operator mutates the variable, while `decrementExact` does not. More importantly, neither `a--` nor `--b` **checks for overflow**. Choosing between them depends on the intended return value, not overflow protection.

### `decrementExact` is equivalent to exact subtraction of one

```java
int a = 17;
System.out.println(
        StrictMath.decrementExact(a)
                == StrictMath.subtractExact(a, 1)
); // true
```

If `a == Integer.MIN_VALUE`, both throw `ArithmeticException`. The main difference is that `decrementExact` expresses **a single-unit decrement**, whereas `subtractExact` is general two-argument subtraction.

### `StrictMath` versus `Math`

`Math.decrementExact(int/long)` existed prior to Java 14, while `StrictMath.decrementExact(int/long)` appeared in **Java 14**. Both classes provide exact integer decrement; for the same type and input, **the result or overflow condition is identical**.

`StrictMath` is well known for floating-point functions with strict reproducibility rules, but here we are dealing with **integer subtraction and representation-range checks**, not floating-point rounding differences. There is no need to pick `StrictMath` thinking the class name implies "more accurate" than `Math` for `decrementExact`; prefer API consistency and codebase conventions.

## 5. Complete Java 17+ program: both results and overflow cases

Save the following code as **`Main.java`**. The program tests `int`, `long`, argument immutability, lower-bound overflow, ordinary subtraction, business constraints, and a separate atomic update example.

```java
import java.util.concurrent.atomic.AtomicInteger;

public class Main {
    static int takeOne(int available) {
        if (available <= 0) {
            throw new IllegalArgumentException("stock must be positive");
        }
        return StrictMath.decrementExact(available);
    }

    static void checkOverflow(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + "=NO_EXCEPTION");
        } catch (ArithmeticException ex) {
            System.out.println(label + "=ArithmeticException");
        }
    }

    public static void main(String[] args) {
        int before = 5;
        int after = StrictMath.decrementExact(before);
        System.out.println("INT_RESULT=" + after);
        System.out.println("INPUT_UNCHANGED=" + (before == 5));
        System.out.println("ZERO=" + StrictMath.decrementExact(0));
        System.out.println("NEGATIVE=" + StrictMath.decrementExact(-5));
        System.out.println("LONG=" + StrictMath.decrementExact(10L));
        System.out.println("LONG_NEAR_MIN=" +
                StrictMath.decrementExact(Long.MIN_VALUE + 1));
        System.out.println("SAME_AS_MATH=" +
                (StrictMath.decrementExact(17) == Math.decrementExact(17)));

        checkOverflow("INT_MIN",
                () -> StrictMath.decrementExact(Integer.MIN_VALUE));
        checkOverflow("LONG_MIN",
                () -> StrictMath.decrementExact(Long.MIN_VALUE));

        int wrapped = Integer.MIN_VALUE - 1;
        System.out.println("ORDINARY_WRAP=" +
                (wrapped == Integer.MAX_VALUE));
        System.out.println("STOCK_AFTER_ONE=" + takeOne(2));
        try {
            takeOne(0);
        } catch (IllegalArgumentException ex) {
            System.out.println("STOCK_ZERO=" + ex.getMessage());
        }

        AtomicInteger remaining = new AtomicInteger(3);
        remaining.updateAndGet(StrictMath::decrementExact);
        System.out.println("ATOMIC_LEFT=" + remaining.get());
    }
}
```

Compile and run with JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

**Verified exact stdout:**

```text
INT_RESULT=4
INPUT_UNCHANGED=true
ZERO=-1
NEGATIVE=-6
LONG=9
LONG_NEAR_MIN=-9223372036854775808
SAME_AS_MATH=true
INT_MIN=ArithmeticException
LONG_MIN=ArithmeticException
ORDINARY_WRAP=true
STOCK_AFTER_ONE=1
STOCK_ZERO=stock must be positive
ATOMIC_LEFT=2
```

### Line-by-line group explanation

- `INT_RESULT=4`, `INPUT_UNCHANGED=true`: the method returns a new value without mutating `before`.
- `ZERO=-1`: `-1` is valid so no error occurs; `NEGATIVE=-6` behaves similarly.
- `LONG=9`: literal `10L` selects the `long` overload.
- `LONG_NEAR_MIN=-9223372036854775808`: input `Long.MIN_VALUE + 1` can still be decremented by one to `Long.MIN_VALUE`; an error only occurs if decremented once more.
- `SAME_AS_MATH=true`: `StrictMath` and `Math` return equal results on valid inputs.
- `INT_MIN=ArithmeticException`, `LONG_MIN=ArithmeticException`: `checkOverflow` catches the exact exception type. Output **does not depend on JVM-specific error messages**.
- `ORDINARY_WRAP=true`: traditional `Integer.MIN_VALUE - 1` wraps around to `Integer.MAX_VALUE` instead of throwing.
- `STOCK_AFTER_ONE=1`: business method `takeOne` validates stock before decrementing.
- `STOCK_ZERO=stock must be positive`: the business error for non-positive quantity is **`IllegalArgumentException` explicitly thrown by the application**, not overflow.
- `ATOMIC_LEFT=2`: decrementing inside `AtomicInteger.updateAndGet` is coordinated by `AtomicInteger`, not by `decrementExact` itself.

**Version verification:** The program also compiles cleanly with `javac --release 14`. The `StrictMath.decrementExact` API therefore matches Java 14 accurately and continues to work well on modern Java. `record` and preview syntax are unnecessary for this example.

## 6. `int`, `long`, and overload resolution

Java selects the overload based on the **expression type** passed in, not on the mathematical value the programmer expects.

```java
int a = StrictMath.decrementExact(10);   // int -> int
long b = StrictMath.decrementExact(10L); // long -> long
long c = StrictMath.decrementExact(10);  // int result widened to long
```

On line `c`, the `int` method is selected because the literal `10` has type `int`; only afterward is the result widened to `long`. If you want to check `long` bounds, pass a `long` input:

```java
long count = Long.MIN_VALUE + 1;
long next = StrictMath.decrementExact(count); // Long.MIN_VALUE
```

### `byte`, `short`, and `char`

Java can perform **widening primitive conversion** to `int`:

```java
byte small = 10;
int result = StrictMath.decrementExact(small);
System.out.println(result); // 9
```

However, the overload's result is still **`int`**, not automatically narrowed back to `byte`. The following statement is invalid without an explicit cast:

```java
byte small = 10;
// byte next = StrictMath.decrementExact(small); // error: int cannot be converted to byte
```

If you must constrain results to `byte`, `short`, or an application type with narrower bounds, perform an explicit range check before narrowing. **`decrementExact(int)` only detects `int` overflow**: it cannot know whether the result fits `byte`, a 0–255 counter, or a business rule.

### Boxing and `null`

For `Integer` or `Long`, Java can **unbox** to call the primitive overload:

```java
Integer boxed = 4;
int value = StrictMath.decrementExact(boxed);
System.out.println(value); // 3
```

However, if `boxed == null`, unboxing throws `NullPointerException` **before** `decrementExact` performs arithmetic. This is **not an `ArithmeticException` from overflow**. When reading code with boxed values, distinguish missing-data errors from integer-range errors.

## 7. Integer overflow is not negative quantity

For an inventory counter, `0 -> -1` may be considered an error even though **it does not overflow `int` at all**.

**Incorrect usage relative to business rules:**

```java
int stock = 0;
stock = StrictMath.decrementExact(stock);
// stock == -1: no overflow, but may violate inventory rules.
```

**Cleaner design:**

```java
static int takeOne(int stock) {
    if (stock <= 0) {
        throw new IllegalArgumentException("stock must be positive");
    }
    return StrictMath.decrementExact(stock);
}
```

This is **a method inside a class**, as used in `Main.java`. Its contract returns the new quantity without modifying a database or mutating a shared field directly.

Two types of checks must remain independent:

1. **Representation-range check:** `decrementExact` ensures mathematically that `stock - 1` is representable in the type.
2. **Business-domain check:** `stock > 0`, `remaining >= 0`, permission to decrement, order still valid, etc., enforced by business logic or the data layer.

Some domains **allow negative numbers**, such as debt balances or inventory variance; therefore do not impose a "negative input is always an error" rule onto `StrictMath`. Negative-number policies depend on the problem domain.

### Avoiding data corruption on exceptions

Example:

```java
int previous = Integer.MIN_VALUE;
try {
    int next = StrictMath.decrementExact(previous);
    // Update state only after the computation returns successfully.
    previous = next;
} catch (ArithmeticException ex) {
    System.out.println("value cannot be decremented");
}
```

If the calculation overflows, the exception is thrown **before the assignment `previous = next`**, so the variable keeps its prior value. However, in a multi-resource system, *a single calculation* succeeding does not guarantee related database/file updates succeed transactionally; design separate transactions if required.

## 8. `decrementExact` does not guarantee thread synchronization

The word "exact" refers only to **integer overflow**. Consider:

```java
int counter = 10;

// If multiple threads execute this without synchronization:
counter = StrictMath.decrementExact(counter);
```

This is an illustrative pattern, not a standalone concurrency test. Logically there are three steps: **read → compute → write**. Two threads can both read `10`, each compute `9`, and both write `9`: one decrement is lost (*lost update*). `decrementExact` validates each computation accurately, but **does not make the read–compute–write sequence atomic**.

To synchronize variable updates within a JVM, choices depend on design:

- Use `synchronized` or a `Lock` on the same monitor when the operation belongs to a critical section.
- Use `AtomicInteger`/`AtomicLong` when atomic primitive updates are needed and fit the design.
- For counters stored in a database, design appropriate transactions, locks, or optimistic concurrency. `StrictMath` does not protect database state.

**Example of an atomic counter:**

```java
java.util.concurrent.atomic.AtomicInteger remaining =
        new java.util.concurrent.atomic.AtomicInteger(3);

int newValue = remaining.updateAndGet(StrictMath::decrementExact);
System.out.println(newValue); // 2
```

The method reference `StrictMath::decrementExact` acts as a pure `IntUnaryOperator`. `AtomicInteger.updateAndGet` coordinates the atomic update and may re-invoke the computation function under contention. Therefore, **do not log, send emails, or mutate external state inside the update function**: side effects may repeat on retries.

Also do not forget **business-domain validation**. If quantity must stay non-negative, simply calling `updateAndGet(StrictMath::decrementExact)` on 0 produces -1, which `StrictMath` will not prevent.

### Atomic business validation with `AtomicInteger`

An optional pattern when quantity must stay non-negative:

```java
static int takeOneAtomically(
        java.util.concurrent.atomic.AtomicInteger stock) {
    return stock.updateAndGet(current -> {
        if (current <= 0) {
            throw new IllegalStateException("out of stock");
        }
        return StrictMath.decrementExact(current);
    });
}
```

This is an **illustrative method**, without `main`. It uses `updateAndGet` to coordinate checking and updating an `AtomicInteger`, instead of doing non-atomic `if (stock.get() > 0)` followed by `stock.set(...)`. When an operation spans multiple fields, objects, or external systems, a single `AtomicInteger` still **does not create an overall transaction**.

## 9. Do not replace every subtraction with `decrementExact`

`decrementExact` fits when the operation **subtracts exactly one** and overflow is an error that must be reported explicitly. Other needs require other tools:

| Need | Suitable API | Notes |
| --- | --- | --- |
| Add two integers and detect overflow | `Math.addExact(a, b)` or `StrictMath.addExact(a, b)` | Checks `int`/`long` range |
| Subtract a number other than 1 and detect overflow | `Math.subtractExact(a, b)` / `StrictMath.subtractExact(a, b)` | `decrementExact` only subtracts 1 |
| Increment by one, check upper bound | `Math.incrementExact(a)` / `StrictMath.incrementExact(a)` | Overflows at `MAX_VALUE` |
| Negate, check lower bound | `Math.negateExact(a)` / `StrictMath.negateExact(a)` | `-MIN_VALUE` cannot be represented in same type |
| Checked conversion from `long` to `int` | `Math.toIntExact(longValue)` | Throws if outside `int` range |
| Integers potentially exceeding `long` | `java.math.BigInteger` | Use `subtract(BigInteger.ONE)` |
| Exact decimal/monetary numbers with scale | `java.math.BigDecimal` (and rounding policy) | Do not use `decrementExact` with `float`/`double` |

There are **no** `decrementExact(float)`, `decrementExact(double)`, or `decrementExact(BigInteger)` overloads in `StrictMath`. Only the two primitives `int` and `long` are supported; other tools represent other numeric domains.

### If values smaller than `Long.MIN_VALUE` are needed

`long` is not wide enough, so switch representations *before* computing:

```java
java.math.BigInteger value =
        java.math.BigInteger.valueOf(Long.MIN_VALUE);
java.math.BigInteger next =
        value.subtract(java.math.BigInteger.ONE);

System.out.println(next); // -9223372036854775809
```

This example sits inside a method. `BigInteger` provides arbitrary integer precision subject to application memory limits; it is **not** a mechanism to "ignore `ArithmeticException` and still store the result in `long`." If the data must fit a 64-bit schema, address the domain requirement in the schema first.

## 10. What should `decrementExact` tests focus on?

A useful test suite can be divided into three groups:

**Group 1 – normal values:**

```java
assert StrictMath.decrementExact(5) == 4;
assert StrictMath.decrementExact(0) == -1;
assert StrictMath.decrementExact(-10) == -11;
assert StrictMath.decrementExact(100L) == 99L;
```

These lines illustrate Java `assert` statements inside a method. `assert` **may be disabled by default**; run with `java -ea ...` if using plain Java assertions as tests.

**Group 2 – valid boundaries:**

```java
assert StrictMath.decrementExact(Integer.MIN_VALUE + 1)
        == Integer.MIN_VALUE;
assert StrictMath.decrementExact(Long.MIN_VALUE + 1)
        == Long.MIN_VALUE;
```

`MIN_VALUE + 1` is the valid boundary-adjacent case; it must not throw an exception there.

**Group 3 – overflow boundaries:** use JUnit or explicitly catch `ArithmeticException`. JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ExactMathTest {
    @Test
    void intMinimumOverflows() {
        assertThrows(ArithmeticException.class,
                () -> StrictMath.decrementExact(Integer.MIN_VALUE));
    }

    @Test
    void longMinimumOverflows() {
        assertThrows(ArithmeticException.class,
                () -> StrictMath.decrementExact(Long.MIN_VALUE));
    }
}
```

This is a **test class requiring JUnit Jupiter**, not a standalone Java SE program. Both cases verify the **exception type**, without relying on `getMessage()` strings.

**Do not only test `5 -> 4` and conclude the arithmetic is safe.** The primary difference between `decrementExact` and `- 1` lies at **`MIN_VALUE`**.

## 11. Common pitfalls

| Pitfall/misconception | Why it is wrong | How to fix |
| --- | --- | --- |
| Treating `decrementExact(0)` as overflow | `-1` is valid in `int`/`long` | Separate non-negative business checks |
| Forgetting to reassign the return value | `decrementExact` does not mutate the variable | `count = StrictMath.decrementExact(count)` |
| Using `x--` as a substitute for overflow checking | `--` still wraps around | Use exact arithmetic if overflow is an error |
| Guarding only `Integer.MAX_VALUE` when decrementing | Decrement overflows at **`MIN_VALUE`**, not MAX | Check the lower bound |
| Thinking `StrictMath` differs from `Math` on integer overflow | Both decrement-exact overloads share overflow conditions | Pick API by style and compatibility |
| Passing `10` expecting `long` overload due to `long` target variable | Argument type determines overload | Use `10L` or a `long` variable for the `long` overload |
| Thinking result from `byte` stays `byte` | Widens to `int` and returns `int` | Declare target variable properly, handle narrowing carefully |
| Confusing unboxing `NullPointerException` with overflow `ArithmeticException` | Two separate causes | Validate nullable inputs first |
| Thinking exact means atomic across threads | Read–modify–write can still suffer lost updates | Use `AtomicInteger`, locks, or transactions |
| Putting side effects inside `AtomicInteger.updateAndGet` | Function may rerun on CAS retries | Keep update function pure |
| Using `decrementExact` for `double`/currency | No such overload; different arithmetic rules | Use `BigDecimal` or an appropriate numeric domain |
| Catching `ArithmeticException`, ignoring it, and silently keeping old value | Hides overflow errors that need handling | Define explicit contract and error policy |
| Assuming this `StrictMath` API only works in Java 14 | Added in Java 14 and remains supported | Use normally on Java 17/21+ |

## 12. Self-check questions

**Question 1.** What does `StrictMath.decrementExact(Integer.MIN_VALUE + 1)` return?

**Answer:** `Integer.MIN_VALUE`, **without** throwing an exception. The input is one unit above the lower bound.

**Question 2.** Does `StrictMath.decrementExact(0L)` throw or return a value?

**Answer:** Returns `-1L`. There is no overflow. If quantity must be non-negative, add business validation.

**Question 3.** Why cannot `int next = x--;` replace `int next = StrictMath.decrementExact(x);`?

**Answer:** `x--` returns the **old** value while mutating `x` and ignoring overflow; `decrementExact(x)` returns the decremented result without mutating `x`, and throws when decrementing past the lower bound.

**Question 4.** When `x` is a `long`, should you use `StrictMath.decrementExact(x)`?

**Answer:** Yes. Java selects the `long` overload, checking the `Long.MIN_VALUE` bound.

**Question 5.** Two threads concurrently execute `count = StrictMath.decrementExact(count)`. Does this prevent lost updates?

**Answer:** No. The method checks overflow for a single calculation, not the read–compute–write sequence. Proper locking or atomic updates are needed for shared state.

**Question 6.** Does `StrictMath.decrementExact(Integer.MIN_VALUE)` return `Integer.MAX_VALUE` like `Integer.MIN_VALUE - 1`?

**Answer:** No. It throws `ArithmeticException` instead of wrapping around.

**Question 7.** When dealing with integers smaller than `Long.MIN_VALUE`, is there a way to avoid overflow while keeping the exact mathematical result?

**Answer:** Switch to a type with an adequate representation range, such as `BigInteger`. `decrementExact(long)` only returns a result when it fits within `long`.

## 13. Practical summary

- **New in Java 14:** `StrictMath.decrementExact(int)` and `StrictMath.decrementExact(long)`; still usable on modern JDKs.
- **Behavior:** returns `a - 1` if representable; throws `ArithmeticException` when `a == MIN_VALUE`.
- **No side effects on the argument variable:** reassign the result or use a suitable update mechanism to change state.
- **Does not replace business validation:** `0 -> -1` is arithmetically valid, though it may be invalid in your application.
- **Does not replace synchronization:** if multiple threads decrement a variable, use `AtomicInteger`/`AtomicLong` or properly scoped locks/transactions.
- **Not for floating-point or BigInteger:** use arithmetic APIs matching the exact data type and value range.

**Practical rule:** when decrementing an integer counter where wraparound is unacceptable, choose `decrementExact` and handle `ArithmeticException`; also add business validation and synchronization if the scenario requires them. An exact arithmetic operation is **one piece** of safe code, not the entire application state contract.

### Official references

- [Oracle Java SE 14 — StrictMath (two decrementExact overloads, Since: 14)](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/lang/StrictMath.html).
- [Oracle Java SE 21 — StrictMath](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StrictMath.html).
- [Oracle Java SE 21 — Math](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html).
- [Oracle Java SE 21 — AtomicInteger](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html).
- [Java Language Specification — Numeric Promotions, Arithmetic Operators and Overflow](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html).