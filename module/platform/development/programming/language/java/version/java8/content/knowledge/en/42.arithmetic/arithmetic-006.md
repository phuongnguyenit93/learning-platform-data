# Math.incrementExact, decrementExact, negateExact, and toIntExact — Overflow-Checked Integer Arithmetic (Java 8+)

## 1. Objectives and real-world scenarios

In Java, ordinary integer expressions can **overflow their range** while still returning a value of type `int` or `long`. That value no longer necessarily reflects the desired mathematical result:

~~~java
int counter = Integer.MAX_VALUE;
counter++;
System.out.println(counter);
// -2147483648
~~~

The **++** operator does not automatically throw `ArithmeticException` on overflow. The largest positive `int` value can wrap around to the smallest negative value. If the variable holds a sequence number, data limit, counter, item count, or size, such a result is typically a **dangerous business bug**.

Java 8 introduced overflow-checked integer arithmetic methods in **java.lang.Math**:

- **Math.incrementExact(int/long):** increments by one; throws `ArithmeticException` if it exceeds the maximum value.
- **Math.decrementExact(int/long):** decrements by one; throws `ArithmeticException` if it goes below the minimum value.
- **Math.negateExact(int/long):** negates the sign; throws `ArithmeticException` if the argument is the minimum negative value.
- **Math.toIntExact(long):** converts `long` to `int` **only if the value is still representable as `int`**; out-of-range values throw `ArithmeticException`.

All four APIs **remain supported in current Java SE**, fitting the requirement to learn only applicable knowledge rather than legacy APIs. They provide a **fail-fast** option when you do not want Java to silently overflow numbers or truncate bits during type conversion.

**Keep in mind:** overflow checking only protects representability within the chosen integer type. It does not automatically validate business rules, provide transactions, or resolve contention across multiple threads.

## 2. `int` and `long` ranges: limits to know by heart

| Type | Bit width | Minimum | Maximum |
| --- | --- | --- | --- |
| **int** | 32 bit, signed | -2,147,483,648 | 2,147,483,647 |
| **long** | 64 bit, signed | -9,223,372,036,854,775,808 | 9,223,372,036,854,775,807 |

Constants:

~~~java
Integer.MIN_VALUE
Integer.MAX_VALUE
Long.MIN_VALUE
Long.MAX_VALUE
~~~

There is no need to write long literals manually in boundary logic. Java performs integer arithmetic within the type's bounded range; when ordinary integer operations exceed those limits, result bits are retained modulo the type width with no checked overflow notification.

`int` example:

~~~java
int max = Integer.MAX_VALUE;
System.out.println(max + 1);
// -2147483648

int min = Integer.MIN_VALUE;
System.out.println(min - 1);
// 2147483647
~~~

Here **max + 1** and **min - 1** are evaluated as `int`. They do not become `long` just because you print them or assign them to a `long` variable afterward.

**Note on negative signs:** the positive value **2,147,483,648** does not exist in `int`, so there is no valid `int` result for negating **Integer.MIN_VALUE**. The same applies to `Long.MIN_VALUE`.

## 3. Exact signatures of the four APIs

In **java.lang.Math**, the overloads available since Java 8 and still applicable:

~~~java
public static int  incrementExact(int a)
public static long incrementExact(long a)

public static int  decrementExact(int a)
public static long decrementExact(long a)

public static int  negateExact(int a)
public static long negateExact(long a)

public static int  toIntExact(long value)
~~~

**All are static methods**, invoked as `Math.incrementExact(value)` without creating a `Math` object. They hold no internal state and do not mutate the variable passed in.

**ArithmeticException** is thrown when the resulting value exceeds the target range (`int` or `long`). For valid values, the methods return the exact arithmetic result—never `Optional` and without saturation.

**Overload difference:** increment/decrement/negate all have both `int` and `long` overloads; **toIntExact accepts only `long` and returns `int`**. Calling it with an `int` argument lets Java widen `int` to `long` and return `int`, which adds no narrowing protection because an `int` is already within target range.

**There are no overloads for `float`/`double`, `BigInteger`, or `BigDecimal`** among these four `Math` methods. Precision checks for other types require their respective APIs and contracts.

## 4. `Math.incrementExact` — incrementing by one and detecting overflow

Rule:

~~~java
int next = Math.incrementExact(current);
long nextLong = Math.incrementExact(currentLong);
~~~

These two lines are snippets inside a method with `current` of type `int` and `currentLong` of type `long`.

Safe input examples:

~~~java
System.out.println(Math.incrementExact(41));
// 42

System.out.println(Math.incrementExact(-1));
// 0

System.out.println(Math.incrementExact(Integer.MIN_VALUE));
// -2147483647
~~~

**Only when the value already equals `MAX_VALUE`** does adding one overflow:

~~~java
Math.incrementExact(Integer.MAX_VALUE); // ArithmeticException
Math.incrementExact(Long.MAX_VALUE);    // ArithmeticException
~~~

With a clearly typed `int`, the compiler selects the `int` overload; with `Long.MAX_VALUE`, it selects the `long` overload.

**The goal of incrementing by one is the same as `++`, but overflow reporting is completely different.** When sequential numbers must increase monotonically, wrapping back to a negative number at the limit can break ordering, lookups, or termination conditions.

Distinguish **type range** from **business limits**. For example, if a counter may only run up to 1000: `Math.incrementExact(1000)` still returns 1001 because it only enforces `int`/`long` limits, not the application's 1000 rule.

## 5. `Math.decrementExact` — decrementing by one and detecting underflow

Rule:

~~~java
int previous = Math.decrementExact(current);
long previousLong = Math.decrementExact(currentLong);
~~~

Examples:

~~~java
System.out.println(Math.decrementExact(41));
// 40

System.out.println(Math.decrementExact(0));
// -1

System.out.println(Math.decrementExact(Integer.MAX_VALUE));
// 2147483646
~~~

**Only when the value already equals `MIN_VALUE`** does subtracting one overflow:

~~~java
Math.decrementExact(Integer.MIN_VALUE); // ArithmeticException
Math.decrementExact(Long.MIN_VALUE);    // ArithmeticException
~~~

Compared to the **--** operator:

~~~java
int value = Integer.MIN_VALUE;
value--;
System.out.println(value);
// 2147483647
~~~

The `--` operator on integers can wrap around, whereas `decrementExact` rejects unrepresentable results.

**Use cases:** remaining stock counts, backward cursors, rollback counters, decreasing version numbers, or signed offsets. If business logic requires **non-negative** values, you must still validate separately: `decrementExact(0)` returning -1 is completely valid for `int`, though possibly invalid for your business rules.

## 6. `Math.negateExact` — negating sign and the `MIN_VALUE` trap

Mathematical negation is `a → -a`. For almost all `int`/`long` values, this is representable:

~~~java
System.out.println(Math.negateExact(41));
// -41

System.out.println(Math.negateExact(-41));
// 41

System.out.println(Math.negateExact(0));
// 0

System.out.println(Math.negateExact(Integer.MAX_VALUE));
// -2147483647
~~~

**The exception occurs specifically at `MIN_VALUE`** because the signed range is asymmetric:

~~~java
Math.negateExact(Integer.MIN_VALUE); // ArithmeticException
Math.negateExact(Long.MIN_VALUE);    // ArithmeticException
~~~

With ordinary integers, unary `-` does not report an error:

~~~java
int min = Integer.MIN_VALUE;
System.out.println(-min);
// -2147483648
~~~

That means the result remains negative, rather than the positive value a developer might expect.

**`Math.abs` is not an automatic solution to this trap**: `Math.abs(Integer.MIN_VALUE)` still returns `Integer.MIN_VALUE`, and `Math.abs(Long.MIN_VALUE)` still returns `Long.MIN_VALUE`. If business logic demands a non-negative value, handle `MIN_VALUE` explicitly or switch to a wider type/`BigInteger`.

**Do not confuse `negateExact` with Boolean logical negation.** It is solely for signed integers, not `!condition`.

## 7. `Math.toIntExact` — checked narrowing conversion

A `long` has a wider range than `int`. Ordinary casting:

~~~java
long value = 2147483648L;
int narrowed = (int) value;

System.out.println(narrowed);
// -2147483648
~~~

It merely keeps the lower bits per Java's narrowing rules without signaling that the value changed from the original `long`.

Replace with:

~~~java
int safe = Math.toIntExact(value);
// ArithmeticException if value is outside [Integer.MIN_VALUE, Integer.MAX_VALUE].
~~~

In-range cases:

~~~java
System.out.println(Math.toIntExact(0L));                 // 0
System.out.println(Math.toIntExact(-1L));                // -1
System.out.println(Math.toIntExact(2147483647L));       // 2147483647
System.out.println(Math.toIntExact(-2147483648L));      // -2147483648
~~~

Out-of-range cases:

~~~java
Math.toIntExact(2147483648L);   // ArithmeticException
Math.toIntExact(-2147483649L);  // ArithmeticException
Math.toIntExact(Long.MAX_VALUE);// ArithmeticException
Math.toIntExact(Long.MIN_VALUE);// ArithmeticException
~~~

**`toIntExact` does not require positive numbers**; it only requires the `long` value to be faithfully representable as an `int`. Negative values within range are valid. If the target API requires a non-negative index or length, enforce that domain check separately.

**`toIntExact` does not check memory limits either.** Even if `value` is 1,500,000,000 and converts to `int`, allocating an array of that size can still fail due to memory or array limits.

## 8. Overflow condition table: exactly where do errors throw?

| API | Normal input | Rejected boundary | Failure condition |
| --- | --- | --- | --- |
| `incrementExact(int)` | 7 → 8 | `Integer.MAX_VALUE` | `a + 1` exceeds `int` |
| `incrementExact(long)` | 7L → 8L | `Long.MAX_VALUE` | `a + 1` exceeds `long` |
| `decrementExact(int)` | 7 → 6 | `Integer.MIN_VALUE` | `a - 1` below `int` |
| `decrementExact(long)` | 7L → 6L | `Long.MIN_VALUE` | `a - 1` below `long` |
| `negateExact(int)` | -7 → 7 | `Integer.MIN_VALUE` | `-a` has no valid positive `int` |
| `negateExact(long)` | -7L → 7L | `Long.MIN_VALUE` | `-a` has no valid positive `long` |
| `toIntExact(long)` | 7L → 7 | `Integer.MAX_VALUE + 1L` or `MIN_VALUE - 1L` | Value outside `int` range |

In **all overflow cases in the table**, Java throws **ArithmeticException**. No value is returned from a failed call.

Do not assert the exact **message** of `ArithmeticException` against a fixed string. Messages like `"integer overflow"` or `"long overflow"` can vary across methods, implementations, and JDKs. Checking **exception type and caller state/outcome** is much more reliable.

**Distinguish pre-call errors:** if code unboxes a `null` `Integer` to call `incrementExact(int)`, a `NullPointerException` can occur before the method even starts; that is not an `ArithmeticException` from overflow.

## 9. Comparison with `++`, `--`, unary minus, and `(int)` cast

| Expression | Overflow check? | When out of range |
| --- | --- | --- |
| **x++**, **++x** | No | `int`/`long` wraps; also differs in expression return value |
| **x--**, **--x** | No | Wraps |
| **x + 1**, **x - 1** | No | Wraps when evaluated in bounded integer types |
| **-x** | No | For `MIN_VALUE`, result remains `MIN_VALUE` |
| **(int) longValue** | No | Narrowing keeps low bits; value may change |
| **Math.incrementExact(x)** | Yes | `ArithmeticException` at `MAX` |
| **Math.decrementExact(x)** | Yes | `ArithmeticException` at `MIN` |
| **Math.negateExact(x)** | Yes | `ArithmeticException` at `MIN` |
| **Math.toIntExact(longValue)** | Yes | `ArithmeticException` outside `int` |

`++` and `--` **mutate the variable**; `Math` methods return a result and **do not mutate their argument**:

~~~java
int original = 7;
int updated = Math.incrementExact(original);
System.out.println(original + " -> " + updated);
// 7 -> 8
~~~

If you want to update the variable, assign explicitly:

~~~java
original = Math.incrementExact(original);
~~~

**One benefit on failure:** if `incrementExact` throws `ArithmeticException` on the right-hand side, the assignment on that line does not complete, so the target variable retains its previous value in single-threaded code. However, this **does not mean read-and-assign is atomic** when multiple threads share the variable.

## 10. Expression typing: widening must happen before the operation

A subtle bug:

~~~java
long wrong = Integer.MAX_VALUE + 1;
System.out.println(wrong);
// -2147483648
~~~

Even though the target variable is **`long`**, both operands **Integer.MAX_VALUE** and **1** have type `int`. Java **computes the `int` addition first**, causing wrap-around; only then does it widen the already-wrong result to `long`.

Correct when you genuinely want to compute beyond `int`:

~~~java
long correct = (long) Integer.MAX_VALUE + 1L;
System.out.println(correct);
// 2147483648
~~~

Because one operand is `long` before the addition, the result is computed in `long` range.

When the final result must still be `int`, check narrowing:

~~~java
long nextLong = (long) Integer.MAX_VALUE + 1L;
int nextInt = Math.toIntExact(nextLong);
// ArithmeticException, not silently truncated to a negative number.
~~~

**Do not write `Math.toIntExact(Integer.MAX_VALUE + 1)` to detect overflow in `int` addition.** If the expression has already wrapped before the call, `toIntExact` only sees the `long` widened from the wrapped `int` value and cannot tell that the prior addition overflowed.

Instead, use **Math.addExact(Integer.MAX_VALUE, 1)** to detect overflow right at the `int` addition, or intentionally compute in `long` and then call `toIntExact`.

## 11. Composing operations and check order

Each `Math.*Exact` checks only **its own operation**. In multi-step expressions, protect every step that can overflow:

~~~java
long base = 2147483647L;
long next = Math.incrementExact(base);   // 2147483648L, valid in long.
int index = Math.toIntExact(next);       // ArithmeticException.
~~~

Conversely:

~~~java
int index = Math.incrementExact(Math.toIntExact(base));
// ArithmeticException at incrementExact because base equals Integer.MAX_VALUE.
~~~

Both reject the invalid `int` outcome, though the exception site and intermediate types differ.

**A final check cannot undo an earlier wrapped step:**

~~~java
long badIntermediate = Long.MAX_VALUE + 1L;
// Already wrapped to Long.MIN_VALUE.
int result = Math.toIntExact(badIntermediate);
// Still fails in this example, but does not pinpoint the failing long addition.
~~~

If an intermediate value wraps and happens to land back inside an acceptable range over multiple steps, a final check might **miss the initial error altogether**. Therefore, use **addExact/subtractExact/multiplyExact**, or switch to `BigInteger` when exact arithmetic beyond `long` is required.

**Rule:** determine each operand's type, the allowed range at every operation, and when type conversion occurs. Do not look only at the destination variable's type.

## 12. `ArithmeticException` is an error signal, not a sentinel value

These methods **do not saturate** at `MAX`/`MIN` and do not return a special sentinel like -1 on overflow. They **throw `ArithmeticException`**.

Example:

~~~java
try {
    int next = Math.incrementExact(current);
    // Runs only when next fits within int.
} catch (ArithmeticException overflow) {
    // Application policy: reject, return meaningful error, switch to wider type...
}
~~~

This is a snippet inside a method with `current` of type `int`.

**Do not automatically replace errors with 0 or `Integer.MAX_VALUE`** unless business rules explicitly define that behavior. A critical counter or data index may need to abort or alert rather than proceed with a bogus value.

Do not use exceptions as normal loop control when **business limits can be checked explicitly and are hit frequently**. For instance, if a state runs from 0 to 100, check the quota first, and use `Math.incrementExact` as a type-range safeguard where appropriate.

**Accurate classification:** `ArithmeticException` from `Math.*Exact` differs from **IllegalArgumentException**, where a value fits the type yet violates business rules, such as a negative index.

## 13. Application scenarios: counters, IDs, pagination, and data sizes

### Counters and sequences

~~~java
int nextSequence(int lastSequence) {
    return Math.incrementExact(lastSequence);
}
~~~

This illustrative method is valid when the sequence is bounded by `int` and overflow must fail. However, it does not guarantee **system-wide uniqueness**: if multiple processes generate IDs or sequences restart, separate storage/protocol synchronization is required.

### Loops near the max boundary

~~~java
int value = Integer.MAX_VALUE - 1;
value = Math.incrementExact(value);  // MAX, still valid.
// Next increment throws ArithmeticException.
~~~

If an index can reach `MAX` in a `for` loop, design the loop condition so it does not rely on **`i++`** wrapping back to negative numbers.

### Converting `long` sizes to `int`

Java APIs may provide a `long` size, offset, or count while a downstream API expects `int`:

~~~java
int checkedLength = Math.toIntExact(lengthLong);
~~~

**After converting, still validate** that `lengthLong` is non-negative and within data bounds or memory budgets. `Math.toIntExact(-1L)` returns `-1`, which is type-valid yet invalid as a length.

### Computing signed offsets/inverses

~~~java
long inverse = Math.negateExact(deltaLong);
~~~

If `deltaLong` equals `Long.MIN_VALUE`, no positive inverse fits in `long`; the application must fail or use `BigInteger`.

## 14. Complete Java 17+ program: all boundary cases

Create **`ExactMathDemo.java`**. The demo uses a **`Page` record** (Java 16+, valid on Java 17) to illustrate checked conversion of `long` into an `int` pair. `checkInt`/`checkLong` catch only **ArithmeticException** and print the exception name rather than its message so output remains stable.

~~~java
import java.util.function.IntSupplier;
import java.util.function.LongSupplier;

public class ExactMathDemo {
    record Page(int first, int last) { }

    static void checkInt(String label, IntSupplier operation) {
        try {
            System.out.println(label + ": " + operation.getAsInt());
        } catch (ArithmeticException ex) {
            System.out.println(label + ": ArithmeticException");
        }
    }

    static void checkLong(String label, LongSupplier operation) {
        try {
            System.out.println(label + ": " + operation.getAsLong());
        } catch (ArithmeticException ex) {
            System.out.println(label + ": ArithmeticException");
        }
    }

    static Page pageFromLong(long first, long last) {
        if (first < 0 || last < first) {
            throw new IllegalArgumentException("invalid range");
        }
        return new Page(Math.toIntExact(first), Math.toIntExact(last));
    }

    public static void main(String[] args) {
        int original = 7;
        int updated = Math.incrementExact(original);
        System.out.println("return, no mutation: " + original + " -> " + updated);

        checkInt("increment int 41", () -> Math.incrementExact(41));
        checkInt("increment int MAX", () -> Math.incrementExact(Integer.MAX_VALUE));
        checkLong("increment long MAX", () -> Math.incrementExact(Long.MAX_VALUE));
        checkInt("decrement int -41", () -> Math.decrementExact(-41));
        checkInt("decrement int MIN", () -> Math.decrementExact(Integer.MIN_VALUE));
        checkLong("decrement long MIN", () -> Math.decrementExact(Long.MIN_VALUE));
        checkInt("negate int -41", () -> Math.negateExact(-41));
        checkInt("negate int zero", () -> Math.negateExact(0));
        checkInt("negate int MIN", () -> Math.negateExact(Integer.MIN_VALUE));
        checkLong("negate long MIN", () -> Math.negateExact(Long.MIN_VALUE));
        checkInt("toIntExact 123456789L", () -> Math.toIntExact(123456789L));
        checkInt("toIntExact int MAX", () -> Math.toIntExact((long) Integer.MAX_VALUE));
        checkInt("toIntExact int MIN", () -> Math.toIntExact((long) Integer.MIN_VALUE));
        checkInt("toIntExact MAX+1", () -> Math.toIntExact((long) Integer.MAX_VALUE + 1L));
        checkInt("toIntExact MIN-1", () -> Math.toIntExact((long) Integer.MIN_VALUE - 1L));

        int wrapped = Integer.MAX_VALUE;
        wrapped++;
        System.out.println("plain ++ wraps: " + wrapped);
        long outside = (long) Integer.MAX_VALUE + 1L;
        System.out.println("plain (int) wraps: " + (int) outside);
        System.out.println("plain unary -MIN wraps: " + (-Integer.MIN_VALUE));

        System.out.println("valid page: " + pageFromLong(10L, 20L));
        try {
            System.out.println(pageFromLong(0L, (long) Integer.MAX_VALUE + 1L));
        } catch (ArithmeticException ex) {
            System.out.println("oversize page: ArithmeticException");
        }
        try {
            System.out.println(pageFromLong(-1L, 10L));
        } catch (IllegalArgumentException ex) {
            System.out.println("negative page: IllegalArgumentException");
        }
        long value = (long) Integer.MAX_VALUE;
        checkInt("checked long arithmetic then narrow",
                () -> Math.toIntExact(Math.incrementExact(value)));
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac ExactMathDemo.java
java ExactMathDemo
~~~

**Stdout verified with `javac --release 17` and executed successfully:**

~~~text
return, no mutation: 7 -> 8
increment int 41: 42
increment int MAX: ArithmeticException
increment long MAX: ArithmeticException
decrement int -41: -42
decrement int MIN: ArithmeticException
decrement long MIN: ArithmeticException
negate int -41: 41
negate int zero: 0
negate int MIN: ArithmeticException
negate long MIN: ArithmeticException
toIntExact 123456789L: 123456789
toIntExact int MAX: 2147483647
toIntExact int MIN: -2147483648
toIntExact MAX+1: ArithmeticException
toIntExact MIN-1: ArithmeticException
plain ++ wraps: -2147483648
plain (int) wraps: -2147483648
plain unary -MIN wraps: -2147483648
valid page: Page[first=10, last=20]
oversize page: ArithmeticException
negative page: IllegalArgumentException
checked long arithmetic then narrow: ArithmeticException
~~~

**Why does the test include both values and exceptions?**

- `incrementExact`/`decrementExact`/`negateExact` throw only at boundaries where no representable value exists.
- `toIntExact` accepts **both exact `int` endpoints** and rejects immediately outside them.
- The plain-operator examples illustrate silent wrapping/casting compared to the `Exact` APIs.
- `Page` checks **business rules first**, then narrows; oversized and negative errors produce distinct exception types.
- **return, no mutation** reminds us that `Math` methods do not modify the `original` variable.
- Each test catches only the single expected exception. It avoids asserting exception messages to stay JDK-independent.

## 15. Runnable Java 8: overflow-checked `AtomicInteger`/`AtomicLong` updates

When a counter variable is shared across multiple threads, `current = Math.incrementExact(current)` is not atomic: two threads can read the same old value and both write back, losing an increment.

**`AtomicInteger.updateAndGet(IntUnaryOperator)`** and **`AtomicLong.updateAndGet(LongUnaryOperator)`** are current APIs for functional updates. Pass the method reference **Math::incrementExact** or **Math::decrementExact** to combine atomic updates with overflow detection.

Create **`CheckedCounterJava8Demo.java`**:

~~~java
import java.math.BigInteger;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public class CheckedCounterJava8Demo {
    static void throwsArithmetic(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError("expected ArithmeticException for " + label);
        } catch (ArithmeticException expected) {
            System.out.println(label + ": ArithmeticException");
        }
    }

    public static void main(String[] args) {
        AtomicInteger counter = new AtomicInteger(Integer.MAX_VALUE - 1);
        System.out.println("atomic next: " +
                counter.updateAndGet(Math::incrementExact));
        throwsArithmetic("atomic overflow", () ->
                counter.updateAndGet(Math::incrementExact));
        System.out.println("counter kept: " + counter.get());

        AtomicLong remaining = new AtomicLong(Long.MIN_VALUE + 1);
        System.out.println("atomic decrement: " +
                remaining.updateAndGet(Math::decrementExact));
        throwsArithmetic("atomic underflow", () ->
                remaining.updateAndGet(Math::decrementExact));
        System.out.println("remaining kept: " + remaining.get());

        int[] values = {0, 1, -1, 41, Integer.MIN_VALUE + 1, Integer.MAX_VALUE - 1};
        boolean reversible = true;
        for (int value : values) {
            reversible &= Math.decrementExact(Math.incrementExact(value)) == value;
            reversible &= Math.incrementExact(Math.decrementExact(value)) == value;
        }
        System.out.println("round trip in safe range: " + reversible);

        System.out.println("big integer beyond long: " +
                BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE));
        throwsArithmetic("big integer narrow",
                () -> BigInteger.valueOf(Integer.MAX_VALUE)
                        .add(BigInteger.ONE).intValueExact());
        System.out.println("min can narrow: " +
                Math.toIntExact((long) Integer.MIN_VALUE));
    }
}
~~~

To run on a modern JDK targeting Java 8:

~~~bash
javac --release 8 CheckedCounterJava8Demo.java
java CheckedCounterJava8Demo
~~~

**Stdout verified when compiled with `javac --release 8`:**

~~~text
atomic next: 2147483647
atomic overflow: ArithmeticException
counter kept: 2147483647
atomic decrement: -9223372036854775808
atomic underflow: ArithmeticException
remaining kept: -9223372036854775808
round trip in safe range: true
big integer beyond long: 9223372036854775808
big integer narrow: ArithmeticException
min can narrow: -2147483648
~~~

**Two facts about `AtomicInteger`/`AtomicLong`:**

1. **updateAndGet** may invoke the update function multiple times under contention, so the function must be **side-effect-free**. `Math.incrementExact` and `Math.decrementExact` are pure functions and fit well.
2. When an `updateAndGet` call using an `exact` function throws `ArithmeticException` from the current value, that computation **does not write the overflowed value**. The demo shows `counter` stays at `MAX` and `remaining` stays at `MIN` after the rejected increment/decrement. In a real program with concurrent writers, another writer could update the value independently afterward; do not mistake the exception for a system-wide locking transaction.

**Comparison:** ordinary `AtomicInteger.incrementAndGet()` **does not throw `ArithmeticException` on overflow**; it can wrap. When overflow must be rejected, choose `updateAndGet` with an `exact` function and an appropriate error policy.

## 16. When to use `int`, `long`, and `BigInteger`?

Three selection tiers:

**int:** numbers to process are guaranteed to fit within signed 32-bit range; use `exact` methods to detect exceeding bounds.

**long:** if `int` is too small for the computation, start with `long` and use `exact` `long` operations if `long` itself still risks overflow.

**BigInteger:** if the mathematical range can exceed 64-bit signed, `BigInteger` supports arbitrary-precision integers within resource limits.

~~~java
BigInteger bigger = BigInteger.valueOf(Long.MAX_VALUE)
        .add(BigInteger.ONE);

System.out.println(bigger);
// 9223372036854775808
~~~

`BigInteger` is immutable; `add` returns a new object without modifying the existing one. It provides **intValueExact()** and **longValueExact()** to convert back to primitives **with loss-of-value checks**, useful when prior logic used `BigInteger`.

~~~java
int narrowed = bigger.intValueExact();
// ArithmeticException: value exceeds int.
~~~

**Do not treat `BigInteger` as free:** it incurs allocation, memory, and compute overhead, and still requires input limits to guard against resource exhaustion.

**If the data represents money or decimals needing exact scale**, consider `BigDecimal` with appropriate scale/rounding rules; the four `Math` methods studied here are **integer** arithmetic, not a general currency-handling mechanism.

## 17. Building systematic boundary tests

At a minimum, include these cases:

| Method | Valid cases to test | Invalid cases to test |
| --- | --- | --- |
| `incrementExact(int)` | `MIN`, `-1`, `0`, `MAX-1` | `MAX` |
| `incrementExact(long)` | `MIN`, `-1L`, `0L`, `MAX-1` | `MAX` |
| `decrementExact(int)` | `MIN+1`, `0`, `1`, `MAX` | `MIN` |
| `decrementExact(long)` | `MIN+1`, `0L`, `1L`, `MAX` | `MIN` |
| `negateExact(int)` | `0`, `1`, `-1`, `MAX`, `MIN+1` | `MIN` |
| `negateExact(long)` | `0L`, `1L`, `-1L`, `MAX`, `MIN+1` | `MIN` |
| `toIntExact(long)` | `(long)MIN`, `-1L`, `0L`, `(long)MAX` | `MIN-1L`, `MAX+1L`, `Long.MIN/MAX` |

**Check both return values and exception types**. For calls around stateful objects, also verify that state is not corrupted when an `exact` operation fails.

### Testing an inverse property in the safe range

~~~java
int[] samples = {0, 1, -1, 41, Integer.MIN_VALUE + 1, Integer.MAX_VALUE - 1};
for (int n : samples) {
    assert Math.decrementExact(Math.incrementExact(n)) == n;
    assert Math.incrementExact(Math.decrementExact(n)) == n;
}
~~~

This is an illustrative snippet inside a method; Java's **`assert`** is disabled by default unless **`-ea`** is passed. The Java 8 program in section 15 uses boolean comparisons and prints results so it does not depend on assertions being enabled.

**Do not apply the inverse property at invalid boundaries**: `increment(MAX)` and `decrement(MIN)` intentionally throw exceptions. A property test must restrict inputs to the valid domain of the transformation.

### JUnit 5 style error assertions (illustrative)

~~~java
assertThrows(ArithmeticException.class,
        () -> Math.incrementExact(Integer.MAX_VALUE));
assertEquals(Integer.MIN_VALUE,
        Math.toIntExact((long) Integer.MIN_VALUE));
~~~

This snippet **runs only in a project with JUnit Jupiter**, with static imports from `Assertions`; it is not standalone Java SE. Using JUnit 5 is optional for modern test suites and does not substitute for proper boundary verification.

## 18. Common design mistakes

1. **Using `++`/`--` and assuming Java throws on overflow.** Plain integers wrap.
2. **Thinking `Math.incrementExact(x)` mutates `x`.** The method returns a result that must be explicitly assigned.
3. **Treating `Math.toIntExact(long)` as a truncating cast.** It throws `ArithmeticException` if the `long` is outside `int`.
4. **Calling `Math.toIntExact` after an expression has already overflowed `int`/`long`.** The input may already be corrupted; check every step.
5. **Assuming `Integer.MIN_VALUE` has a positive `int` counterpart.** Negating `MIN` is unrepresentable in the same type.
6. **Using `Math.abs(MIN_VALUE)` as a positive absolute value.** The result stays negative at the boundary.
7. **Testing only `MAX` and skipping `MIN`.** `decrementExact`, `negateExact`, and `toIntExact` need the negative side tested too.
8. **Relying on `ArithmeticException` message text.** Assert only exception type and semantics.
9. **Equating overflow checking with domain validation.** `Math.decrementExact(0)` is type-valid; negative counts may still violate business rules.
10. **Believing `(long) result` always avoids overflow.** If the initial operands are `int`, overflow occurs before widening.
11. **Using an `int` literal without the `L` suffix where `long` is needed**, or misunderstanding operator promotion.
12. **Thinking exact math makes read-assign on a shared variable atomic.** No such concurrency guarantee exists.
13. **Thinking `AtomicInteger.incrementAndGet` checks overflow.** It can wrap.
14. **Putting side effects inside an `updateAndGet` function.** The function can be retried under CAS contention.
15. **Blindly retrying `ArithmeticException` in an infinite loop.** A value stuck at the boundary will not change unless another policy intervenes.
16. **Converting `long` to `int` before checking business bounds.** After narrowing, original value information can be lost if cast.
17. **Assuming `toIntExact` guarantees a valid array index.** You must still check non-negativity and `< array.length`.
18. **Using exact methods for `float`/`double`.** These four methods apply only to `int`/`long`; `float`/`double` follow different rules.
19. **Thinking `ArithmeticException` is a checked exception.** It is a `RuntimeException`; callers are not forced to declare `throws`, yet still need a handling policy.
20. **Failing to distinguish `int`/`long` overloads.** Argument types determine which overload is called.
21. **Doing `BigInteger` math and narrowing with `intValue()` instead of `intValueExact()` when data loss is forbidden.**
22. **Treating overflow detection as validation for all business errors.** It only checks type representability.

## 19. Data from parsing, APIs, or databases

Suppose an API sends a quantity as text:

~~~java
long parsed = Long.parseLong(raw);
int quantity = Math.toIntExact(parsed);
if (quantity < 0) {
    throw new IllegalArgumentException("quantity must be non-negative");
}
~~~

This snippet sits inside a method with a `raw` variable. **`Long.parseLong`** can throw **`NumberFormatException`** if the text is not a valid number or exceeds `long`. **`Math.toIntExact`** can throw `ArithmeticException` when a valid `long` exceeds `int`. The **domain check** catches type-valid negative numbers that violate rules.

Do not catch all three together and return a default like 0 unless the API explicitly specifies that policy.

When data comes from SQL `COUNT` or file sizes represented as `long`, determine:

- Keep **`long`** when the API can accept it.
- Narrow only when the receiver strictly requires `int` and the value has been validated.
- If counts can exceed `Long.MAX_VALUE`, choose another model/type; do not expect an `exact` method to widen types automatically.

**When results feed pagination:** also check `start`/`end`, non-negativity, `end >= start`, page size limits, and that indices stay within actual collection bounds. `Math.toIntExact` is only one small line of defense.

## 20. Streams, lambdas, and when `ArithmeticException` occurs

A pipeline using `long` and converting to `int`:

~~~java
int[] values = LongStream.of(1L, 2L, (long) Integer.MAX_VALUE + 1L)
        .mapToInt(Math::toIntExact)
        .toArray();
// ArithmeticException when the terminal operation consumes the out-of-range value.
~~~

This snippet imports **java.util.stream.LongStream**. Like other intermediate `Stream` operations, `mapToInt` builds a pipeline; values are not processed until the terminal operation pulls them. If the source contains an out-of-range value, converting that element triggers `ArithmeticException` during consumption.

**No "partially succeeded `int[]` result" is returned** from `toArray` when an exception occurs. If the pipeline performed external side effects such as DB writes, side effects prior to the failure may remain: an explicit rollback/transaction policy is needed.

With `Stream<Integer>`, `Math::incrementExact` works via unboxing/boxing, but you must account for generics and `null`. If a `null` element is unboxed to `int`, `NullPointerException` happens before `Math.incrementExact` runs, rather than `ArithmeticException` from overflow.

In parallel streams, an exception may occur on another worker thread and propagate to the terminal operation; do not rely on failure order as a business contract.

## 21. Notes on integers, signs, and other operations

**`Math.addExact`, `subtractExact`, and `multiplyExact`** are also active members of checked integer arithmetic. When calculations involve more than one operation, combining these methods protects intermediate steps.

Example calculating remaining capacity:

~~~java
int capacity = 100;
int used = 40;
int remaining = Math.subtractExact(capacity, used);
// 60
~~~

**However, `Math.subtractExact` does not know that `capacity >= used`.** If `used=150`, the result -50 still fits in `int` and does not overflow. Domain rules remain necessary.

Interestingly, negative **Integer.MIN_VALUE** has no symmetric positive counterpart in `int`; yet **(long) Integer.MIN_VALUE** can be negated safely:

~~~java
long positiveMagnitude = Math.negateExact((long) Integer.MIN_VALUE);
System.out.println(positiveMagnitude);
// 2147483648
~~~

Here we **widened to `long` before negating**. That differs from `Math.negateExact(Integer.MIN_VALUE)`, which selects the `int` overload and throws `ArithmeticException`.

**When reading code:** check cast order and operand types in every expression. These are often subtler sources of bugs than the `Math.*Exact` call itself.

## 22. Self-practice questions and answers

**1.** What does `Math.incrementExact(Integer.MAX_VALUE)` return? — **Nothing**; it throws `ArithmeticException`.

**2.** Does `Math.incrementExact(Long.MAX_VALUE)` automatically convert to `BigInteger`? — **No**; it throws `ArithmeticException`.

**3.** Does `Math.decrementExact(Integer.MIN_VALUE)` yield `Integer.MAX_VALUE` like `--`? — **No**; it throws `ArithmeticException`.

**4.** Does `Math.decrementExact(0)` report an error? — **No**, it returns `-1`. Whether negative values are business-valid is a separate check.

**5.** What do `Math.negateExact(-5)` and `Math.negateExact(0)` return? — **5 and 0**.

**6.** Why does `Math.negateExact(Integer.MIN_VALUE)` fail? — The value `2,147,483,648` does not fit in a signed `int`.

**7.** Is `Math.toIntExact((long) Integer.MAX_VALUE)` valid? — **Yes**, it returns `Integer.MAX_VALUE`.

**8.** What about `Math.toIntExact((long) Integer.MAX_VALUE+1L)`? — **`ArithmeticException`**, because it exceeds the `int` boundary.

**9.** Does `Math.toIntExact(-1L)` fail because it is negative? — **No**, it returns `-1`. The method does not validate array index constraints.

**10.** After `int y=Math.incrementExact(x)`, does `x` change? — **No**, unless you assign the result back to `x`.

**11.** Why can `long a=Integer.MAX_VALUE+1` become negative? — The addition of two `int`s runs and overflows before the result is widened to `long`.

**12.** Does casting `(int)` on an out-of-range `long` throw `ArithmeticException`? — **No**; bits can be silently truncated.

**13.** Is `AtomicInteger.incrementAndGet` overflow-protected like `Math.incrementExact`? — **No**; use `updateAndGet(Math::incrementExact)` with an error policy if needed.

**14.** Why shouldn't an `updateAndGet` lambda send emails? — The update function may be retried under contention, repeating side effects.

**15.** Does `Math.abs(Integer.MIN_VALUE)` guarantee a non-negative value? — **No**; the `MIN_VALUE` trap remains.

**16.** What should you do when integers need to exceed `Long.MAX_VALUE`? — Consider `BigInteger`, enforce resource limits, and use `intValueExact`/`longValueExact` when converting back to primitives.

**17.** Is `Math.incrementExact` on a shared `int` automatically atomic? — **No**; it is a pure computation and needs atomic/synchronization primitives when multiple threads update it.

**18.** Should you test only 0 and 1? — **No**; test `MAX`/`MIN`, boundary neighbors, and out-of-range narrowing cases.

## 23. Production adoption checklist

**Types:** identify whether sources are `int` or `long`; if results can exceed the current type, widen **before** the operation; if `long` is still insufficient, use `BigInteger`.

**Overflow policy:** if wrapping is disallowed, use `Math.*Exact` at **every step with overflow risk**, not only at the end of a pipeline.

**Narrowing:** use `toIntExact` when `long → int` must preserve exact value; add checks for non-negativity, bounds, memory limits, and business policy.

**Exception handling:** `ArithmeticException` signals an unrepresentable result; never swallow it or substitute arbitrary defaults. If an API requires error codes, translate deliberately at the right boundary.

**Concurrency:** never treat `x=Math.incrementExact(x)` as atomic; use `AtomicInteger`/`AtomicLong.updateAndGet` with pure functions or explicit synchronization by design.

**Tests:** cover `MIN`/`MAX`, `MIN±1`/`MAX±1`, valid negative results, argument immutability, multi-step composition, plain-operator wrapping, state preservation after failure, and thread contention.

**External input:** separate parsing errors, overflow, and domain validation; do not lump them into a single error category.

**Operational monitoring:** overflow on counters or IDs is often a signal to evolve the schema or ID-allocation strategy; do not keep issuing wrapped IDs without assessing impact.

## 24. Summary and maintained official documentation

**Must-remember points:**

1. **incrementExact** adds 1; fails at `MAX` of `int`/`long`.
2. **decrementExact** subtracts 1; fails at `MIN` of `int`/`long`.
3. **negateExact** negates sign; fails at `MIN` because no positive counterpart exists in the same type.
4. **toIntExact(long)** converts to `int` only when the value lies between `Integer.MIN_VALUE` and `Integer.MAX_VALUE`.
5. All four **throw `ArithmeticException`** on overflow instead of wrapping silently.
6. The operations **do not mutate variables**; assignments must be written explicitly.
7. **`++`/`--`, unary `-`, and `(int)long`** do not provide checked overflow guarantees.
8. **Never let an expression wrap before calling `toIntExact`**; protect intermediate operations.
9. **Domain validation is separate** from type-range checking.
10. **Do not confuse exact math with thread-safe updates**; atomic updates require separate concurrency mechanisms.
11. **Keep `long` where feasible**, or use `BigInteger` when ranges wider than 64 bits are needed.
12. **Test both positive and negative boundaries thoroughly**, without relying on exception message text.

**Oracle Java SE 26 sources (verified signatures, overflow conditions, and `Since: 1.8`):**

- **Math** — `incrementExact`, `decrementExact`, `negateExact`, `toIntExact`, and `addExact`/`subtractExact`/`multiplyExact`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html
- **Integer** — `MIN_VALUE` and `MAX_VALUE`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Integer.html
- **Long** — signed 64-bit range: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Long.html
- **ArithmeticException** — `RuntimeException` for exceptional arithmetic conditions: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ArithmeticException.html
- **BigInteger** — arbitrary-precision integer arithmetic and `intValueExact`/`longValueExact`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/math/BigInteger.html
- **AtomicInteger** — `updateAndGet` and re-invocable functions: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html
- **AtomicLong** — `updateAndGet` for `long`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html
- **Java Language Specification, §4.2.2** — integer type semantics and overflow: https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.2.2

**Versions:** All four `Math` methods covered here **have existed since Java 8 (Since: 1.8)** and remain documented by Oracle in Java 26; no legacy APIs are used. The primary demo uses `record`, requiring Java 17+; the second demo compiles targeting Java 8 using only Java 8-compatible APIs.

**Conclusion:** choose `Math.*Exact` when correctness and overflow detection matter more than silently accepting wrapped values; choose `toIntExact` when `long → int` conversion must preserve exact values. Correctness still requires checking every step, operand types, business limits, and application-level concurrency safety.
