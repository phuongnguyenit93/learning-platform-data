# Java 11+ — `String.repeat(int count)` with Zero, Negative, and Very Large Counts

## 1. What does `repeat` repeat?

Starting in **Java 11**, the `java.lang.String` class has the method:

```java
public String repeat(int count)
```

The method returns a string constructed by **concatenating the original string `count` consecutive times**. It does not insert spaces, delimiters, or newline characters; nor does it mutate the original `String` object because `String` is immutable.

```java
"ab".repeat(3)     // "ababab"
"-".repeat(5)      // "-----"
"Hi\n".repeat(2)   // "Hi\nHi\n": the newline already belonged to the source string
```

`count` is the number of times to repeat **the whole string**, not the number of characters you want to receive; the type of `count` is `int`. The rules for zero, negative numbers, and very large numbers still apply in modern Java.

## 2. `count == 0`: returns the empty string

For **any non-null source string**, including multi-character strings or strings containing Unicode, `repeat(0)` returns `""`:

```java
"Java".repeat(0)       // ""
"🌍".repeat(0)          // ""
"".repeat(0)           // ""
"abc".repeat(0).length() // 0
```

This is not a bug: concatenating 0 copies leaves nothing in the result. `repeat(0)` does **not** return the source string, a space, or the text string `"null"`.

Distinguish three easily confused cases:

- `"abc".repeat(0)` → `""` because the count is 0.
- `"".repeat(1_000_000)` → `""` because the source string is empty even though the positive count is huge.
- `((String) null).repeat(0)` → **`NullPointerException`** because there is no object on which to invoke the method; `repeat` is never entered.

`repeat(0)` is useful when generating indentation or separator strings with a computed count, but consider whether 0 is valid in business logic. If at least one copy is required, check `count >= 1` **before** calling the method.

## 3. `count < 0`: always throws `IllegalArgumentException`

`String.repeat` does not interpret a negative number as "repeat 0 times", "repeat in reverse", or "remove characters". A negative count makes no sense and causes an error:

```java
"ab".repeat(-1);          // IllegalArgumentException
"ab".repeat(-100);        // IllegalArgumentException
"".repeat(-1);            // IllegalArgumentException, even when the source string is empty
```

**Point to remember:** when `count < 0`, the error occurs **even if the source string is empty**. The negative-value check runs before the rule that returns `""` for an empty string.

This is an unchecked exception (`IllegalArgumentException` extends `RuntimeException`): you can let it propagate to the input handler, or proactively reject invalid data. For instance, when an application wants to treat negative numbers as input errors:

```java
if (count < 0) {
    throw new IllegalArgumentException("count must be >= 0");
}
String result = text.repeat(count);
```

Do not silently clamp negative numbers to 0 unless the business specification explicitly requires it: silently altering inputs can mask upstream calculation bugs. Do not depend on the **JDK's exception message text**; the `IllegalArgumentException` type is the reliable API contract.

## 4. Very large `count`: length limits, memory, and integer overflow

When `count` is positive and `text` is non-empty, mathematically:

```text
UTF-16 code units in result = text.length() × count
```

The result must be represented as a single `String`. That has the following consequences:

1. **Length exceeds representable limit:** `String.length()` returns `int`. If the required number of UTF-16 units exceeds `Integer.MAX_VALUE`, the request definitely cannot be represented as a valid `String`. OpenJDK may throw `OutOfMemoryError` upon detecting that the implementation limit is exceeded.
2. **Length within `int` can still exhaust memory:** creating a huge output string requires a large memory block, and the JVM may throw `OutOfMemoryError` due to heap/array limits or actual memory conditions.
3. **Cost scales with output size:** a string of length N occupies memory proportional to N and requires copying data to build the result; `repeat` does not create a "virtual repeated string" computed lazily on read.
4. **There is no single safe count threshold for every string:** `"x".repeat(n)` and `"a long string".repeat(n)` have different output sizes. A count being valid as an `int` is not enough to guarantee feasibility.

Example **only for size analysis, without calling `repeat` to allocate**:

```java
int count = Integer.MAX_VALUE; // 2_147_483_647
String text = "ab";

long required = (long) text.length() * count;
// required == 4_294_967_294 (> Integer.MAX_VALUE)
```

Because `"ab"` has 2 UTF-16 units, the hypothetical result is too long for `String.length()`. Calling `"ab".repeat(Integer.MAX_VALUE)` directly can lead to `OutOfMemoryError` in OpenJDK. In particular, do not test `"x".repeat(Integer.MAX_VALUE)` just to "see if it works": the logical length fits in `int`, yet allocation can consume huge amounts of memory.

**`int` overflow trap:** do not write a limit check like `text.length() * count > limit` if both operands are `int`. The multiplication can overflow **before** the comparison. For example, `2 * Integer.MAX_VALUE` evaluated as `int` produces `-2`, causing the check to fail. Cast one operand to `long` **before multiplying**:

```java
long required = (long) text.length() * count;
if (required > maxAllowedUtf16Units) {
    throw new IllegalArgumentException("output too large");
}
```

Using `long` here is appropriate because the product of two non-negative `int`s still fits in `long`. The `maxAllowedUtf16Units` limit should be set by the application based on real data and available resources; exceeding this check is a **sufficient condition to reject**, while passing it is **not** a guarantee that allocation will succeed. Do not use `catch (OutOfMemoryError)` as a routine input-limiting mechanism.

### Important exception for an empty source string

`"".repeat(Integer.MAX_VALUE)` still returns `""` without allocating a huge string, because there is no data to repeat. However, `"".repeat(-1)` still throws `IllegalArgumentException`. When evaluating size, check **both** `count` and the source string's length.

## 5. With Unicode, `length()` does not count code points

`String.repeat` concatenates **the entire source string content** in exact order. It does not convert Unicode, normalize the string, or split a visual character into separate repetitions.

Java `String.length()` counts **UTF-16 code units**; a Unicode code point outside the Basic Multilingual Plane usually occupies **two** UTF-16 units (a surrogate pair). For example, the character 🌍 has Java length 2 even though it displays as one symbol:

```java
String globe = "\uD83C\uDF0D"; // 🌍
String triple = globe.repeat(3);

triple.length();                         // 6 UTF-16 units
triple.codePointCount(0, triple.length()); // 3 code points
```

Thus, if a source string has `k` UTF-16 units and is repeated `n` times, a successful result will have `k × n` UTF-16 units. Do not infer memory size from the number of characters **visible** on screen: emoji, combining marks, and grapheme clusters can cause visible character count, code point count, and `length()` to differ. Repeating a string does not perform Unicode normalization.

When setting a limit for `repeat`, checking `text.length()` is a simple way to predict length **under the `String` API**. If the application needs to cap the number of **bytes in a file/HTTP response**, account for the output encoding (such as UTF-8) and actual data size; multiplying UTF-16 units does not replace a byte quota.

## 6. Runnable Java 11+ example and verified output

Save as **`RepeatEdgeCases.java`**:

```java
import java.util.Objects;

public final class RepeatEdgeCases {
    static String repeatBounded(String text, int count, long maxUtf16Units) {
        Objects.requireNonNull(text, "text");

        if (count < 0) {
            throw new IllegalArgumentException("negative count");
        }
        if (maxUtf16Units < 0) {
            throw new IllegalArgumentException("negative limit");
        }

        long needed = (long) text.length() * count;
        if (needed > maxUtf16Units) {
            throw new IllegalArgumentException("too large");
        }
        return text.repeat(count);
    }

    public static void main(String[] args) {
        String pattern = "ab";

        System.out.println("zero=<" + pattern.repeat(0) + ">");
        System.out.println("one=<" + pattern.repeat(1) + ">");
        System.out.println("three=<" + pattern.repeat(3) + ">");

        try {
            pattern.repeat(-2);
        } catch (IllegalArgumentException e) {
            System.out.println("negative=IllegalArgumentException");
        }

        try {
            "".repeat(-1);
        } catch (IllegalArgumentException e) {
            System.out.println("empty-negative=IllegalArgumentException");
        }

        System.out.println("empty-huge=<" + "".repeat(Integer.MAX_VALUE) + ">");

        String globe = "\uD83C\uDF0D";
        String globes = globe.repeat(3);
        System.out.println("unicode-units=" + globes.length());
        System.out.println(
                "unicode-codepoints=" +
                globes.codePointCount(0, globes.length()));

        long hypothetical = (long) pattern.length() * Integer.MAX_VALUE;
        System.out.println("large-units=" + hypothetical);

        try {
            repeatBounded(pattern, Integer.MAX_VALUE, 1000);
        } catch (IllegalArgumentException e) {
            System.out.println("large=rejected-by-limit");
        }

        System.out.println("bounded=<" + repeatBounded(pattern, 3, 1000) + ">");
    }
}
```

Compile and run with JDK 11 or later. The `--release 11` flag checks both syntax and Java 11 API compatibility:

```bash
javac --release 11 RepeatEdgeCases.java
java RepeatEdgeCases
```

Exact stdout output:

```text
zero=<>
one=<ab>
three=<ababab>
negative=IllegalArgumentException
empty-negative=IllegalArgumentException
empty-huge=<>
unicode-units=6
unicode-codepoints=3
large-units=4294967294
large=rejected-by-limit
bounded=<ababab>
```

Explanation of key points:

- `zero=<>` illustrates the empty string using `< >` brackets, avoiding mistaking it for a blank line.
- The two `negative` lines catch the exact exception type, even when the source string is `""`.
- `empty-huge=<>` is the case where the count is huge yet the result remains empty.
- `unicode-units=6` and `unicode-codepoints=3` demonstrate the difference between UTF-16 units and code points.
- `large-units=4294967294` only precomputes the size using `long`; the example does **not** allocate a huge string.
- `repeatBounded` rejects output exceeding the 1,000 UTF-16 unit cap before calling `repeat`. This cap is illustrative; an application must pick an appropriate limit.

## 7. If you genuinely need to output huge amounts of data

If the goal is to **write millions of copies to a file or I/O stream**, you do not necessarily have to construct one massive `String`. You can write incrementally to a streaming `Writer` (such as `BufferedWriter` wrapping `FileWriter`):

```java
// Illustrative snippet inside a class importing java.io.IOException and java.io.Writer.
static void repeatToWriter(Writer writer, String piece, int count)
        throws IOException {
    if (count < 0) {
        throw new IllegalArgumentException("negative count");
    }
    for (int i = 0; i < count; i++) {
        writer.write(piece);
    }
}
```

This avoids materializing the entire result in a single `String` provided `writer` actually streams/buffers chunks outward; do **not** use `StringWriter` if the goal is to avoid keeping data in RAM. You must still enforce sensible limits on time, repetition count, and total output size, because streaming does not eliminate I/O cost. If a single `String` must be returned, bound its length before calling `repeat` as in section 6.

## 8. Common reasoning errors

| Misconception | Correct understanding |
| --- | --- |
| “`repeat(0)` preserves the original string.” | `repeat(0)` always returns the empty **value** `""`. |
| “If the source string is empty, `repeat(-1)` is also empty.” | A negative count always throws `IllegalArgumentException`. |
| “The count is an `int`, so the result can definitely be created.” | `int` only bounds the input count, not the output capacity. |
| “Just check `text.length() * count` using `int`.” | Can overflow; multiply after casting to `long`. |
| “`Integer.MAX_VALUE` is the number of characters that can be allocated.” | That is the limit of `length()`'s return type; memory/internal limits can be much smaller. |
| “`String.repeat` truncates automatically when RAM runs low.” | It does not truncate; the operation can fail with `OutOfMemoryError`. |
| “`length()` equals the number of emoji/code points.” | `length()` counts UTF-16 units, which can differ from code points and graphemes. |
| “Catching `OutOfMemoryError` is enough to handle oversized input.” | Enforce limits **before allocation**; `OutOfMemoryError` can threaten process stability. |
| “`repeat` automatically inserts separators between copies.” | The method concatenates verbatim without inserting separators. |

## 9. Practical application checklist

1. Decide whether `count` may be 0. If yes, accept `""` as a valid result.
2. Reject `count < 0` per the API contract, even when the source is empty.
3. If `text` can be `null`, handle `null` explicitly before calling; `repeat(0)` does not rescue a `null` reference.
4. For large strings, compute `(long) text.length() * count` and check both business limits and available resources.
5. Distinguish UTF-16 units, code points, visible characters, and output bytes when working with Unicode.
6. If a huge result is only meant for external output, consider streaming writes instead of building a single `String`.

### Official documentation

- [Oracle Java 11 API — `String.repeat(int)`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html#repeat(int))
- [Oracle Java 25 API — `String.repeat(int)` and `String.length()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#repeat(int))
- [OpenJDK 17 — implementation source of `String.repeat(int)`](https://github.com/openjdk/jdk17/blob/master/src/java.base/share/classes/java/lang/String.java)