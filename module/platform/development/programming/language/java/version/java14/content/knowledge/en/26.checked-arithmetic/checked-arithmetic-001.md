# `StrictMath` `incrementExact` Additions — Checked Arithmetic

> **Context:** Java 14 → **Checked arithmetic** → **`StrictMath` `incrementExact` additions**. Since **Java 14**, `java.lang.StrictMath` has two overloads: `incrementExact(int)` and `incrementExact(long)`. They add exactly **1** to a signed integer, but **throw `ArithmeticException` if the addition exceeds the range of the return type itself**. These overloads still exist in modern Java (e.g., JDK 17/21/25) and are **not preview/legacy APIs**. This lesson prefers JDK 17+ for learning and usage; there is no need to reinstall the older JDK 14.

## 1. Learning objectives

After this lesson, you should be able to:

1. Accurately describe the signatures, parameter types, return types, and throw conditions of the two `StrictMath.incrementExact` overloads.
2. Explain why `int + 1`, `long + 1`, and `++` **do not automatically report integer overflow**, whereas `incrementExact` does.
3. Check the boundaries `Integer.MAX_VALUE` and `Long.MAX_VALUE`, and distinguish them from `MIN_VALUE`.
4. Compare `StrictMath.incrementExact` with `Math.incrementExact` (available since Java 8) without attributing false differences in algorithm or precision.
5. Understand overload resolution by argument type, **numeric promotion**, widening, and the risk of narrowing casts after overflow checking.
6. Choose `int`, `long`, `BigInteger`, or modulo/saturating business logic appropriate for the data domain.
7. Apply it to counters, version/sequence numbers, and data transformations requiring **fail-fast** behavior; keep state unchanged if overflow checking fails.
8. Distinguish **overflow checking** from **atomic update/thread safety** when multiple threads increment a counter concurrently.
9. Write boundary tests and deterministic stdout tests on Java 17+, without matching JVM exception message text.
10. Recognize common mistakes: ignoring exceptions, incrementing after narrowing a type, confusing `Math` with `StrictMath`, and misusing exact arithmetic for counters that intentionally wrap around.

## 2. Why is integer overflow dangerous?

Java's two signed integer types `int` and `long` have fixed limits:

| Type | Bits | Minimum value | Maximum value |
| --- | ---: | ---: | ---: |
| `int` | 32 | `-2_147_483_648` | `2_147_483_647` |
| `long` | 64 | `-9_223_372_036_854_775_808L` | `9_223_372_036_854_775_807L` |

According to the Java Language Specification, primitive integers use **two's complement** representation. When integer addition or division cannot represent the exact result in the target type (for example, `Integer.MAX_VALUE + 1`), the ordinary addition operator **does not automatically throw `ArithmeticException` for overflow**. The value can **wrap around**, resulting in an unexpected negative number.

Conceptual example:

~~~java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;   // -2147483648, NO automatic error reported
~~~

This is a **code snippet**, not a complete program.

Real-world consequences can be severe if `wrapped` is used as:

- Increasing sequence numbers, quota counters, or IDs that must only be positive.
- Data/buffer sizes, index positions, or offsets.
- Resource limit checks or monetary amounts in integer units.
- A calculation producing a new version of an object/record.
- A `value >= 0` check after incrementing, once the program has lost monotonicity.

**Note:** integer division has its own failure cases, and floating-point arithmetic follows different rules; this lesson **only examines incrementing `int`/`long` by one**.

## 3. The exact API of `StrictMath.incrementExact`

Two overloads added in Java 14:

~~~java
public static int incrementExact(int a)
public static long incrementExact(long a)
~~~

They belong to `java.lang.StrictMath`, requiring no import because `java.lang` is implicitly imported by Java. Direct usage:

~~~java
int nextInt = StrictMath.incrementExact(41);
long nextLong = StrictMath.incrementExact(41L);
~~~

This is a **code snippet** placed inside a method.

API contract:

| Argument | When does it succeed? | Success result | When does it throw? |
| --- | --- | --- | --- |
| `int a` | `a < Integer.MAX_VALUE` | `a + 1` as `int` | **Only when `a == Integer.MAX_VALUE`** |
| `long a` | `a < Long.MAX_VALUE` | `a + 1L` as `long` | **Only when `a == Long.MAX_VALUE`** |

On overflow, the API throws **`java.lang.ArithmeticException`**. There is no return value from a failed call. Enabling `-ea` or any special JVM flag is not required; this check is a **runtime contract of the method**, not an `assert`.

### Easily confused boundaries

- `StrictMath.incrementExact(Integer.MIN_VALUE)` is **valid** and returns `Integer.MIN_VALUE + 1`.
- `StrictMath.incrementExact(-1)` returns `0`.
- `StrictMath.incrementExact(0)` returns `1`.
- `StrictMath.incrementExact(Integer.MAX_VALUE - 1)` returns `Integer.MAX_VALUE` accurately.
- Only `StrictMath.incrementExact(Integer.MAX_VALUE)` overflows for the `int` overload.
- The same rule applies to `long`: only `Long.MAX_VALUE` causes the `long` overload to throw `ArithmeticException`.

**Do not confuse increment with decrement:** `decrementExact` overflows when the argument is **MIN_VALUE**, whereas `incrementExact` only overflows at **MAX_VALUE**.

### Not a floating-point version

There is no `incrementExact(double)` or `incrementExact(float)` overload. This method **does not** support `NaN`, `Infinity`, rounding modes, `BigDecimal`, or IEEE-754 values. The class name `StrictMath` does not change the **exact integer arithmetic** nature of these two overloads.

## 4. Why is this a "Java 14 addition"?

According to the official Javadoc:

| API | Available since | Notes |
| --- | --- | --- |
| `Math.incrementExact(int)` | **Java 8** | Increments `int`, throws on overflow. |
| `Math.incrementExact(long)` | **Java 8** | Increments `long`, throws on overflow. |
| `StrictMath.incrementExact(int)` | **Java 14** | Adds the corresponding API to `StrictMath`. |
| `StrictMath.incrementExact(long)` | **Java 14** | Adds the corresponding API to `StrictMath`. |
| `StrictMath.decrementExact(int/long)` | **Java 14** | Decrements by exactly one; related overload, not the main topic. |
| `StrictMath.negateExact(int/long)` | **Java 14** | Negates exactly; related overload, not the main topic. |

Key takeaway: **Java 14 was not when Java first introduced `incrementExact`**. `Math.incrementExact` already appeared in Java 8; what is new in this lesson is **adding the two equivalent overloads to `StrictMath`**.

### How does `StrictMath` differ from `Math` here?

Some floating-point functions in `StrictMath` have special requirements regarding algorithmic consistency and reproducibility. However, **for exact integer increment `incrementExact`**, both `Math.incrementExact` and `StrictMath.incrementExact` share the **same result and overflow contract**. There is no "higher precision" when calling the `StrictMath` version for `int`/`long`.

The specification guarantees:

~~~java
StrictMath.incrementExact(10) == Math.incrementExact(10)
~~~

on all arguments that do not cause overflow. When the argument is the `MAX_VALUE` limit, both must throw `ArithmeticException`. Do not rely on **identical exception message text** or assume the performance of the two APIs always differs; that is not part of a business contract.

### Source compatibility with older Java

~~~bash
javac --release 17 ExactIncrementBasicsDemo.java
java ExactIncrementBasicsDemo
~~~

The `StrictMath` overloads can be used because target 17 is **newer than 14**. If a project truly must compile with `--release 11`, `StrictMath.incrementExact` does not yet exist in the target API; use `Math.incrementExact` if Java 8+ compatibility is required.

**Do not use reflection, copied methods, or preview flags** to "backport" `StrictMath.incrementExact` to an older JDK runtime. Choose the API according to the **product's minimum Java version**.

## 5. Standalone example 1 — Normal and boundary values

Create the file **`ExactIncrementBasicsDemo.java`**:

~~~java
public class ExactIncrementBasicsDemo {
    public static void main(String[] args) {
        System.out.println("int 41 -> " +
                StrictMath.incrementExact(41));
        System.out.println("int -1 -> " +
                StrictMath.incrementExact(-1));
        System.out.println("int max-1 -> " +
                StrictMath.incrementExact(Integer.MAX_VALUE - 1));

        System.out.println("long 41 -> " +
                StrictMath.incrementExact(41L));
        System.out.println("long max-1 -> " +
                StrictMath.incrementExact(Long.MAX_VALUE - 1));

        try {
            StrictMath.incrementExact(Integer.MAX_VALUE);
        } catch (ArithmeticException expected) {
            System.out.println("int overflow detected");
        }

        try {
            StrictMath.incrementExact(Long.MAX_VALUE);
        } catch (ArithmeticException expected) {
            System.out.println("long overflow detected");
        }
    }
}
~~~

Compile/run with JDK 17+:

~~~bash
javac --release 17 ExactIncrementBasicsDemo.java
java ExactIncrementBasicsDemo
~~~

**Exact stdout:**

~~~text
int 41 -> 42
int -1 -> 0
int max-1 -> 2147483647
long 41 -> 42
long max-1 -> 9223372036854775807
int overflow detected
long overflow detected
~~~

Explanation:

1. `41` is an `int` literal; Java selects the `incrementExact(int)` overload.
2. `41L` is a `long` literal; Java selects the `incrementExact(long)` overload.
3. `MAX_VALUE - 1` can still be incremented to `MAX_VALUE`; **the next increment** overflows.
4. When the overflow check fails, the exception is caught and a stable program-controlled string is printed.
5. The demo **does not match `ArithmeticException.getMessage()` verbatim**, because the message is an implementation detail and should not be used as golden output.

**Do not leave a catch block in a real application just to print "overflow" and continue as if nothing failed.** Each business domain needs a clear policy: reject the operation, use a wider type, or report that the sequence is exhausted.

## 6. Comparison with `++`, `+1`, and `+=1`

All of the following increment by one, but they **differ in their overflow contract**:

| Syntax | Detects overflow automatically? | Example from `Integer.MAX_VALUE` |
| --- | --- | --- |
| `value++` | No | Wraps to `Integer.MIN_VALUE` |
| `++value` | No | Wraps to `Integer.MIN_VALUE` |
| `value += 1` | No | Wraps to `Integer.MIN_VALUE` |
| `value = value + 1` | No | Wraps to `Integer.MIN_VALUE` |
| `StrictMath.incrementExact(value)` | **Yes** | Throws `ArithmeticException` |
| `Math.incrementExact(value)` | **Yes** | Throws `ArithmeticException` |
| `Math.addExact(value, 1)` | **Yes** | Throws `ArithmeticException` |

Besides the overflow difference, prefix/postfix `++` differs in the **expression value** within compound code. `incrementExact` returns the **new value** without **mutating the input variable**; you must assign the result if you want to update it.

Example:

~~~java
int current = 10;
int next = StrictMath.incrementExact(current);
// current is still 10; next is 11
~~~

This is a code snippet; do not expect the method to modify `current` in place.

### Standalone example 2 — Wraparound and explicit error

Create the file **`WrapVersusExactDemo.java`**:

~~~java
public class WrapVersusExactDemo {
    public static void main(String[] args) {
        int max = Integer.MAX_VALUE;

        System.out.println("plain=" + (max + 1));

        try {
            StrictMath.incrementExact(max);
        } catch (ArithmeticException expected) {
            System.out.println("checked=overflow");
        }

        long castAfter = (long) (max + 1);
        long castBefore = ((long) max) + 1;

        System.out.println("after-cast=" + castAfter);
        System.out.println("before-cast=" + castBefore);
    }
}
~~~

Run:

~~~bash
javac --release 17 WrapVersusExactDemo.java
java WrapVersusExactDemo
~~~

**Exact stdout:**

~~~text
plain=-2147483648
checked=overflow
after-cast=-2147483648
before-cast=2147483648
~~~

Explanation:

- `max + 1` performs **`int`** addition, overflowing before any other step.
- `(long) (max + 1)` only **widens an already overflowed value**, which does not fix the bug.
- `((long) max) + 1` converts to `long` **before the addition**, providing enough room for `2147483648`.
- `StrictMath.incrementExact(max)` keeps the `int` type, so it **throws** rather than silently promoting the return type to `long`.

**Rule:** choose a sufficiently wide type before computing; if still constrained to a fixed type, use exact arithmetic to detect overflow.

## 7. Overload resolution and numeric promotion

`StrictMath.incrementExact` has exactly two overloads (`int` and `long`), so selection depends on the expression type at the call site:

| Expression | Argument type | Overload called | Return type |
| --- | --- | --- | --- |
| `StrictMath.incrementExact(5)` | `int` | `incrementExact(int)` | `int` |
| `StrictMath.incrementExact(5L)` | `long` | `incrementExact(long)` | `long` |
| `StrictMath.incrementExact((long) 5)` | `long` | `incrementExact(long)` | `long` |
| `StrictMath.incrementExact(Integer.MAX_VALUE)` | `int` | `incrementExact(int)` | Throws |
| `StrictMath.incrementExact((long) Integer.MAX_VALUE)` | `long` | `incrementExact(long)` | `long` (2147483648) |
| `byte b = 127; StrictMath.incrementExact(b)` | `byte` widened to `int` | `incrementExact(int)` | `int` (128) |
| `short s = 32767; StrictMath.incrementExact(s)` | `short` widened to `int` | `incrementExact(int)` | `int` (32768) |

The snippets using `byte b` and `short s` are **statements inside a method**, not standalone Java files.

### Warning on casting after exact arithmetic

~~~java
byte b = Byte.MAX_VALUE;
int correct = StrictMath.incrementExact(b);      // 128
byte wrong = (byte) StrictMath.incrementExact(b); // -128 due to narrowing!
~~~

`StrictMath.incrementExact(b)` **does not overflow `int`**. However, the subsequent `(byte)` cast **narrows the type and wraps** without throwing an exception. Therefore, overflow checking must apply to the **target business type**, not just an intermediate type.

For converting `long` to `int`, you can use `Math.toIntExact(longValue)` or `StrictMath.toIntExact(longValue)` (both still current) to detect values not representable as `int`. For `byte`/`short`, you must check the range manually or use a domain-appropriate solution.

### Boxing and `null`

~~~java
Integer wrapped = null;
// StrictMath.incrementExact(wrapped) will fail when unboxing null.
~~~

This snippet intentionally illustrates the risk: passing a wrapper `Integer` holding `null` fails during **unboxing**, not overflow. `incrementExact` does not replace input validity/non-null checks.

## 8. When to use `StrictMath.incrementExact` in applications?

Suitable cases:

- **Finite-domain sequences/counters**: values must increase monotonically and overflow is a serious error.
- **Computing start points or limits** of a data segment, provided the type is wide enough.
- **Replacing `value++` in error-sensitive areas**: ensuring no silent transition from the largest positive integer to a negative one.
- **Validation in batch transformations**: wanting to detect an element that cannot be incremented before committing the entire new dataset.
- **Generating version numbers**: if the version is already at MAX, the business logic must reject rather than issue a negative version.

However, `incrementExact` **does not automatically**:

- Ensure values stay positive or within a **domain limit** smaller than `MAX_VALUE`.
- Guarantee non-duplicate IDs across **multiple processes, nodes, or database transactions**.
- Guarantee atomicity across multiple threads.
- Roll back database transactions or I/O that occurred before the exception.
- Switch to `long`/`BigInteger` when `int` overflows.
- Provide a "saturate at MAX" or "wrap modulo N" policy.

**Business example:** if a counter tracks at most 100 available seats, incrementing 100 to 101 is completely valid according to `StrictMath.incrementExact(int)` because it **does not overflow `int`**. You still need `if (value >= 100) throw ...` if 100 is the business limit.

## 9. Standalone example 3 — Counter that rejects overflow and preserves state

Create the file **`CheckedSequenceDemo.java`**:

~~~java
public class CheckedSequenceDemo {
    static final class Sequence {
        private int current;

        Sequence(int initial) {
            this.current = initial;
        }

        synchronized int next() {
            int candidate = StrictMath.incrementExact(current);
            current = candidate;
            return current;
        }

        synchronized int current() {
            return current;
        }
    }

    public static void main(String[] args) {
        Sequence ids = new Sequence(Integer.MAX_VALUE - 1);

        System.out.println("next=" + ids.next());

        try {
            ids.next();
        } catch (ArithmeticException expected) {
            System.out.println("sequence exhausted");
        }

        System.out.println("current=" + ids.current());
    }
}
~~~

Run:

~~~bash
javac --release 17 CheckedSequenceDemo.java
java CheckedSequenceDemo
~~~

**Exact stdout:**

~~~text
next=2147483647
sequence exhausted
current=2147483647
~~~

Mechanism:

1. `current` starts at `Integer.MAX_VALUE - 1`.
2. `StrictMath.incrementExact(current)` succeeds, assigns `MAX_VALUE` to `candidate`, and only then updates state.
3. The next call with `current == MAX_VALUE` throws `ArithmeticException` **before the assignment `current = candidate`**.
4. State remains `MAX_VALUE` and does not wrap to a negative number.
5. The two `synchronized` methods guarantee consistency within **one JVM instance** when multiple threads call the same object.

**Limitation:** even with `synchronized`, this is **not** a distributed ID generator. If two applications generate sequences from the same starting value, collisions can still occur. In multi-process systems, use database transactions/sequences or an appropriate ID allocation mechanism.

**Do not use exceptions as normal loop control** if the program can check beforehand for ID exhaustion and transition cleanly to a business state. However, when an operation truly requires **fail-fast** behavior on overflow, throwing an exception matches the API contract.

## 10. Overflow checking **differs from** thread safety

The following does not guarantee safe updates if multiple threads operate concurrently:

~~~java
int current = 10;
current = StrictMath.incrementExact(current);
~~~

This is a code snippet. If `current` is an unsynchronized shared field, two threads can both read 10, both compute 11, and both write 11: a **lost update** occurs even without overflow.

These are two separate problems:

| Property | `StrictMath.incrementExact` | Atomic update / synchronization |
| --- | --- | --- |
| Checks overflow of `int`/`long` increment | **Yes** | Not by default |
| Prevents lost updates when multiple threads write | **No** | Yes when used properly |
| Keeps state unchanged on overflow | Can be designed to assign after successful computation | Requires careful design |
| Guarantees unique sequence across multiple JVMs | No | Not via `AtomicInteger` alone |
| Can perform overflow-checked atomic updates | Yes, when combining a pure function with CAS/lock | Yes, with `updateAndGet` or `synchronized` |

### `AtomicInteger.incrementAndGet()` also does not check overflow

`AtomicInteger.incrementAndGet()` is an **atomic** increment, but it has no contract to throw `ArithmeticException` when `int` overflows. From `Integer.MAX_VALUE`, it can wrap according to `int` rules.

To get **atomic + exact**, you can use `AtomicInteger.updateAndGet(StrictMath::incrementExact)`. Java resolves the method reference overload to match `IntUnaryOperator`.

### Standalone example 4 — Overflow-checked atomic counter

Create the file **`AtomicExactCounterDemo.java`**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public class AtomicExactCounterDemo {
    public static void main(String[] args) {
        AtomicInteger counter =
                new AtomicInteger(Integer.MAX_VALUE - 1);

        int updated =
                counter.updateAndGet(StrictMath::incrementExact);
        System.out.println("next=" + updated);

        try {
            counter.updateAndGet(StrictMath::incrementExact);
        } catch (ArithmeticException expected) {
            System.out.println("overflow detected");
        }

        System.out.println("current=" + counter.get());
    }
}
~~~

Run:

~~~bash
javac --release 17 AtomicExactCounterDemo.java
java AtomicExactCounterDemo
~~~

**Exact stdout:**

~~~text
next=2147483647
overflow detected
current=2147483647
~~~

Explanation:

- `AtomicInteger.updateAndGet(IntUnaryOperator)` updates the value using atomic compare-and-set.
- `StrictMath::incrementExact` is a pure `int → int` function, making it suitable for the update callback.
- When the input is already `MAX_VALUE`, the updater function throws `ArithmeticException` and produces no new value to commit.
- According to the Javadoc, the function passed to `updateAndGet` **may be invoked multiple times** if CAS fails due to contention. Therefore, do not write logs, send emails, or mutate external state **inside the update lambda**.
- `AtomicInteger.updateAndGet(StrictMath::incrementExact)` is thread-safe for a counter **within a single JVM**; it does not replace distributed transactions.

For `long` values, you can use `AtomicLong.updateAndGet(StrictMath::incrementExact)`, using the `long` overload and `LongUnaryOperator`. Overflow checking still occurs at `Long.MAX_VALUE`.

## 11. Standalone example 5 — Batch transformation without partial writes on overflow

A practical case: you want to increment every element in a sequence, and **do not want to modify the original sequence if any element overflows**.

Create the file **`BatchExactIncrementDemo.java`**:

~~~java
import java.util.Arrays;

public class BatchExactIncrementDemo {
    static int[] incrementCopy(int[] source) {
        int[] result = new int[source.length];

        for (int i = 0; i < source.length; i++) {
            result[i] = StrictMath.incrementExact(source[i]);
        }
        return result;
    }

    public static void main(String[] args) {
        int[] normal = {-1, 0, 9};
        int[] next = incrementCopy(normal);
        System.out.println(Arrays.toString(next));

        int[] boundary = {1, Integer.MAX_VALUE};
        try {
            incrementCopy(boundary);
        } catch (ArithmeticException expected) {
            System.out.println("batch rejected");
        }

        System.out.println(Arrays.toString(boundary));
    }
}
~~~

Run:

~~~bash
javac --release 17 BatchExactIncrementDemo.java
java BatchExactIncrementDemo
~~~

**Exact stdout:**

~~~text
[0, 1, 10]
batch rejected
[1, 2147483647]
~~~

Reasoning:

- `incrementCopy` creates a **new array**, without modifying `source`.
- If the second element is `Integer.MAX_VALUE`, an exception occurs; **no result array is returned**.
- The `boundary` array remains intact because it was never modified.
- This is **result-level atomicity via pure/immutable style**, **not** a transaction guarantee for a database or other shared mutable state.

**Wrong approach if all-or-nothing is required:**

~~~java
for (int i = 0; i < values.length; i++) {
    values[i] = StrictMath.incrementExact(values[i]);
}
~~~

This is a **code snippet**: earlier elements may already be mutated before a later element throws; the array ends up **partially updated**. If the entire batch must commit or roll back together, compute on a copy and publish once at an appropriate synchronization/transaction boundary.

## 12. If `int` runs out of room: widen first, check conversion later

`StrictMath.incrementExact(int)` does not automatically promote the result to `long`. You must choose a wider type **before** performing arithmetic.

Example:

~~~java
long next = StrictMath.incrementExact(
        (long) Integer.MAX_VALUE);
// next == 2147483648L
~~~

This is a code snippet. If the value later still needs to be stored in an `int`, you must check the conversion instead of casting and losing data.

### Standalone example 6 — `long`, `toIntExact`, and `BigInteger`

Create the file **`WidenAndBigIntegerDemo.java`**:

~~~java
import java.math.BigInteger;

public class WidenAndBigIntegerDemo {
    public static void main(String[] args) {
        long outsideInt =
                StrictMath.incrementExact((long) Integer.MAX_VALUE);
        System.out.println("long=" + outsideInt);

        try {
            Math.toIntExact(outsideInt);
        } catch (ArithmeticException expected) {
            System.out.println("int conversion overflow");
        }

        BigInteger beyondLong =
                BigInteger.valueOf(Long.MAX_VALUE)
                          .add(BigInteger.ONE);
        System.out.println("big=" + beyondLong);
    }
}
~~~

Run:

~~~bash
javac --release 17 WidenAndBigIntegerDemo.java
java WidenAndBigIntegerDemo
~~~

**Exact stdout:**

~~~text
long=2147483648
int conversion overflow
big=9223372036854775808
~~~

Explanation:

- `(long) Integer.MAX_VALUE` converts the value to `long` **before** incrementing; the result is representable as `long`.
- `Math.toIntExact(outsideInt)` rejects converting a value exceeding `Integer.MAX_VALUE` back to `int`.
- `BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE)` represents a number larger than the `long` range.
- `BigInteger` is an arbitrary-precision integer type within resource/implementation limits; it is not an overload of `StrictMath.incrementExact`. It has allocation and processing overhead commensurate with data size.

**Switching to `BigInteger` is not always the right answer.** If the value is used as an array index or a database `INTEGER` column, you still need to design domain and schema policies; widening arithmetic in the JVM does not automatically expand storage capacity in external systems.

## 13. What if modulo or saturating semantics are needed?

`incrementExact` is designed for a **fail on overflow** policy. Some problems instead require **intentional wraparound**, or **clamping at a maximum limit**.

### 13.1. Intentional wrap policy

For a ring buffer with `capacity > 0` and an index already verified to be within `0..capacity-1`, an explicit way to increment is:

~~~java
int next = (index == capacity - 1) ? 0 : index + 1;
~~~

This is a **code snippet**, assuming `capacity > 0` and `0 <= index < capacity`. The wrap condition is **domain-defined**, not accidentally governed by `int` overflow. It is **modulo capacity** logic, **not** a case where you should call `StrictMath.incrementExact(index)` and catch exceptions for normal loop control.

### 13.2. Saturating policy

If a counter must not exceed a domain limit `limit`, the application can define:

~~~java
int next = (current >= limit) ? limit
        : StrictMath.incrementExact(current);
~~~

This is a **code snippet**, requiring the invariant `current <= limit` and a `limit` valid for `int`. If the goal is to stop at `MAX_VALUE`, the conditional branch avoids an exception through an explicitly declared business rule.

### 13.3. Fail-fast policy

If incrementing from `MAX_VALUE` is a **data error or monotonicity violation**, use `incrementExact` and allow the error to propagate to an appropriate handling boundary. Do not "fix" overflow by silently resetting to 0, as that can cause ID collisions or break sorting/ordering invariants.

| Business requirement | Appropriate tool |
| --- | --- |
| Overflow is a critical error | `StrictMath.incrementExact` / `Math.incrementExact` |
| Increment by an arbitrary delta rather than 1 | `Math.addExact(x, delta)` or `StrictMath.addExact` |
| Checked conversion from `long` to `int` | `Math.toIntExact` / `StrictMath.toIntExact` |
| Valid values exceed `long` | `BigInteger.add(BigInteger.ONE)` |
| Wrap within `0..capacity-1` | Explicit modulo/domain logic |
| Stop at a business limit | Explicit saturating/domain rule |
| Multiple threads updating the same value | `synchronized`/CAS/`AtomicInteger.updateAndGet` combined with exact |
| Multiple JVMs/databases needing unique IDs | Database sequence/transaction/ID service |

## 14. Handling `ArithmeticException` properly

`ArithmeticException` is an **unchecked exception** (a subclass of `RuntimeException`). `StrictMath.incrementExact` throws it on overflow; callers do not need to declare `throws` in the method signature.

A suitable pattern at a service boundary:

~~~java
public static int nextVersion(int current) {
    if (current < 0) {
        throw new IllegalArgumentException(
                "version must be non-negative");
    }

    try {
        return StrictMath.incrementExact(current);
    } catch (ArithmeticException e) {
        throw new IllegalStateException(
                "version number exhausted", e);
    }
}
~~~

This is a **method snippet**, not a standalone program. It illustrates:

1. Checking the **business invariant** (`current >= 0`) separately from overflow checking.
2. Using `StrictMath.incrementExact` for exceeding the `int` range.
3. Translating the technical error into a domain error with a message and **preserving the cause** for debugging.
4. Not swallowing the exception and returning a default number that could be mistaken for a valid version.

**Avoid catching `ArithmeticException` too broadly** around a complex block if it also contains division by zero or other exact arithmetic; it is easy to misattribute the root cause. Scope the `try` tightly to the increment being checked.

### Why not catch it every time?

In many applications, letting the exception propagate to a transaction boundary is the right choice; a higher layer will roll back the operation and log the error. Catch only where there is a **useful handling policy**, such as rejecting a request to issue a new ID. Not every problem needs to print errors to stdout.

### Why not compare `getMessage()`?

The Javadoc guarantees the **exception type** `ArithmeticException` on overflow, not that every JVM version produces the exact same message string. Tests should assert the exception type and resulting state; for stdout demos, print strings you control yourself.

## 15. Verifying parity with `Math.incrementExact`

Because `Math` and `StrictMath` share the **same contract** for exact integer increment, a simple test can compare both across a representative set of inputs.

Create the file **`MathStrictMathParityDemo.java`**:

~~~java
public class MathStrictMathParityDemo {
    public static void main(String[] args) {
        int[] values = {
            Integer.MIN_VALUE, -1, 0, 1,
            Integer.MAX_VALUE - 1
        };

        boolean equal = true;
        for (int value : values) {
            equal &= (Math.incrementExact(value)
                    == StrictMath.incrementExact(value));
        }

        boolean mathFailed = false;
        boolean strictFailed = false;

        try {
            Math.incrementExact(Integer.MAX_VALUE);
        } catch (ArithmeticException expected) {
            mathFailed = true;
        }

        try {
            StrictMath.incrementExact(Integer.MAX_VALUE);
        } catch (ArithmeticException expected) {
            strictFailed = true;
        }

        System.out.println("equal=" + equal);
        System.out.println("overflow=" +
                (mathFailed && strictFailed));
    }
}
~~~

Run:

~~~bash
javac --release 17 MathStrictMathParityDemo.java
java MathStrictMathParityDemo
~~~

**Exact stdout:**

~~~text
equal=true
overflow=true
~~~

This checks several boundaries, **not a formal proof for all 2³² `int` values**. However, the Javadoc contract states that both methods must return the same valid results and throw the same overflow exception type.

**Do not use `StrictMath` just because "StrictMath is more accurate than Math" for `incrementExact`**; choose consistently with your project's style and minimum API version. If the product supports Java 8–13, `Math.incrementExact` is the compatible choice; if Java 14+ and `StrictMath` is already used, the new overloads are completely valid.

## 16. Complete boundary test matrix

For each `int` and `long` overload, tests must cover not only "normal values" but specifically the **overflow point**:

| Scenario | Input | Expected |
| --- | --- | --- |
| Increment 0 | `0` | `1` |
| Increment positive | `41` | `42` |
| Increment negative | `-1` | `0` |
| Increment `int` from MIN | `Integer.MIN_VALUE` | `Integer.MIN_VALUE + 1` |
| Increment `int` near MAX | `Integer.MAX_VALUE - 1` | `Integer.MAX_VALUE` |
| Increment `int` at MAX | `Integer.MAX_VALUE` | **`ArithmeticException`** |
| Increment `long` from MIN | `Long.MIN_VALUE` | `Long.MIN_VALUE + 1L` |
| Increment `long` near MAX | `Long.MAX_VALUE - 1L` | `Long.MAX_VALUE` |
| Increment `long` at MAX | `Long.MAX_VALUE` | **`ArithmeticException`** |
| Math vs StrictMath | Valid inputs | Equal results |
| Math vs StrictMath at MAX | Both types | Both throw `ArithmeticException` |
| Byte argument | `byte 127` | `int 128` due to widening |
| Narrowing after exact | `(byte) incrementExact((byte)127)` | `-128` due to cast; **no overflow exception at the int step** |

### Pure Java test pattern without libraries

Without JUnit/TestNG, you can write an assertion helper:

~~~java
static void expectIntOverflow(int value) {
    try {
        StrictMath.incrementExact(value);
        throw new AssertionError("Expected ArithmeticException");
    } catch (ArithmeticException expected) {
        // PASS: expected exception type.
    }
}
~~~

This is a **method snippet**; it must be placed inside a class. Do not skip the `MAX_VALUE - 1` valid case, because off-by-one bugs at boundaries are often more dangerous than normal inputs.

### With modern JUnit 5

A concise unit test might look like:

~~~java
assertEquals(Integer.MAX_VALUE,
        StrictMath.incrementExact(Integer.MAX_VALUE - 1));

assertThrows(ArithmeticException.class,
        () -> StrictMath.incrementExact(Integer.MAX_VALUE));
~~~

This is a **test snippet**, requiring JUnit Jupiter and the corresponding `assertEquals`/`assertThrows` imports. It is not a standalone `javac`-only example because JUnit is an external dependency.

## 17. Common mistakes and fixes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Assuming `StrictMath.incrementExact` existed since Java 8 | The two `StrictMath` overloads were added in **Java 14** | If targeting Java 8–13, use `Math.incrementExact`. |
| Assuming Java 14 introduced exact increment in general | `Math.incrementExact` has existed since Java 8 | Distinguish the class and `Since` milestone. |
| Expecting `value++` to throw at MAX | Primitive `int`/`long` wraps on overflow | Use exact arithmetic when fail-fast is needed. |
| Thinking incrementing `MIN_VALUE` overflows | Incrementing from MIN is valid | Overflow is at **MAX_VALUE** for increment. |
| Thinking `StrictMath` is more accurate than `Math` for `int` | Both APIs share the exact same integer increment contract | Choose the API matching your minimum Java target. |
| Passing `Integer.MAX_VALUE` expecting the `long` overload | An `int` literal/variable selects the `int` overload | Widen **before calling**: `(long) value`. |
| Casting `(long)(intMax + 1)` | Overflow happens before the cast | `((long) intMax) + 1` or call the `long` overload. |
| Casting `(byte) StrictMath.incrementExact(byteValue)` | Checked in `int`, narrowing still loses data | Validate the bounds of the **target type**. |
| Using `incrementExact` to enforce a limit of 100 | The method only checks primitive overflow | Add domain validation `<= 100`. |
| Using `incrementExact` on a shared counter without locking | Exact does not mean atomic | `synchronized` or `AtomicInteger.updateAndGet`. |
| Using `AtomicInteger.incrementAndGet` assuming overflow checking | Atomic increment can still wrap | `updateAndGet(StrictMath::incrementExact)`. |
| Putting side effects inside `updateAndGet` lambda | CAS may retry the lambda multiple times | Keep the update function **side-effect-free**. |
| Incrementing an array in place and failing near the end | The array may be partially updated | Compute on a copy first, publish when complete. |
| Catching overflow and returning 0 | Can create duplicate IDs/versions | Reject the operation or choose an appropriate type/schema. |
| Using `BigInteger` while DB only stores `int` | Storage range is still constrained | Update schema and policies consistently. |
| Catching `ArithmeticException` around a wide block | May accidentally catch division by zero or other exact ops | Catch tightly around the increment or wrap in a domain error. |
| Checking exact exception message text | Message is not a business contract | Check exception type and state. |
| Using exact arithmetic for a ring buffer needing wraparound | Exact throws at MAX, does not implement modulo | Write explicit range-checked modulo logic. |

## 18. Performance and design notes

`incrementExact` is a simple operation requiring no VM flags or floating-point instructions. However, it incurs overflow-checking overhead and can be affected by JIT/CPU behavior; **do not claim `StrictMath` is always faster or slower than `Math`** without measuring on your actual JDK and workload.

When choosing an API:

- If overflow is a **critical bug**, clarity and fail-fast behavior usually matter more than micro-optimizations.
- If a counter can reach its limit, design **how to handle range exhaustion**; merely choosing `long` does not eliminate the issue forever.
- If the problem requires **valid wraparound**, modulo logic is a domain policy, not ignored overflow.
- If the application has **concurrency**, add synchronization or CAS; exact arithmetic does not make assignment atomic.
- If values will be **persisted to external systems**, verify schema/range before publishing.
- If input is untrusted, validate parsing, nullness, sign, and domain limits separately from overflow.
- If numbers larger than `long` are needed, `BigInteger` may fit, but consider memory, serialization, database, and throughput.

**Do not use `strictfp` or floating-point rounding concepts to "enable exact increment mode"**. `StrictMath.incrementExact` already has well-defined behavior on `int`/`long` and needs no special modifiers.

## 19. Practice exercises with guided answers

### Exercise 1 — Find the throw condition

Which line throws `ArithmeticException`?

~~~java
StrictMath.incrementExact(Integer.MIN_VALUE);
StrictMath.incrementExact(Integer.MAX_VALUE - 1);
StrictMath.incrementExact(Integer.MAX_VALUE);
~~~

**Answer:** only the last line. Incrementing MIN to MIN+1 is valid, and incrementing MAX−1 to MAX is valid.

### Exercise 2 — Pick the right overload

~~~java
int x = Integer.MAX_VALUE;
long a = StrictMath.incrementExact((long) x);
~~~

What is the value of `a`? **Answer:** `2147483648L`. Without `(long)`, the `int` overload throws an exception.

### Exercise 3 — Overflow before or after cast?

~~~java
long a = (long) (Integer.MAX_VALUE + 1);
long b = ((long) Integer.MAX_VALUE) + 1;
~~~

**Answer:** `a == -2147483648L` because `int` overflows before the cast; `b == 2147483648L` because the addition runs in `long`.

### Exercise 4 — Java 14 entry point

A project targets Java 11 and wants overflow-checked `int` increment. Can it call `StrictMath.incrementExact`?

**Answer:** not under the Java 11 API; use `Math.incrementExact`, available since Java 8. Once the minimum version is raised to Java 14+, the `StrictMath` overload becomes a valid option.

### Exercise 5 — Concurrent counter

One thread calls `counter.incrementAndGet()`, and another thread also calls it on an `AtomicInteger` already at `Integer.MAX_VALUE`. Does the API automatically throw an overflow error?

**Answer:** no. That is an atomic increment, but it can wrap. If exact semantics are required, use `counter.updateAndGet(StrictMath::incrementExact)` with a pure update function or a lock with an exact check.

### Exercise 6 — Business domain 0..100

Given `count=100`, does calling `StrictMath.incrementExact(count)` fail?

**Answer:** no, `101` is still a valid `int`. You must have a separate domain check if the business maximum is 100.

### Exercise 7 — Sequence transformation

You want to increment every element of an array, halting completely if `Integer.MAX_VALUE` is encountered without mutating earlier values. Do you choose in-place or copy?

**Answer:** compute on a **new array** or staging transaction first, publishing only if everything succeeds; in-place code can leave partial writes.

### Exercise 8 — Comparing the two classes

Do you need to replace every `Math.incrementExact` with `StrictMath.incrementExact` because "StrictMath is more accurate"?

**Answer:** no. Both have the same semantics for exact integer increment, differing mainly in when the API appeared and style; for Java 8–13 you even need `Math`.

### Exercise 9 — Using BigInteger

The current value is `Long.MAX_VALUE`, and the business wants to keep incrementing without wrapping or throwing at `long`. What approach fits?

**Answer:** migrate the domain to `BigInteger`, e.g., `BigInteger.valueOf(Long.MAX_VALUE).add(BigInteger.ONE)`, and review the entire schema, API, and serialization layer.

## 20. Commands to run all Java 17 examples

Each `public` class must reside in a Java file with the matching name. Commands run from the directory containing the files created above:

~~~bash
javac --release 17 ExactIncrementBasicsDemo.java
java ExactIncrementBasicsDemo

javac --release 17 WrapVersusExactDemo.java
java WrapVersusExactDemo

javac --release 17 CheckedSequenceDemo.java
java CheckedSequenceDemo

javac --release 17 AtomicExactCounterDemo.java
java AtomicExactCounterDemo

javac --release 17 BatchExactIncrementDemo.java
java BatchExactIncrementDemo

javac --release 17 WidenAndBigIntegerDemo.java
java WidenAndBigIntegerDemo

javac --release 17 MathStrictMathParityDemo.java
java MathStrictMathParityDemo
~~~

The examples use `java.lang.StrictMath`, so no import for `StrictMath` is needed. The stdout lines in each example are deterministic when run successfully. No dependencies outside the JDK and no preview flags are required.

### Summary of verified behaviors

| Program | Success signal |
| --- | --- |
| `ExactIncrementBasicsDemo` | Normal and boundary increments are correct; both MAX errors are caught. |
| `WrapVersusExactDemo` | Clearly distinguishes overflowing `int` addition from casting before arithmetic. |
| `CheckedSequenceDemo` | When range is exhausted, state stays at `Integer.MAX_VALUE`. |
| `AtomicExactCounterDemo` | Atomic update increments to MAX; the next call throws and state does not wrap. |
| `BatchExactIncrementDemo` | Increments a new array on success; original array is unchanged on failure. |
| `WidenAndBigIntegerDemo` | Widens `int → long`, checks narrowing to `int`, and computes values beyond `long`. |
| `MathStrictMathParityDemo` | Both APIs produce identical valid results and detect overflow alike. |

## 21. Pre-production checklist

- [ ] Is the minimum supported Java version **14+** if using `StrictMath.incrementExact`?
- [ ] If Java 8–13 support is required, was `Math.incrementExact` chosen?
- [ ] Is the operation strictly **increment by 1**, rather than adding another delta?
- [ ] Is the actual data type `int` or `long`, and is the intended overload selected?
- [ ] Is **MAX_VALUE** verified as the sole overflow point for increment?
- [ ] Are overload resolution and any subsequent casts/narrowing clearly distinguished?
- [ ] Is there domain validation for limits smaller than MAX?
- [ ] Is overflow handled with an explicit policy (reject/retry with wider type/stop) rather than arbitrarily returning 0?
- [ ] Is state committed **only after** the computation succeeds?
- [ ] With multiple threads, is synchronization or CAS used instead of plain assignment?
- [ ] If using `updateAndGet`, is the update function side-effect-free?
- [ ] If multiple applications/databases issue IDs, is there a distributed uniqueness mechanism?
- [ ] Do tests cover `MIN_VALUE`, `-1`, `0`, `MAX_VALUE-1`, and `MAX_VALUE` for both overloads?
- [ ] Do tests verify exception type and state without relying on JVM message strings?
- [ ] Do build/run commands and official API docs match the target JDK?

## 22. Official and current references

1. [Oracle Java SE 25 — `StrictMath` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StrictMath.html): `incrementExact(int)` and `incrementExact(long)`, `Since: 14`, `ArithmeticException` at MAX; related overloads.
2. [Oracle Java SE 14 — `StrictMath` API](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/lang/StrictMath.html): confirms the **Java 14** milestone for the added methods.
3. [Oracle Java SE 25 — `Math` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html): `incrementExact`, `addExact`, and `toIntExact`, including contract comparison with `StrictMath`.
4. [Oracle Java SE 14 — `Math` API](https://docs.oracle.com/en/java/javase/14/docs/api/java.base/java/lang/Math.html): `Math.incrementExact` available since **1.8 (Java 8)**.
5. [Java Language Specification SE 25 — Integer operations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.2.2): `int`/`long` ranges, fixed-width integer results, and overflow.
6. [Oracle Java SE 25 — `AtomicInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): atomic `updateAndGet`, function may be retried due to contention; `incrementAndGet` does not check overflow.
7. [Oracle Java SE 25 — `AtomicLong`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/atomic/AtomicLong.html): equivalent atomic updates for `long`.
8. [Oracle Java SE 25 — `BigInteger`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigInteger.html): arbitrary-precision integers in the current API; used when values exceed `long`.

**Takeaway:** `StrictMath.incrementExact(int/long)` **was added in Java 14** and remains fully usable on modern JDKs. It **returns `a + 1` accurately if representable in the same type**, and **throws `ArithmeticException` solely when the input is `MAX_VALUE` of that type**. Do not confuse it with wrapping `++`, do not assume `StrictMath` is more accurate than `Math` for integers, and do not assume overflow checking alone makes state updates atomic.