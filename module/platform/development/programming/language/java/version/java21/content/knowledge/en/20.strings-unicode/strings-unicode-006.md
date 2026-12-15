# StringBuffer.repeat and Choosing the Right String Structure

Java 21 adds two `repeat(...)` overloads to `StringBuffer` and `StringBuilder`, making it possible to repeatedly append a Unicode code point or a `CharSequence` into a buffer without manually writing an `append` loop. Choosing among `String`, `StringBuilder`, `StringBuffer`, and `StringJoiner` still depends on your purpose: an immutable string, building a mutable string, sharing a buffer across multiple threads, or joining multiple values with a delimiter.

`StringBuffer.repeat(...)` modifies the current buffer and returns that same buffer so calls can be chained. The two overloads taking `int codePoint` and `CharSequence` have different meanings. When working with Unicode, keep in mind that a code point is not synonymous with a display character (grapheme cluster), and `StringBuffer.length()` counts UTF-16 units rather than code points.

## 1. StringBuffer.repeat added in Java 21

Java 21 provides two methods:

```java
StringBuffer repeat(int codePoint, int count)
StringBuffer repeat(CharSequence cs, int count)
```

- `repeat(int codePoint, int count)`: appends the specified code point `count` times to the buffer.
- `repeat(CharSequence cs, int count)`: appends the entire character sequence `cs` `count` times to the buffer.
- `count == 0`: adds no content.
- `count < 0`: throws `IllegalArgumentException`.
- The overload taking `CharSequence` does not accept `null`; passing `null` causes a `NullPointerException`.
- The overload taking a code point requires a valid code point; an invalid value causes an `IllegalArgumentException`.

Both methods modify the current `StringBuffer` object and return a reference to that buffer. They do not create a new `StringBuffer` for the result.

## 2. Using repeat(int codePoint, int count)

The overload taking `int` is suitable when you want to repeat a Unicode code point, such as dots, decorative symbols, or emojis:

```java
public class RepeatCodePointDemo {
    public static void main(String[] args) {
        StringBuffer output = new StringBuffer();

        output.append("Loading");
        output.repeat('.', 3);

        System.out.println(output); // Loading...

        StringBuffer rockets = new StringBuffer();
        rockets.repeat(0x1F680, 3); // U+1F680: ROCKET

        System.out.println(rockets); // 🚀🚀🚀
        System.out.println(rockets.length());
        System.out.println(rockets.codePointCount(0, rockets.length()));
    }
}
```

Output with three rocket emojis:

```text
🚀🚀🚀
6
3
```

The rocket lies outside the Basic Multilingual Plane, so each code point is encoded using a UTF-16 surrogate pair. Therefore, three code points occupy six `char`s in the buffer. `length()` returns the number of UTF-16 units; `codePointCount(...)` counts the number of code points in the specified range.

You can pass a `char` such as `'.'` to the `int` overload because `char` is widened to `int`. For supplementary characters such as emojis, use an `int` code point value or the appropriate `Character` API; a supplementary code point cannot be represented by a single `char`.

## 3. Using repeat(CharSequence cs, int count)

The overload taking `CharSequence` repeats the entire passed-in sequence. Use it when the unit to repeat consists of multiple code points or multiple UTF-16 units:

```java
public class RepeatSequenceDemo {
    public static void main(String[] args) {
        StringBuffer line = new StringBuffer("+");
        line.repeat("-", 20);
        line.append('+');

        System.out.println(line); // +--------------------+

        StringBuffer family = new StringBuffer();
        String familyEmoji = "👨‍👩‍👧‍👦";
        family.repeat(familyEmoji, 2);

        System.out.println(family);
    }
}
```

The family emoji string contains multiple code points joined by Zero Width Joiners (ZWJ). Repeating the entire `CharSequence` preserves that code point sequence in each repetition. Repeating only an individual code point may no longer produce the same displayed character.

Another example is the letter `e` combined with a combining acute accent:

```java
String decomposed = "e\u0301"; // e + COMBINING ACUTE ACCENT

StringBuffer text = new StringBuffer();
text.repeat(decomposed, 3);

System.out.println(text); // ééé
```

Here, `repeat(decomposed, 3)` repeats the entire sequence of the base letter and the combining mark. `repeat('e', 3)` only repeats the letter `e` and does not automatically include the combining mark.

## 4. A code point is not always a display character

Unicode has several concepts that must be distinguished:

- **UTF-16 code unit:** a 16-bit `char` value in Java. `String.length()` and `StringBuffer.length()` return the number of code units.
- **Code point:** a value in the Unicode codespace. A code point can occupy one or two UTF-16 code units.
- **Grapheme cluster:** the unit of text a user typically perceives as a single displayed character. A grapheme cluster can consist of multiple code points, such as a base letter and combining mark or an emoji sequence joined with ZWJ.

Therefore, `repeat(int codePoint, count)` repeats a code point, not a general grapheme cluster. If you need to repeat an entire displayed character formed from multiple code points, pass the whole sequence as a `CharSequence`.

| Data | Number of code points | Number of UTF-16 code units (typical) | Appropriate repeat call |
|---|---:|---:|---|
| `A` | 1 | 1 | `repeat('A', count)` |
| `🚀` | 1 | 2 | `repeat(0x1F680, count)` |
| `e` + combining acute accent | 2 | 2 | `repeat("e\u0301", count)` |
| Family emoji with ZWJ | Multiple | Multiple | `repeat(familySequence, count)` |

Do not use `charAt(index)` or iterate `char` by `char` if the goal is general Unicode code point processing; doing so can split a surrogate pair. For code point processing, use `codePointAt`, `codePoints`, `Character.charCount`, and the corresponding APIs.

## 5. repeat on StringBuffer and StringBuilder

`StringBuffer` and `StringBuilder` are both mutable strings, and Java 21 provides `repeat(...)` on both. The main difference is synchronization:

| Characteristic | String | StringBuilder | StringBuffer |
|---|---|---|---|
| Mutable after creation? | No | Yes | Yes |
| `repeat(...)` on the receiver itself? | No; `String.repeat(int)` returns a new `String` | Yes | Yes |
| Instance methods synchronized? | Not applicable because immutable | No | Yes |
| Common use cases | Immutable string values | Building strings in a single thread or single task | Mutable buffer shared across multiple threads when per-operation synchronization is needed |

Example of the same operation with `StringBuilder`:

```java
StringBuilder builder = new StringBuilder("ID-");
builder.repeat('0', 5);
builder.append(42);

System.out.println(builder); // ID-0000042
```

If the buffer is only used by a single thread, `StringBuilder` is usually the right choice. If you genuinely need a mutable buffer accessed by multiple threads, `StringBuffer` provides method-level synchronization. However, that does not automatically make a sequence of multiple calls atomic.

For example, two threads can interleave between `append("A")` and `append("B")`; each individual call is synchronized, but the pair as a whole is not guaranteed to run consecutively. If a group of operations must not interleave, synchronize on the buffer itself:

```java
synchronized (buffer) {
    buffer.append("prefix-");
    buffer.repeat('.', 3);
    buffer.append("-suffix");
}
```

In real-world applications, it is usually easier to manage if each task builds its string in its own buffer and then converts the result into an immutable `String` for sharing.

## 6. Distinguishing String.repeat and StringBuffer.repeat

`String.repeat(int count)` has been available since Java 11. It returns a new `String` containing the original string repeated; it does not mutate the original string. `StringBuffer.repeat(...)` was added in Java 21 and appends directly into a mutable buffer.

```java
String token = "ab";
String repeated = token.repeat(3);

System.out.println(repeated); // ababab
System.out.println(token);    // ab

StringBuffer buffer = new StringBuffer("prefix-");
buffer.repeat(token, 3);

System.out.println(buffer);   // prefix-ababab
```

Choose based on the desired result:

- Already have a `String` and want to produce a repeated `String`: use `String.repeat(count)`.
- Building a large string via multiple append/repeat operations: use `StringBuilder` or `StringBuffer` depending on synchronization requirements.
- Simply need to add a repeated segment to an existing buffer: use `buffer.repeat(...)`.

There is no need to convert every `String.repeat` call into `StringBuffer`. If the desired result is an immutable value and only a single repetition is needed, `String.repeat` expresses the intent directly.

## 7. When to use StringJoiner or String.join?

`repeat` is for repeating identical content. When joining multiple elements with a delimiter, `StringJoiner`, `String.join`, or `Collectors.joining` is more suitable.

```java
import java.util.StringJoiner;

StringJoiner joiner = new StringJoiner(", ", "[", "]");
joiner.add("Java");
joiner.add("Unicode");
joiner.add("Strings");

System.out.println(joiner); // [Java, Unicode, Strings]
```

Or joining a collection of strings:

```java
String languages = String.join(" | ", "Java", "Kotlin", "Scala");
System.out.println(languages); // Java | Kotlin | Scala
```

Do not use `repeat` to emulate joining a list of different elements. Choose the API that accurately reflects the data structure and delimiter you need to produce.

## 8. Handling count, capacity, and input data

Repeating a very long string many times can cause the buffer to grow significantly in size. Before calling `repeat`, validate `count` and cap the output size if values come from an external request or file.

For example, validating the repeat count and estimating size in UTF-16 code units:

```java
static StringBuffer repeatWithLimit(String text, int count, int maxChars) {
    if (text == null) {
        throw new NullPointerException("text");
    }
    if (count < 0) {
        throw new IllegalArgumentException("count must not be negative");
    }

    long requiredChars = (long) text.length() * count;
    if (requiredChars > maxChars) {
        throw new IllegalArgumentException("Output is too large");
    }

    StringBuffer buffer = new StringBuffer((int) requiredChars);
    return buffer.repeat(text, count);
}
```

The multiplication is performed in `long` to avoid integer overflow when estimating the size. `maxChars` is an application-chosen business limit; it is not a universal Java limit. Allocation can still fail if memory is insufficient, so a length check should not be treated as a guarantee that allocation will succeed.

When the output size is known in advance, passing an appropriate initial capacity can reduce buffer reallocations. Do not set an excessively huge capacity merely to avoid resizing; doing so can retain more memory than needed. For user-supplied data, bound `count` and total size before constructing the string to avoid unexpected memory consumption.

## 9. Common mistakes

| Issue | Cause | Solution |
|---|---|---|
| `IllegalArgumentException` when calling `repeat` | Negative `count` or invalid code point | Validate input before calling |
| `NullPointerException` with the `CharSequence` overload | The `cs` argument is `null` | Define a null policy and check beforehand |
| Emojis counted as more than the repeat count | `length()` counts UTF-16 code units, not code points | Use `codePointCount(...)` when counting code points |
| Combining marks or emojis render unexpectedly | Only one code point was repeated while the displayed character consists of multiple code points | Repeat the entire `CharSequence` representing the grapheme cluster |
| Using `StringBuffer` yet append operations still interleave | Per-method synchronization does not guarantee a sequence of method calls is atomic | Synchronize on the same buffer around the group of operations or use a separate buffer per task |
| Using `StringBuffer` in single-threaded code without reason | Choosing a structure with unnecessary synchronization | Prefer `StringBuilder` if the buffer belongs to a single thread |
| Sharp memory spike during `repeat` | `count` or repeated content is too large | Enforce output limits, check sizes, and measure allocation levels |

## 10. Checklist for choosing a string structure

- Use `String` for immutable values that are easy to share and pass between components.
- Use `String.repeat(count)` when you need to create a repeated `String` from an existing `String`.
- Use `StringBuilder` to build mutable strings within a single thread or isolated task.
- Use `StringBuffer` when you need a mutable buffer with per-method synchronization; add explicit synchronization if a group of calls must be atomic.
- Use `repeat(int codePoint, count)` when you want to repeat a single Unicode code point.
- Use `repeat(CharSequence, count)` when the repeated unit may contain multiple code points, combining marks, or ZWJ.
- Distinguish UTF-16 code units, code points, and grapheme clusters when measuring length or handling display characters.
- Use `StringJoiner` or `String.join` to join different elements with a delimiter.
- Validate `count`, `null`, and size limits before building large strings from external data.
- Only optimize capacity or choose a structure for performance after identifying the workload and measuring appropriately.

`StringBuffer.repeat` cleanly expresses repeated appending directly on a buffer, while choosing among `String`, `StringBuilder`, `StringBuffer`, and `StringJoiner` depends on immutability, mutability, cross-thread sharing, and the shape of the data being assembled. With Unicode, pick the overload matching the unit you want to repeat: a single code point or the entire sequence of code points forming the displayed content.
