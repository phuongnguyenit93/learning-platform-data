# Testing Custom `CharSequence` Implementations and the Minimum Integer (`Integer.MIN_VALUE`)

In Java 15, two small yet well worth testing API additions are **`CharSequence.isEmpty()`** and **`Math.absExact(int/long)`**. Both remain present and useful in modern Java releases. This lesson focuses on two groups of test cases: (1) a custom `CharSequence` implementation must obey the contracts for length, indexing, and subsequences; (2) absolute-value operations must accurately handle the minimum integer value, where ordinary operations can overflow.

The learning context is **testing**. Accordingly, each concept includes invariants, boundary inputs, expected results, and test implementations runnable on Java 17+. Java 15 is mentioned here as the milestone introducing these APIs; there is no need to use an end-of-life JDK to apply this material.

## 1. What Tests Need to Prove

| Subject under test | Condition to guarantee | Key boundary cases |
| --- | --- | --- |
| Custom `CharSequence` | `length()`, `charAt()`, `subSequence()`, and `toString()` are consistent | Empty string, single char, leading/trailing slices, negative index, index equal to length, inverted range |
| `CharSequence.isEmpty()` | Defaults to `length() == 0`; inheritance works for custom classes | `""` is empty, `" "` is **not** empty, slice with `start == end` is empty |
| Unicode strings | `CharSequence` indices use **UTF-16 code units** (`char` units), not directly visual character counts | Supplementary characters like `🙂` take two `char` units; `subSequence` can split a surrogate pair |
| `Math.abs(int)` | Returns absolute value except for the minimum negative integer | `Math.abs(Integer.MIN_VALUE)` remains negative |
| `Math.absExact(int)` | Returns absolute value when representable as `int`, otherwise throws `ArithmeticException` | `Integer.MIN_VALUE`, `Integer.MIN_VALUE + 1`, `-1`, `0`, `Integer.MAX_VALUE` |
| `Math.absExact(long)` | Corresponding behavior for `long` | `Long.MIN_VALUE` |

Distinguish **contract correctness** from **test data correctness**: if a test reuses the exact same algorithm as production code to compute expected values, both can share the same bug. For the minimum integer boundary, use explicitly defined constants or verify against a wider type (`long` for `int`).

## 2. The `CharSequence` Contract Still Applies Today

`CharSequence` is an interface describing a sequence of UTF-16 code units. `String`, `StringBuilder`, and application-specific classes can implement it. Primary members:

```java
int length();
char charAt(int index);
CharSequence subSequence(int start, int end);
String toString();
```

In addition, the interface provides default methods such as `chars()`, `codePoints()`, and `isEmpty()` (added in Java 15):

```java
default boolean isEmpty() {
    return length() == 0;
}
```

This accurately describes the default method's behavior; when implementing a custom class, as long as `length()` is correct, the inherited `isEmpty()` is also correct, provided the class does not override it differently.

Rules that can be turned into tests:

1. `length()` returns the count of UTF-16 `char` units, always non-negative.
2. `charAt(i)` is valid when `0 <= i < length()` and must return the exact `char` unit at that position; outside this range it throws `IndexOutOfBoundsException`.
3. `subSequence(start, end)` extracts the range `[start, end)`: inclusive of `start`, exclusive of `end`, with result length `end - start`. All cases where `0 <= start <= end <= length()` are valid.
4. `subSequence(i, i)` must return an empty sequence, even when `i == length()`.
5. `toString()` must reflect the exact order of `char` units represented by the object at the time of conversion.
6. `isEmpty()` checks whether **length equals 0**, not spaces, tabs, or whitespace-only strings. `String.isBlank()` serves a different purpose.
7. If the class is a *view* over a backing string, positions in `charAt()` and `subSequence()` must properly add the offset; testing a slice **not starting at 0** is especially important.

**Do not enforce `equals()` across `CharSequence` implementations.** This interface does not mandate a uniform equality rule across all implementations. For instance, `new CustomSequence("abc").equals("abc")` may return `false` if the class does not override `equals()`. When comparing content, use `toString()`, compare characters, or use APIs like `String.contentEquals(CharSequence)` according to the appropriate semantics.

### 2.1. Why Must Unicode Be in Your Tests?

Java measures `CharSequence` length in 16-bit `char` units:

```java
String s = "A🙂Z";
System.out.println(s.length());                    // 4
System.out.println(s.codePointCount(0, s.length())); // 3
```

An emoji `🙂` consists of two *surrogate code units* in UTF-16. Hence `subSequence(1, 3)` represents the complete emoji, whereas `subSequence(1, 2)` keeps only one surrogate. Splitting a surrogate pair **does not automatically violate the `CharSequence` index contract**, though it can produce an incomplete Unicode text fragment. If an application needs to slice by Unicode code points or grapheme clusters, handle that in a higher-level domain layer and write separate tests for it.

### 2.2. `isEmpty()` When a Class Implements Multiple Interfaces

When a class implements `CharSequence` and another interface that also declares a **default `isEmpty()`** with the same signature, a default method conflict can arise. A clear resolution in the concrete class is:

```java
@Override
public boolean isEmpty() {
    return length() == 0;
}
```

The snippet above is **a method placed inside a class implementing `CharSequence`**, not a standalone program. In tests, verify the same behavior through a `CharSequence` reference. This remains a real Java compatibility concern when upgrading JDKs or combining interfaces; do not simply assume a particular default method will always be selected as desired.

## 3. Complete Example: Custom `CharSequence` and Library-Free Tests

Create the file **`BoundaryCasesDemo.java`** with the following code. Class `Window` is an *immutable view* over the range `[from, to)` of a `String`; it intentionally does not override `isEmpty()` so we can test Java 15's default method. The test suite uses `AssertionError` so it always runs without needing the `-ea` JVM flag.

```java
import java.util.Objects;

public class BoundaryCasesDemo {

    public static final class Window implements CharSequence {
        private final String source;
        private final int from;
        private final int to;

        public Window(String source) {
            this(Objects.requireNonNull(source, "source"),
                 0, source.length());
        }

        private Window(String source, int from, int to) {
            this.source = Objects.requireNonNull(source, "source");
            Objects.checkFromToIndex(from, to, source.length());
            this.from = from;
            this.to = to;
        }

        @Override
        public int length() {
            return to - from;
        }

        @Override
        public char charAt(int index) {
            Objects.checkIndex(index, length());
            return source.charAt(from + index);
        }

        @Override
        public CharSequence subSequence(int start, int end) {
            Objects.checkFromToIndex(start, end, length());
            return new Window(source, from + start, from + end);
        }

        @Override
        public String toString() {
            return source.substring(from, to);
        }
    }

    private static void check(boolean condition, String description) {
        if (!condition) {
            throw new AssertionError(description);
        }
    }

    private static void expectThrows(
            Class<? extends Throwable> expected, Runnable action) {
        try {
            action.run();
        } catch (Throwable actual) {
            if (expected.isInstance(actual)) {
                return;
            }
            throw new AssertionError(
                    "Wrong exception: " + actual.getClass().getName(), actual);
        }
        throw new AssertionError("Expected: " + expected.getName());
    }

    private static void testEmpty() {
        CharSequence empty = new Window("");
        CharSequence blank = new Window(" ");
        CharSequence text = new Window("abc");

        check(empty.length() == 0 && empty.isEmpty(), "empty sequence");
        check(blank.length() == 1 && !blank.isEmpty(), "blank not empty");
        check(!text.isEmpty(), "non-empty sequence");
        check(text.subSequence(2, 2).isEmpty(), "empty slice");

        System.out.println("PASS CharSequence.isEmpty");
    }

    private static void testSliceAndUnicode() {
        CharSequence text = new Window("A🙂Z");

        check(text.length() == 4, "UTF-16 length");
        check(text.charAt(0) == 'A', "first char");
        check("🙂".contentEquals(text.subSequence(1, 3)), "surrogate pair");
        check("Z".contentEquals(text.subSequence(3, 4)), "last char");
        check("🙂Z".contentEquals(text.subSequence(1, 4)),
              "non-zero offset");
        check(text.subSequence(4, 4).isEmpty(), "empty end slice");
        check("A🙂Z".contentEquals(text), "string content");
        check(text.toString().codePointCount(0, text.length()) == 3,
              "code point count");

        expectThrows(IndexOutOfBoundsException.class,
                     () -> text.charAt(-1));
        expectThrows(IndexOutOfBoundsException.class,
                     () -> text.charAt(text.length()));
        expectThrows(IndexOutOfBoundsException.class,
                     () -> text.subSequence(-1, 2));
        expectThrows(IndexOutOfBoundsException.class,
                     () -> text.subSequence(3, 2));
        expectThrows(IndexOutOfBoundsException.class,
                     () -> text.subSequence(0, 5));

        System.out.println("PASS CharSequence bounds and Unicode");
    }

    private static void testMinInteger() {
        int min = Integer.MIN_VALUE;

        check(min == -2_147_483_648, "int minimum");
        check(Math.abs(min) == min, "normal abs overflows");
        check(Math.absExact(min + 1) == Integer.MAX_VALUE,
              "adjacent minimum");
        check(Math.absExact(-1) == 1, "negative one");
        check(Math.absExact(0) == 0, "zero");
        check(Math.absExact(Integer.MAX_VALUE) == Integer.MAX_VALUE,
              "maximum positive");

        expectThrows(ArithmeticException.class,
                     () -> Math.absExact(min));
        expectThrows(ArithmeticException.class,
                     () -> Math.absExact(Long.MIN_VALUE));

        check(Math.abs((long) min) == 2_147_483_648L,
              "widen to long before abs");

        System.out.println("PASS Integer.MIN_VALUE and absExact");
    }

    public static void main(String[] args) {
        testEmpty();
        testSliceAndUnicode();
        testMinInteger();
    }
}
```

Compile and run with **JDK 17 or newer**:

```bash
javac -encoding UTF-8 BoundaryCasesDemo.java
java BoundaryCasesDemo
```

**Expected stdout when all checks pass:**

```text
PASS CharSequence.isEmpty
PASS CharSequence bounds and Unicode
PASS Integer.MIN_VALUE and absExact
```

If any invariant fails, the program throws `AssertionError` and halts; therefore the three-line output appears only when all three groups succeed. Although `Window` wraps an immutable `String` so the view is stable, custom `CharSequence` classes backed by mutable buffers need additional tests for mutation and data lifecycle. Never assume an arbitrary `CharSequence` is immutable or thread-safe.

### 3.1. Why Use `Window` Instead of Just `String`?

Testing `new Window("abc").isEmpty()` verifies that the default method works with an **application-written implementation**, whereas testing `"abc".isEmpty()` only exercises `String`, which already had `isEmpty()` prior to Java 15.

Testing a slice `text.subSequence(1, 4)` verifies that `Window` translates relative `start`/`end` indices into offsets on the underlying data. With a bug like `source.charAt(index)` instead of `source.charAt(from + index)`, tests with `from == 0` can still pass, whereas a test on a mid-string slice will catch the bug.

## 4. `Integer.MIN_VALUE`: Why Ordinary Absolute Value Is Not Enough

Java's `int` type is a **signed 32-bit** integer with range:

\[
-2^{31} \leq x \leq 2^{31} - 1
\]

Namely:

| Constant | Value |
| --- | ---: |
| `Integer.MIN_VALUE` | `-2147483648` |
| `Integer.MAX_VALUE` | `2147483647` |

The negative side has **one** extra value compared to the positive side. Because `2147483648` cannot be represented as an `int`, taking the absolute value of `Integer.MIN_VALUE` cannot return the mathematically exact result in that type.

### 4.1. Comparing `Math.abs` and `Math.absExact`

```java
int value = Integer.MIN_VALUE;

int a = Math.abs(value); // a == Integer.MIN_VALUE: still negative
// int b = Math.absExact(value); // throws ArithmeticException
long c = Math.abs((long) value); // c == 2147483648L
```

- `Math.abs(int)` keeps `Integer.MIN_VALUE` unchanged in this special case; it gives no overflow signal.
- **`Math.absExact(int)`**, added in Java 15 and still present in modern Java, throws `ArithmeticException` if the argument is `Integer.MIN_VALUE`. This is usually the right choice when business logic **requires a non-negative result and cannot tolerate overflow**.
- If business logic accepts returning a wider type, **cast to `long` before taking the absolute value**: `Math.abs((long) value)`. Casting to `long` **after** `Math.abs(value)` happens too late—overflow has already occurred.
- Similarly, `Math.abs(Long.MIN_VALUE)` still returns the minimum negative `long`; `Math.absExact(Long.MIN_VALUE)` throws `ArithmeticException`. You cannot fix the absolute value of `Long.MIN_VALUE` by widening to a larger primitive Java integer type than `long`.

Examples of other operations with similar overflow risk:

```java
int x = Integer.MIN_VALUE;
int y = -x;                      // still Integer.MIN_VALUE
int z = Math.negateExact(x);     // throws ArithmeticException
long exact = -((long) x);        // 2147483648L
```

`Math.negateExact` remains useful when a program must detect overflow during sign negation. Do not use the trick `x < 0 ? -x : x` without handling the boundary case.

### 4.2. Key Tests for `Math.absExact(int)`

| Input | Expected result |
| ---: | --- |
| `Integer.MIN_VALUE` (`-2147483648`) | Throws `ArithmeticException` |
| `Integer.MIN_VALUE + 1` (`-2147483647`) | `2147483647` |
| `-123` | `123` |
| `-1` | `1` |
| `0` | `0` |
| `1` | `1` |
| `Integer.MAX_VALUE` (`2147483647`) | `2147483647` |

What to observe is not merely whether the method throws an exception, but whether it throws the **right exception class in the right case**. Avoid asserting exact exception message text, as messages may depend on the JDK.

When cross-checking against `Math.abs`, tests must recognize that `Math.abs(Integer.MIN_VALUE)` is **API-specified behavior**, not a JDK bug. An application bug arises when code assumes every result of `Math.abs(int)` is non-negative.

### 4.3. Property-Based Testing and Valid Domain Boundaries

For every `int n` **other than** `Integer.MIN_VALUE`, the following properties hold:

- `Math.absExact(n) >= 0`.
- `Math.absExact(n) == Math.abs((long) n)` when compared after widening the `int` result to `long`.
- `Math.absExact(n) == Math.absExact(-n)` provided `-n` is representable as `int` (`Integer.MIN_VALUE` excluded).
- `Math.absExact(0) == 0`.

For `Integer.MIN_VALUE` specifically, `Math.absExact` must throw `ArithmeticException` rather than producing a wrong absolute value. When using randomized test generation, **always pin this boundary case explicitly** because the probability of a random generator hitting that one special value is tiny.

## 5. Writing Tests with JUnit Jupiter

When a project has **JUnit Jupiter** and `junit-jupiter-params` on the test classpath, assertions can be separated from the `main` program. After placing `BoundaryCasesDemo.java` in a source set visible to tests, create **`BoundaryCasesDemoTest.java`** in the corresponding test source set:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class BoundaryCasesDemoTest {

    @Test
    void customSequenceDistinguishesEmptyFromBlank() {
        CharSequence empty = new BoundaryCasesDemo.Window("");
        CharSequence blank = new BoundaryCasesDemo.Window(" ");

        assertTrue(empty.isEmpty());
        assertEquals(0, empty.length());
        assertFalse(blank.isEmpty());
        assertEquals(1, blank.length());
    }

    @Test
    void customSequenceChecksSliceBounds() {
        CharSequence text = new BoundaryCasesDemo.Window("A🙂Z");

        assertEquals(4, text.length());
        assertTrue("🙂".contentEquals(text.subSequence(1, 3)));
        assertTrue(text.subSequence(4, 4).isEmpty());
        assertThrows(IndexOutOfBoundsException.class,
                     () -> text.charAt(text.length()));
        assertThrows(IndexOutOfBoundsException.class,
                     () -> text.subSequence(3, 2));
    }

    @ParameterizedTest
    @ValueSource(ints = {
        Integer.MIN_VALUE + 1, -123, -1, 0, 1, Integer.MAX_VALUE
    })
    void absExactMatchesLongReferenceForValidInts(int input) {
        int actual = Math.absExact(input);

        assertTrue(actual >= 0);
        assertEquals(Math.abs((long) input), (long) actual);
    }

    @Test
    void absExactRejectsMinValue() {
        assertThrows(ArithmeticException.class,
                     () -> Math.absExact(Integer.MIN_VALUE));
        assertThrows(ArithmeticException.class,
                     () -> Math.absExact(Long.MIN_VALUE));
    }

    @Test
    void traditionalAbsMinValueIsStillNegative() {
        assertEquals(Integer.MIN_VALUE, Math.abs(Integer.MIN_VALUE));
        assertEquals(2_147_483_648L,
                     Math.abs((long) Integer.MIN_VALUE));
    }
}
```

This is **JUnit test code**, requiring a compatible JUnit Jupiter dependency and a test task configured for JUnit Platform; do not compile the test with `javac BoundaryCasesDemoTest.java` alone without JUnit on the classpath. Gradle/Maven test configuration depends on your project; for example, a Gradle Groovy DSL project might use:

```groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.13.4'
}
test {
    useJUnitPlatform()
}
```

The dependency version is **only a syntax example**; match the version managed by your project in real runs. `junit-jupiter` bundles Jupiter API/params/engine components for standard setups. If the project uses a BOM or version catalog, prefer the existing dependency mechanism.

### 5.1. Recommended Test Case Table

| Group | Input | Assertion |
| --- | --- | --- |
| Empty | `new Window("")` | `isEmpty() == true`, `length() == 0` |
| Blank | `new Window(" ")` | `isEmpty() == false` |
| Normal content | `new Window("abc")` | `charAt`, `subSequence`, `toString` |
| Left boundary index | `charAt(-1)`, `subSequence(-1, 1)` | `IndexOutOfBoundsException` |
| Right boundary index | `charAt(length)`, `subSequence(0, length + 1)` | `IndexOutOfBoundsException` |
| Empty slice | `subSequence(0, 0)`, `subSequence(length, length)` | Valid, resulting sequence is empty |
| Inverted slice | `subSequence(3, 2)` | `IndexOutOfBoundsException` |
| Unicode | `"A🙂Z"` | `length() == 4`, code point count `== 3` |
| `Math.abs` boundary | `Integer.MIN_VALUE` | Still the minimum negative number |
| `Math.absExact` boundary | `Integer.MIN_VALUE` | `ArithmeticException` |
| Near boundary | `Integer.MIN_VALUE + 1` | `Integer.MAX_VALUE` |
| Standard values | `-123`, `-1`, `0`, `1`, `Integer.MAX_VALUE` | Exact, non-negative absolute value |
| `long` boundary | `Long.MIN_VALUE` | `Math.absExact(long)` throws `ArithmeticException` |

When testing a `CharSequence` *view*, add multi-level slicing tests: `seq.subSequence(1, 4).subSequence(1, 2)` must use offsets relative to the sliced view. That catches bugs that tests on `String` or first-level slices easily miss.

## 6. Testing Business Behavior Directly Using Both APIs

A good unit test proves **the contract of application code**, not merely calling Java APIs again. Consider a function that safely extracts the magnitude of an input number given as a `CharSequence`:

```java
public static int parseMagnitude(CharSequence input) {
    if (input == null || input.isEmpty()) {
        throw new IllegalArgumentException("Input is empty");
    }

    int parsed = Integer.parseInt(input.toString());
    return Math.absExact(parsed);
}
```

The snippet above is an **illustrative method inside a Java class**, not a standalone program. It uses `CharSequence.isEmpty()` to check input and `Math.absExact` to avoid returning a negative magnitude due to overflow. This business policy treats a whitespace-only string (`" "`) as **non-empty** yet not a valid number; `Integer.parseInt(" ")` throws `NumberFormatException`.

Recommended tests for `parseMagnitude`:

- `new Window("123")` returns `123`.
- `new Window("-123")` returns `123`.
- `new Window("0")` returns `0`.
- `new Window("")` throws `IllegalArgumentException`.
- `new Window(" ")` throws `NumberFormatException`.
- `new Window("-2147483648")` throws `ArithmeticException`.
- `new Window("-2147483647")` returns `2147483647`.
- `new Window("2147483648")` throws `NumberFormatException` because it exceeds the `int` range.
- `null` throws `IllegalArgumentException`.

Converting `CharSequence` to `String` is not always necessary; here, `Integer.parseInt(CharSequence s, int beginIndex, int endIndex, int radix)` is another API capable of parsing a digit slice directly (introduced in Java 9), though its signature and error handling differ from `Integer.parseInt(String)`. Choose that optimization only when measurements and requirements justify it, and add tests for `beginIndex`, `endIndex`, `radix`, and `NumberFormatException`.

## 7. Common Mistakes When Testing Both Topics

1. **Testing only `String.isEmpty()` instead of a custom `CharSequence` class.** Such tests fail to prove either the default method or the `length()` contract of a new implementation.
2. **Treating `" "` as an empty sequence.** `isEmpty()` does not replace whitespace checks.
3. **Using `length()` to count visible Unicode characters.** It counts UTF-16 code units; code points and grapheme clusters are separate concepts.
4. **Missing `subSequence` cases with non-zero offsets.** An implementation can have offset bugs that full-string tests never expose.
5. **Checking `equals()` arbitrarily between `Window` and `String`.** `CharSequence` does not guarantee uniform `equals` semantics; compare content per the appropriate contract.
6. **Writing `Math.abs(Integer.MIN_VALUE) >= 0` as an assertion.** That assertion violates the documented behavior of `Math.abs`, so it is not a valid test for that method.
7. **Using `Math.abs()` to compute the expected value of `Math.absExact()` at the boundary.** The test oracle suffers from the same overflow; use `long` or explicit constants.
8. **Forgetting `Integer.MIN_VALUE` in random tests.** Keep a fixed test specifically for the boundary value.
9. **Catching any exception and treating it as PASS.** Use `assertThrows(ArithmeticException.class, ...)` or verify the exact type; `NullPointerException` or `IllegalArgumentException` is not a substitute result.
10. **Assuming every JDK is Java 15.** While learning APIs introduced in Java 15, compile and run on a supported JDK; pass `--release 15` only when intentionally verifying compatibility with Java 15 APIs, not as an excuse to run production on an outdated JDK.

## 8. QA Checklist for Learners

- [ ] `Window` implements `length`, `charAt`, `subSequence`, `toString`, and tests the inherited `isEmpty`.
- [ ] Test `""`, `" "`, ordinary strings, Unicode surrogates, and nested slices.
- [ ] Test both valid boundary values and out-of-bounds indices.
- [ ] Distinguish `Math.abs` from `Math.absExact` at `Integer.MIN_VALUE`.
- [ ] Test `Integer.MIN_VALUE + 1` as a **near-boundary** case, not only the exception-throwing case.
- [ ] Compare `int` absolute values against `long` results when a reference value is needed.
- [ ] Keep exception types and test semantics stable without depending on error message text.
- [ ] Re-run tests using the project's actual JDK and dependencies rather than IDE defaults.
- [ ] Verify tests actually fail when the implementation deliberately breaks `isEmpty`, offsets, or `Integer.MIN_VALUE` handling.

## 9. Official API Documentation

- [`CharSequence` — Java SE 15: contract and `isEmpty()` (`Since: 15`)](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/CharSequence.html)
- [`CharSequence` — Java SE 26: confirms the API remains supported](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/CharSequence.html)
- [`Math` — Java SE 26: `abs`, `absExact(int)`, and `absExact(long)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Math.html)
- [`String` — Java SE 15: `length`, `contentEquals`, `subSequence`](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html)
- [Inside Java — default `CharSequence.isEmpty()` conflicts when upgrading JDKs](https://inside.java/2020/09/22/incompatibilities-with-jdk15-charsequence/)

**Testing takeaway:** building a custom `CharSequence` requires verifying `length`, UTF-16 behavior, slice offsets, and `isEmpty` through the interface itself. For the minimum integer, tests must assert that `Math.absExact(Integer.MIN_VALUE)` detects overflow while adjacent values succeed. Both boundary groups provide lasting regression value on Java 17+.
