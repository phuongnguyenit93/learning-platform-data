# Boundary Testing for Integers and Mutable Character Data in Java

## Objectives

Java utility APIs may handle common values properly while producing unexpected results at **minimum/maximum integer values**, **empty slices**, **null arguments**, or when source character data is mutated. This lesson guides you in designing and running tests for those cases using current APIs:

- `String.valueOf(int)`, `String.valueOf(long)`, and boundaries with `Integer.parseInt(...)`.
- `String.valueOf(char[])`, `String.copyValueOf(char[])`, and `offset/count` slice overloads.
- Creating immutable `String` snapshots from mutable `char[]` and `StringBuilder`.
- Null, empty arrays, UTF-16 surrogate pairs, and repetition-count boundaries of `String.repeat(int)`.
- Writing tests with explicit expected values, verifying exact exception types, and avoiding out-of-memory failures.

All APIs in this lesson remain valid in modern Java; the complete code is compatible with **JDK 17+** and fits the Java 15 context. No preview flags or external libraries are needed to run the main program.

## 1. Build a Boundary Case Matrix Before Writing Tests

Testing `String.valueOf(42)` equals `"42"` is necessary but insufficient. A useful matrix should include:

| Input category | Example | Expected |
| --- | --- | --- |
| `int` lower bound | `Integer.MIN_VALUE` | `"-2147483648"` |
| `int` upper bound | `Integer.MAX_VALUE` | `"2147483647"` |
| Zero, small negative and positive | `0`, `-1`, `1` | `"0"`, `"-1"`, `"1"` |
| `long` lower bound | `Long.MIN_VALUE` | `"-9223372036854775808"` |
| `long` upper bound | `Long.MAX_VALUE` | `"9223372036854775807"` |
| Text outside `int` range | `"2147483648"`, `"-2147483649"` | `NumberFormatException` on parse |
| Mutable `char[]` array | Obtain string then mutate elements | Prior snapshot remains unchanged |
| Valid, empty slice | `offset=length,count=0` | Empty string |
| Out-of-bounds slice | `offset=-1` or `count` exceeding remainder | `IndexOutOfBoundsException` |
| Null across overloads | `(Object) null` or `(char[]) null` | String `"null"` or `NullPointerException` |
| Supplementary Unicode | Surrogate pair | Two `char` units form one code point |

**Principle:** A test case must prove a specific contract. Compare against an independent expected value; comparing `String.valueOf(n)` against `String.valueOf(n)` verifies nothing useful.

## 2. Converting Integers at Both Extremes

`String.valueOf(int)` produces the signed decimal representation of an `int` value. `Integer.MIN_VALUE` is negative and has an absolute magnitude one unit larger than `Integer.MAX_VALUE`. The API still returns the exact string:

```java
String min = String.valueOf(Integer.MIN_VALUE);
String max = String.valueOf(Integer.MAX_VALUE);

System.out.println(min.equals("-2147483648")); // true
System.out.println(max.equals("2147483647"));  // true
```

For `long`, the value range is wider:

```java
String min = String.valueOf(Long.MIN_VALUE);
String max = String.valueOf(Long.MAX_VALUE);

System.out.println(min.equals("-9223372036854775808")); // true
System.out.println(max.equals("9223372036854775807"));  // true
```

`String.valueOf(int/long)` does not add locale-specific thousands separators. If you need user-facing number formatting, use a formatter with an explicit `Locale`; when checking standard decimal formatting of integers, the expected strings above are stable.

### 2.1. Overflow Trap When Formatting Negatives Manually

`Math.abs(Integer.MIN_VALUE)` still yields `Integer.MIN_VALUE` because the corresponding positive representation exceeds the `int` range:

```java
int n = Integer.MIN_VALUE;
System.out.println(Math.abs(n) == n); // true
```

Therefore, do not write an integer-to-string formatter by taking `Math.abs(n)` and manually prepending a sign without handling the lower bound specially. Use existing APIs like `String.valueOf(n)` or `Integer.toString(n)`. Testing at `Integer.MIN_VALUE` catches unsafe manual implementations.

### 2.2. Converting Numbers to Strings Differs from Parsing Strings to Numbers

```java
String text = String.valueOf(Integer.MAX_VALUE);
int parsed = Integer.parseInt(text);
System.out.println(parsed == Integer.MAX_VALUE); // true
```

However:

```java
Integer.parseInt("2147483648");  // NumberFormatException
Integer.parseInt("-2147483649"); // NumberFormatException
```

The two lines immediately above **only illustrate throwing behavior**, not a complete program to run sequentially without catching exceptions. When testing parsing, assert `NumberFormatException` specifically. Do not assume Java truncates digits or wraps values when `parseInt` encounters out-of-range numbers.

## 3. Why Must Mutable Character Data Be Tested?

`String` is *immutable*: once created, the content of that object cannot be altered by operations on the source object. Meanwhile:

- `char[]` allows updating any element.
- `StringBuilder` can replace characters and insert/delete content.
- `CharSequence` is a character-sequence interface that **does not guarantee the implementing object is immutable**; a `CharSequence` variable can point to a `StringBuilder`.

Bugs occur easily when a developer thinks they stored "a snapshot" while actually holding a live reference to a mutable object. A proper test must **capture the value first**, **mutate the source data afterward**, and **verify both**.

### 3.1. `String.valueOf(char[])` and `String.copyValueOf(char[])`

```java
char[] letters = {'J', 'a', 'v', 'a'};
String byValue = String.valueOf(letters);
String byCopy = String.copyValueOf(letters);
String byConstructor = new String(letters);

letters[0] = 'L';

System.out.println(byValue.equals("Java"));       // true
System.out.println(byCopy.equals("Java"));        // true
System.out.println(byConstructor.equals("Java")); // true
System.out.println(String.valueOf(letters));       // Lava
```

All three strings are created at that point in time and store independent content. Mutating `letters[0]` does not alter the previously created `String` instances. `String.copyValueOf(char[])` is equivalent in value to `String.valueOf(char[])`; choose whichever communicates intent more clearly in code.

In situations where **another thread modifies the array concurrently during copying**, the program requires synchronization if a consistent snapshot is needed. The sequential test above does not prove safety under concurrent updates.

### 3.2. `StringBuilder.toString()` Creates a Snapshot

```java
StringBuilder builder = new StringBuilder("alpha");
String frozen = builder.toString();
builder.setCharAt(0, 'A');
builder.append('!');

System.out.println(frozen.equals("alpha"));           // true
System.out.println(builder.toString().equals("Alpha!")); // true
```

Obtaining a `String` from a `StringBuilder` does not cause the two objects to share mutable storage in a way that lets builder edits mutate the created string. `frozen` retains the old content while the builder continues changing.

However, if you keep a `CharSequence` reference to the builder:

```java
StringBuilder builder = new StringBuilder("old");
CharSequence live = builder;
String snapshot = live.toString();
builder.replace(0, builder.length(), "new");

// live.toString() -> "new", snapshot -> "old".
```

Simply widening the reference type to `CharSequence` **does not copy the data**. When you need a fixed string for a cache, API return value, or test expectation, actually create the `String` at the right moment.

## 4. Testing `offset` and `count` on `char[]` Slices

The overloads:

```java
String.valueOf(char[] data, int offset, int count)
String.copyValueOf(char[] data, int offset, int count)
```

use `offset` as the starting position (0-based) and `count` as **the number of characters to take**, not the end index. For example:

```java
char[] data = {'x', 'y', 'z'};
String part = String.copyValueOf(data, 1, 2);
System.out.println(part.equals("yz")); // true
```

A valid slice satisfies:

- `0 <= offset <= data.length`.
- `0 <= count`.
- `count <= data.length - offset`.

The slice `offset=data.length,count=0` is **valid** and returns an empty string:

```java
String empty = String.valueOf(data, data.length, 0);
System.out.println(empty.isEmpty()); // true
```

The following slices are invalid and throw `IndexOutOfBoundsException`:

```java
String.valueOf(data, -1, 1);    // IndexOutOfBoundsException
String.copyValueOf(data, 1, 3); // IndexOutOfBoundsException
```

These examples illustrate the expected exceptions. In a complete test program, a helper catches the expected exception so the program can continue running the remaining tests.

### 4.1. Slices Do Not Retain References to the Source Array Either

```java
char[] data = {'x', 'y', 'z'};
String part = String.copyValueOf(data, 1, 2);
data[1] = 'Q';

System.out.println(part.equals("yz"));            // true
System.out.println(String.valueOf(data).equals("xQz")); // true
```

Slice bounds are validated when creating the string; after copying, mutations to the array do not affect the created string. When validating input bounds yourself, check `offset` first and then check `count <= length-offset` to avoid overflowing `int` by adding two unvalidated numbers.

## 5. Overloads and Null: Same API Name, Different Behavior

`String.valueOf` has multiple overloads, so **the argument type determines the logic**:

```java
String objectValue = String.valueOf((Object) null);
System.out.println(objectValue.equals("null")); // true
```

The `Object` overload with null returns a four-character string `"null"`. Meanwhile:

```java
String.valueOf((char[]) null); // NullPointerException
```

The `char[]` overload with null must read the array contents to construct the string, so it throws `NullPointerException`. For a literal `String.valueOf(null)`, the compiler selects the more specific `char[]` overload over `Object`; therefore, never assume every null becomes `"null"`.

A **truly empty array** behaves completely differently from null:

```java
String empty = String.valueOf(new char[0]);
System.out.println(empty.isEmpty()); // true
```

Watch out for another overload trap:

```java
char[] letters = {'o', 'k'};
String direct = String.valueOf(letters);          // "ok"
String asObject = String.valueOf((Object) letters);
```

`asObject` is the result of `toString()` on the array object, typically looking like `"[C@..."` (an object identity hash that varies across runs), **not** `"ok"`. When an `Object`-typed value might hold a `char[]`, handle it explicitly if the requirement is to turn the array into text.

## 6. Unicode Boundaries: `char` Is Not Always One Visible Character

Each `char` stores **one UTF-16 code unit**. A non-BMP Unicode code point can require *two* consecutive `char` values (a surrogate pair). Example using escapes to avoid terminal font dependencies:

```java
String symbol = "\uD83D\uDE00"; // U+1F600
char[] units = symbol.toCharArray();

System.out.println(units.length == 2);                // true
System.out.println(symbol.codePointCount(0, 2) == 1);  // true
System.out.println(String.valueOf(units).equals(symbol)); // true
```

`String.valueOf(char[])` preserves the array's UTF-16 sequence. However, slicing `offset=0,count=1` on a surrogate pair captures only **half of the pair**, failing to represent the original code point. Do not slice text by `char` indices if the business requirement is slicing by Unicode code points or grapheme clusters; determine the required character unit and include tests for Unicode data.

A `String` created from `char[]` can contain unpaired surrogates; constructing a `String` **does not automatically guarantee the data is valid for every encoding or protocol requirement**.

## 7. Another `int` Parameter Boundary: `String.repeat(count)`

`String.repeat(int)` accepts an `int` repetition count:

```java
System.out.println("x".repeat(0).isEmpty());     // true
System.out.println("x".repeat(3).equals("xxx")); // true
```

For `count < 0`, the API throws `IllegalArgumentException`:

```java
"x".repeat(-1); // IllegalArgumentException
```

Do not use `"x".repeat(Integer.MAX_VALUE)` in routine unit tests to "test the upper bound": the allocation can consume massive memory or throw `OutOfMemoryError`. For application-imposed limits, test the count validation rule **before calling** the allocating API.

## 8. Complete Runnable Test Program

Create the file **`StringBoundaryDemo.java`** in UTF-8. The program uses only the JDK standard library; it includes helpers that verify conditions and exception types directly, **without depending on the `-ea` flag** for Java assertions.

```java
public class StringBoundaryDemo {
    private static void check(String label, boolean condition) {
        if (!condition) {
            throw new AssertionError(label + " FAILED");
        }
        System.out.println(label + "=PASS");
    }

    private static void expectError(
            String label,
            Class<? extends RuntimeException> expected,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException error) {
            if (!expected.isInstance(error)) {
                throw new AssertionError(
                        label + " wrong exception", error);
            }
            System.out.println(label + "=PASS");
            return;
        }
        throw new AssertionError(label + " did not throw");
    }

    public static void main(String[] args) {
        check("intMin",
                String.valueOf(Integer.MIN_VALUE).equals("-2147483648"));
        check("intMax",
                String.valueOf(Integer.MAX_VALUE).equals("2147483647"));
        check("longMin",
                String.valueOf(Long.MIN_VALUE)
                        .equals("-9223372036854775808"));
        check("longMax",
                String.valueOf(Long.MAX_VALUE)
                        .equals("9223372036854775807"));
        check("zero", String.valueOf(0).equals("0"));

        expectError("parseAboveMax", NumberFormatException.class,
                () -> Integer.parseInt("2147483648"));
        expectError("parseBelowMin", NumberFormatException.class,
                () -> Integer.parseInt("-2147483649"));

        char[] letters = {'J', 'a', 'v', 'a'};
        String byValue = String.valueOf(letters);
        String byCopy = String.copyValueOf(letters);
        String byConstructor = new String(letters);
        letters[0] = 'L';

        check("arraySnapshots",
                byValue.equals("Java")
                        && byCopy.equals("Java")
                        && byConstructor.equals("Java"));
        check("sourceUpdated",
                String.valueOf(letters).equals("Lava"));

        StringBuilder builder = new StringBuilder("alpha");
        String frozen = builder.toString();
        builder.setCharAt(0, 'A');
        builder.append('!');

        check("builderSnapshot",
                frozen.equals("alpha")
                        && builder.toString().equals("Alpha!"));

        char[] data = {'x', 'y', 'z'};
        String slice = String.copyValueOf(data, 1, 2);
        data[1] = 'Q';
        check("sliceSnapshot", slice.equals("yz"));
        check("emptySlice",
                String.valueOf(data, data.length, 0).isEmpty());

        expectError("badOffset", IndexOutOfBoundsException.class,
                () -> String.valueOf(data, -1, 1));
        expectError("badCount", IndexOutOfBoundsException.class,
                () -> String.copyValueOf(data, 1, 3));
        expectError("nullCharArray", NullPointerException.class,
                () -> String.valueOf((char[]) null));
        check("nullObject",
                String.valueOf((Object) null).equals("null"));

        String symbol = "\uD83D\uDE00";
        check("supplementaryCodePoint",
                symbol.length() == 2
                        && symbol.codePointCount(0, symbol.length()) == 1
                        && String.valueOf(symbol.toCharArray())
                                .equals(symbol));

        check("repeatZero", "x".repeat(0).isEmpty());
        expectError("repeatNegative", IllegalArgumentException.class,
                () -> "x".repeat(-1));
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 StringBoundaryDemo.java
java StringBoundaryDemo
```

**Exact stdout if all tests pass:**

```text
intMin=PASS
intMax=PASS
longMin=PASS
longMax=PASS
zero=PASS
parseAboveMax=PASS
parseBelowMin=PASS
arraySnapshots=PASS
sourceUpdated=PASS
builderSnapshot=PASS
sliceSnapshot=PASS
emptySlice=PASS
badOffset=PASS
badCount=PASS
nullCharArray=PASS
nullObject=PASS
supplementaryCodePoint=PASS
repeatZero=PASS
repeatNegative=PASS
```

These `PASS` lines do not merely print values—they confirm tests match the **expected values** or **specified exception classes**. When a case fails, the program throws `AssertionError` so CI or terminal runs do not accidentally report success.

## 9. Translating the Tests into JUnit 5

In a project with the **JUnit Jupiter** dependency, use `assertEquals` and `assertThrows` so the framework reports each case individually. This snippet is **a test class requiring JUnit 5 on the classpath**, not a plain-JDK program runnable with the two commands above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class StringUtilityBoundaryTest {
    @Test
    void convertsIntExtremesExactly() {
        assertEquals("-2147483648",
                String.valueOf(Integer.MIN_VALUE));
        assertEquals("2147483647",
                String.valueOf(Integer.MAX_VALUE));
    }

    @Test
    void copyingCharsDoesNotExposeMutableArray() {
        char[] source = {'J', 'a', 'v', 'a'};
        String snapshot = String.copyValueOf(source);
        source[0] = 'L';

        assertEquals("Java", snapshot);
        assertEquals("Lava", String.valueOf(source));
    }

    @Test
    void invalidSliceFailsWithExpectedException() {
        char[] data = {'x', 'y', 'z'};
        assertThrows(IndexOutOfBoundsException.class,
                () -> String.valueOf(data, 1, 3));
    }

    @Test
    void integerTextOutsideRangeFails() {
        assertThrows(NumberFormatException.class,
                () -> Integer.parseInt("2147483648"));
    }
}
```

When testing many input pairs, JUnit Jupiter *parameterized tests* can group input and expected tables. When testing extreme boundary behavior, do not check only that the test "did not crash": assert both the before/after state of source data and the contract of the created string.

## 10. Common Testing Mistakes

| Mistake | Why it is problematic | Fix |
| --- | --- | --- |
| Testing only small positive numbers | Misses minimum negative boundary bugs | Test `MIN_VALUE`, `MAX_VALUE`, `-1`, `0`, `1` |
| Computing expected using the method under test | Test can always pass | Compare against independently determined literals |
| Using `Math.abs(Integer.MIN_VALUE)` to format | `int` overflow | Use existing numeric conversion APIs and test extremes |
| Reading the char array only before modifying | Does not prove snapshot independence | Mutate the source *after* copying and verify the old string |
| Holding a `CharSequence` and assuming immutability | It could be a `StringBuilder` | Call `toString()` to capture a snapshot when needed |
| Confusing `offset,count` with start/end | Wrong slice or exception | Test full, empty, and out-of-bounds ranges |
| Assuming every null turns into `"null"` | Null `char[]` throws NPE | Pick explicit overload types; test each case separately |
| Calling `String.valueOf((Object) chars)` | Produces array object description | Call the `char[]` overload when text is needed |
| Slicing in the middle of a surrogate pair | Can produce data not representing the desired code point | Design around code points/graphemes appropriately |
| Testing `repeat` with huge counts | Can cause out-of-memory failures | Test negative, 0, small positive counts; validate business limits separately |
| Catching any `Exception` and reporting PASS | Hides wrong exception types | Use `assertThrows` or a helper checking exception class |
| Using `assert` without enabling `-ea` | Java assertions may be disabled | Use JUnit or a helper that always evaluates conditions |

## 11. Self-Check Exercises

**Exercise 1.** After the following code, what are `first` and `second`?

```java
char[] data = {'a', 'b', 'c'};
String first = String.valueOf(data);
data[1] = 'X';
String second = String.valueOf(data);
```

**Answer:** `first = "abc"`, `second = "aXc"`. They are two snapshots taken at two different moments.

**Exercise 2.** Is `String.valueOf(data, data.length, 0)` valid when `data` is a non-null array?

**Answer:** Yes, this is an empty slice at the end of the array and produces `""`.

**Exercise 3.** How do `String.valueOf((Object) null)` and `String.valueOf((char[]) null)` differ?

**Answer:** The `Object` overload returns `"null"`; the `char[]` overload throws `NullPointerException`.

**Exercise 4.** Why does `Integer.parseInt("2147483648")` throw an error?

**Answer:** The string represents a value larger than `Integer.MAX_VALUE`, so it is outside the `int` range.

**Exercise 5.** After taking `String snapshot = builder.toString()` and then calling `builder.append("!")`, does `snapshot` change?

**Answer:** No. `String` is immutable; `StringBuilder` can still continue mutating.

## Takeaways

**Integers:** test both extremes, negative signs, zero, and out-of-range text; APIs that convert numbers to strings and APIs that parse strings into numbers have two distinct contracts.

**Mutable character data:** capture snapshots via `String.valueOf(char[])`, `String.copyValueOf(char[])`, or `StringBuilder.toString()`, mutate the source data, and confirm the old snapshot is unchanged. Mind `Object`/`char[]` overloads, `offset/count` slices, nulls, and UTF-16 Unicode.

**Good tests:** compare against independent expected values, assert exact exception types, keep test data small, and ensure tests are repeatable in any environment.

### Official Java Documentation

- [Java SE 21 — String: valueOf, copyValueOf, repeat](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)
- [Java SE 21 — Integer and parseInt](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Integer.html)
- [Java SE 21 — Long](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Long.html)
- [Java SE 21 — StringBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StringBuilder.html)
- [Java SE 21 — Character, UTF-16, and code points](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Character.html)
