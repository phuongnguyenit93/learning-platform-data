# CharSequence.isEmpty and the Zero-Length Contract in Java 15

> **Objective:** Properly understand the `CharSequence.isEmpty()` method added in Java 15, the `length() == 0` contract, how to use it consistently with `String`, `StringBuilder`, `StringBuffer`, `CharBuffer`, and custom `CharSequence` types; and distinguish an empty sequence from `null`, whitespace-only strings, invisible characters, and the case of a buffer that has been read to the end. All knowledge and examples use **stable APIs that still apply in modern Java**, without requiring preview features or obsolete patterns.

## 1. Why Does `CharSequence.isEmpty()` Exist?

`CharSequence` is a common interface for objects representing a sequence of characters, including `String`, `StringBuilder`, `StringBuffer`, `CharBuffer`, and custom implementations. Before Java 15, when a variable was declared with type `CharSequence`, an emptiness check was typically written as:

~~~java
static boolean empty(CharSequence value) {
    return value.length() == 0;
}
~~~

Since **Java 15**, the interface has the method:

~~~java
default boolean isEmpty() {
    return length() == 0;
}
~~~

This is the essence of the **default contract** according to the Java API: a `CharSequence` is empty if and only if its number of `char` elements equals **0**. `isEmpty()` can be called directly on a variable declared as `CharSequence` and used as a method reference in streams.

~~~java
CharSequence text = new StringBuilder();
System.out.println(text.isEmpty()); // true
~~~

**Distinguish the version milestones:** `String.isEmpty()` has existed since **Java 6**. What is worth learning in **Java 15** is bringing this check up to the **common `CharSequence` interface** via a `default method`. Therefore, anyone writing a method that accepts `CharSequence` does not have to cast it to `String` or convert it to a `String` just to check its length.

## 2. Exact Contract: `isEmpty()` Corresponds to `length() == 0`

The Javadoc specifies:

- `CharSequence.length()` returns the number of **16-bit `char` units** in the character sequence, i.e., the number of **UTF-16 code units**.
- The default implementation of `CharSequence.isEmpty()` returns `length() == 0`.
- If `length()` is greater than `0`, `isEmpty()` returns `false` by contract, even when all characters are whitespace or non-visible characters.
- The method takes no parameters, returns no content, and **does not clear characters**. It only inspects the current state of the sequence.

Verification table:

| Sequence at the time of call | `length()` | `isEmpty()` | Reason |
| --- | ---: | --- | --- |
| `""` | 0 | `true` | No `char` elements |
| `" "` | 1 | `false` | A space is one character |
| `"\t\n"` | 2 | `false` | One tab and one newline |
| `"0"` | 1 | `false` | The digit 0 is a character, not length 0 |
| `"\0"` | 1 | `false` | The NUL character still occupies one `char` |
| `"😀"` | 2 | `false` | This emoji uses two UTF-16 code units, even though it is one Unicode code point |

**Emptiness is a structural concept:** it does not mean "has no visible letters", "has no business content", or "has no data to process". If the real requirement is "contains nothing other than whitespace", see the section on `String.isBlank()` below.

**Do not confuse with Unicode code points:** `length()` counts 16-bit `char` values, not Unicode code points, grapheme clusters, or display width. For `"😀"`, `length() == 2` and `codePointCount(0, length()) == 1`; both counting methods lead to the conclusion that the sequence is **not empty**.

## 3. How Do `String`, `StringBuilder`, and `StringBuffer` Behave?

Because these types implement `CharSequence`, a generic API can check them using `isEmpty()`:

~~~java
CharSequence a = "";
CharSequence b = new StringBuilder();
CharSequence c = new StringBuffer("Java");

System.out.println(a.isEmpty()); // true
System.out.println(b.isEmpty()); // true
System.out.println(c.isEmpty()); // false
~~~

| Type | Mutable content? | Meaning of `isEmpty()` |
| --- | --- | --- |
| `String` | No; an immutable string | `length() == 0` of the created string |
| `StringBuilder` | Yes | `length() == 0` at the time of check |
| `StringBuffer` | Yes; supports synchronization on its methods | `length() == 0` at the time of check |
| A `CharSequence` variable pointing to the above objects | Depends on the actual object | Based on the contract of the actual implementation |

Example with a builder:

~~~java
StringBuilder builder = new StringBuilder();
System.out.println(builder.isEmpty()); // true

builder.append("Java");
System.out.println(builder.isEmpty()); // false

builder.setLength(0);
System.out.println(builder.isEmpty()); // true
~~~

**Important point:** A `StringBuilder` can be **empty in content while still retaining reserved memory**. `builder.isEmpty()` does not check `capacity()` and does not indicate whether the builder has released memory. The same object can transition from empty to non-empty after `append()` and back to empty after `setLength(0)`.

For `StringBuffer`, individual operations support synchronization, but a "check-then-act" sequence of operations does not automatically become an atomic transaction:

~~~java
if (!buffer.isEmpty()) {
    // If multiple threads modify the buffer concurrently, the state may have changed here.
}
~~~

When multithreaded logic requires a consistent state, appropriate synchronization or a snapshot must be designed. `isEmpty()` is a state check; it does **not** lock the content.

## 4. Distinguishing `isEmpty()`, `isBlank()`, and `null`

These three concepts are often used interchangeably, yet they carry different meanings:

- **`null`:** there is no `CharSequence` object on which to call a method. Calling `value.isEmpty()` on `null` throws `NullPointerException`.
- **Empty (`isEmpty()`):** the object exists and `length() == 0`.
- **Whitespace-only (`String.isBlank()`):** the object is a `String` and every code point in the string is considered whitespace according to `Character.isWhitespace`, or the string has no characters. `isBlank()` has been available since Java 11 and remains the API used today.

~~~java
String empty = "";
String spaces = " \t";

System.out.println(empty.isEmpty());  // true
System.out.println(empty.isBlank());  // true
System.out.println(spaces.isEmpty()); // false
System.out.println(spaces.isBlank()); // true
~~~

`CharSequence` **does not declare `isBlank()`**. If a method accepts any `CharSequence` and business logic needs to check for an empty or whitespace-only sequence, the straightforward approach is to convert it to `String` **when truly needed**:

~~~java
static boolean missingOrBlank(CharSequence value) {
    return value == null || value.toString().isBlank();
}
~~~

The snippet above is **a method placed inside a class**, not a complete program. `value.toString()` may create a copy of the data; for mutable objects, the moment the string is created also matters. In addition, `String.isBlank()`'s definition of "whitespace" is not every character that visually looks white across all languages, but follows `Character.isWhitespace`.

When you only require that there are no characters, **no `toString()` is needed**:

~~~java
static boolean absentOrEmpty(CharSequence value) {
    return value == null || value.isEmpty();
}
~~~

The expression uses **short-circuit `||`**: if `value == null` is true, Java does not evaluate the right-hand side. This is a safe pattern when an API accepts nullable values. Name the method accurately: "absent object or empty sequence" is different from "no useful content".

## 5. `CharBuffer`: Empty Means No Remaining Characters to Read

`java.nio.CharBuffer` is also a `CharSequence`, but requires special attention: `CharBuffer.length()` is defined as the number of characters **remaining between `position()` and `limit()`**, equivalent to `remaining()`. Therefore:

~~~java
java.nio.CharBuffer buffer =
        java.nio.CharBuffer.wrap("abc");

System.out.println(buffer.isEmpty());   // false
System.out.println(buffer.length());    // 3

buffer.position(buffer.limit());

System.out.println(buffer.isEmpty());   // true
System.out.println(buffer.length());    // 0
System.out.println(buffer.capacity());  // 3
~~~

After moving `position` to `limit`, the buffer has **no remaining elements**, so `isEmpty() == true` even though `capacity() == 3` and the backing storage has not necessarily been cleared. This does not mean the original string `"abc"` has disappeared.

For buffer-reading tasks, you can use `buffer.hasRemaining()` to express the intent "still has elements for the read loop":

~~~java
while (buffer.hasRemaining()) {
    char next = buffer.get();
    // Process next
}
~~~

**Choose by context:** `CharBuffer.isEmpty()` indicates that the character subsequence currently viewed through the buffer has length 0; `hasRemaining()` is usually more intuitive in a buffer-consuming loop. Do not use `capacity() == 0` to determine whether a buffer is out of data. Operations that alter `position/limit` can change the result of `isEmpty()` without modifying the bytes/chars in the buffer memory.

## 6. A Complete Program: Multiple Implementations Under One Contract

Create the file **CharSequenceEmptyDemo.java**, using **Java 17+**. In this example, `Slice` is a custom implementation using a `record`; it only implements the core methods of `CharSequence` and **inherits the default `isEmpty()`**. Records have been an official Java syntax since JDK 16, making them suitable for this program's Java 17+ level.

~~~java
import java.nio.CharBuffer;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

public class CharSequenceEmptyDemo {
    record Slice(String source, int start, int end) implements CharSequence {
        Slice {
            Objects.requireNonNull(source);
            Objects.checkFromToIndex(start, end, source.length());
        }

        @Override
        public int length() {
            return end - start;
        }

        @Override
        public char charAt(int index) {
            Objects.checkIndex(index, length());
            return source.charAt(start + index);
        }

        @Override
        public CharSequence subSequence(int from, int to) {
            Objects.checkFromToIndex(from, to, length());
            return new Slice(source, start + from, start + to);
        }

        @Override
        public String toString() {
            return source.substring(start, end);
        }
    }

    static boolean absentOrEmpty(CharSequence value) {
        return value == null || value.isEmpty();
    }

    public static void main(String[] args) {
        CharSequence empty = "";
        CharSequence spaces = " \t";
        CharSequence emoji = "😀";

        System.out.println("empty=" + empty.isEmpty());
        System.out.println("spacesEmpty=" + spaces.isEmpty());
        System.out.println("spacesBlank=" + spaces.toString().isBlank());
        System.out.println("emojiLength=" + emoji.length());
        System.out.println("emojiCodePoints="
                + emoji.toString().codePointCount(0, emoji.length()));

        StringBuilder builder = new StringBuilder();
        System.out.println("builderBefore=" + builder.isEmpty());
        builder.append("Java");
        System.out.println("builderAfter=" + builder.isEmpty());

        CharBuffer buffer = CharBuffer.wrap("abc");
        System.out.println("bufferBefore=" + buffer.isEmpty()
                + ",length=" + buffer.length());
        buffer.position(buffer.limit());
        System.out.println("bufferAfter=" + buffer.isEmpty()
                + ",length=" + buffer.length()
                + ",capacity=" + buffer.capacity());

        List<CharSequence> values = List.of(
                "", new StringBuilder(), " \t", "Java");
        List<String> nonEmpty = values.stream()
                .filter(Predicate.not(CharSequence::isEmpty))
                .map(CharSequence::toString)
                .toList();
        System.out.println("nonEmptySize=" + nonEmpty.size());
        System.out.println("firstNonEmptyBlank="
                + nonEmpty.get(0).isBlank());

        System.out.println("sliceEmpty="
                + new Slice("Java", 2, 2).isEmpty());
        System.out.println("sliceValue="
                + new Slice("Java", 1, 3));
        System.out.println("nullOrEmpty=" + absentOrEmpty(null));
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 CharSequenceEmptyDemo.java
java CharSequenceEmptyDemo
~~~

Standard output verified by running the actual program:

~~~text
empty=true
spacesEmpty=false
spacesBlank=true
emojiLength=2
emojiCodePoints=1
builderBefore=true
builderAfter=false
bufferBefore=false,length=3
bufferAfter=true,length=0,capacity=3
nonEmptySize=2
firstNonEmptyBlank=true
sliceEmpty=true
sliceValue=av
nullOrEmpty=true
~~~

**Explanation:**

1. `empty` contains 0 `char` units so it is empty; `spaces` contains a space and a tab so it is not empty, even though converting it to `String` and calling `isBlank()` returns true.
2. The emoji in the example has **two UTF-16 code units** but only one code point. `isEmpty()` does not depend on Unicode code point counting because the result is still non-zero.
3. `StringBuilder` transitions from empty to non-empty after `append("Java")` without creating a new builder.
4. `CharBuffer` can be empty in terms of **remaining data to read** even while `capacity` remains 3.
5. The stream filters out the two empty elements (`""` and `new StringBuilder()`) but **keeps the whitespace-only string**. Thus `nonEmptySize=2` and `firstNonEmptyBlank=true`.
6. `new Slice("Java", 2, 2)` has view range `[2,2)` with length 0, so it receives `isEmpty() == true` from the default method **without overriding it**. `new Slice("Java",1,3)` represents `"av"`.
7. `absentOrEmpty(null)` returns `true` by guarding against `null` before calling the method.

## 7. Combining `CharSequence::isEmpty` with the Stream API

When a list has multiple types of `CharSequence` and you want to remove empty elements, use a method reference:

~~~java
List<CharSequence> inputs = List.of(
        "", new StringBuilder(), "  ", "ok");

List<String> accepted = inputs.stream()
        .filter(Predicate.not(CharSequence::isEmpty))
        .map(CharSequence::toString)
        .toList();
~~~

Here:

- The input stream type is `Stream<CharSequence>`, so the method reference **`CharSequence::isEmpty`** checks against the common interface.
- `Predicate.not(...)` (Java 11+) negates the predicate, meaning it **keeps** non-empty elements.
- `map(CharSequence::toString)` creates a `String` representation, since the result may need to be stored or used beyond the lifetime of mutable objects.
- `toList()` (Java 16+) creates a structurally unmodifiable list; this syntax fits Java 17+.
- **Whitespace-only strings are still retained**, because `isEmpty()` only checks for length 0.

**What if the data can contain `null`?** `List.of(...)` **does not allow `null` elements**. For a source that may contain `null`, filter out nulls first:

~~~java
List<String> accepted = source.stream()
        .filter(Objects::nonNull)
        .filter(Predicate.not(CharSequence::isEmpty))
        .map(CharSequence::toString)
        .toList();
~~~

The snippet above assumes `source` has type `List<CharSequence>` (or a compatible collection) and `java.util.Objects`, `java.util.function.Predicate` are imported; this is **not a standalone program**. If business policy treats `null` as invalid data, validate and report an error instead of silently filtering it out.

If you want to **also exclude blank elements**, you can use `.filter(cs -> !cs.toString().isBlank())` after the null-filtering step. At that point, the requirement has changed from "non-empty" to "contains non-whitespace content"; reflect this clearly in the method name and tests.

## 8. Implementing Custom `CharSequence`: Fulfilling the Contract

A custom class or record with `implements CharSequence` typically provides at least four abstract/inherited methods appropriately: `length()`, `charAt(int)`, `subSequence(int,int)`, and `toString()`. Since Java 15, `isEmpty()` has a default implementation; overriding it is not required.

The `Slice` example in Section 6 holds a character sequence via `source` and a `start/end` index pair, so:

- `length()` returns `end - start`; the result is non-negative because the constructor checks `start <= end`.
- `charAt(i)` uses an index **relative to `Slice`**, then adds `start` to look up the character in the source.
- `subSequence(from,to)` creates the corresponding subrange; when `from == to`, the result is empty.
- `toString()` returns the exact characters in the view range, without pulling in characters outside the range.
- `isEmpty()` calls `length() == 0` by default, so emptiness is consistent with the remaining methods.

**When should you override `isEmpty()`?** You may override it if there is a specific reason and the implementation still satisfies `isEmpty() == (length() == 0)`. Do not override it to redefine "empty" as "all spaces" or "no visible characters", because doing so violates the common contract and causes surprises when the object is used through the `CharSequence` type.

If an implementation has **dynamic** content, `length()` and `isEmpty()` can return different results at two different moments while the data is changing. Calling `isEmpty()` once **does not guarantee** that a subsequent `charAt(0)` call will always be valid. When a consistent snapshot or multithreaded access is required, synchronization and data lifecycle must be managed according to the specific implementation.

## 9. When to Use and When Not to Use

| Practical scenario | Appropriate check | Why |
| --- | --- | --- |
| `CharSequence` input required to have at least one `char` | `value != null && !value.isEmpty()` | Checks both object presence and length |
| `String` input must contain a non-whitespace character | `value != null && !value.isBlank()` | `isEmpty()` does not reject `" \t"` |
| Utility method accepting multiple sequence types | `sequence.isEmpty()` after confirming non-null | Avoids casting and converting to `String` |
| Non-null `CharSequence` list needing empty elements removed | `filter(Predicate.not(CharSequence::isEmpty))` | Uses the interface method reference directly |
| `StringBuilder` before/after adding content | `builder.isEmpty()` | State changes over time, independent of capacity |
| Reading `CharBuffer` from current position | `buffer.hasRemaining()` or `!buffer.isEmpty()` | Measures **remaining**, not memory capacity |
| Need number of code points or grapheme clusters | Use appropriate Unicode/segmentation APIs | `length()` only counts UTF-16 code units |
| Need to know whether an object is `null` | `value == null` | `null` is not an empty `CharSequence` |

**API design note:** If the goal is solely to operate on a sequence of characters, declaring a parameter as `CharSequence` allows the method to accept multiple implementations. However, do not mechanically change every `String` parameter to `CharSequence`: `String` is immutable, whereas a `CharSequence` can point to mutable data; business requirements regarding content stability, equality, or long-term storage must be considered.

## 10. Common Misconceptions

1. **"`isEmpty()` was newly added for all string types in Java 15."** False: `String.isEmpty()` has existed since Java 6; Java 15 added the default method on `CharSequence`.
2. **"`isEmpty()` returns `true` for whitespace-only strings."** False: `" "` and `"\t"` have length greater than 0. Use `String.isBlank()` for blank checks.
3. **"`null.isEmpty()` is a valid way to check for missing data."** False: calling a method on `null` causes a `NullPointerException`.
4. **"`length()` counts user-perceived characters."** False: it counts 16-bit `char` values, which differ from code points or graphemes.
5. **"`CharBuffer.isEmpty() == true` proves the backing memory is empty or capacity is 0."** False: it may simply mean `position == limit`.
6. **"`StringBuilder.isEmpty()` returns the same result throughout its lifetime."** False: a builder is mutable and characters can be added or removed.
7. **"You must call `toString()` then `String.isEmpty()`."** Usually unnecessary; `CharSequence.isEmpty()` already performs the exact length check, avoiding unneeded conversion.
8. **"`CharSequence` is immutable and safe for all multithreaded operations."** False: this depends on the actual implementation. `isEmpty()` provides no atomicity guarantee for subsequent steps.
9. **"Any implementation can override `isEmpty()` with an arbitrary definition."** Bad practice: it must still honor the interface's zero-length meaning.
10. **"Simply filtering `isEmpty()` means the input data is valid."** False: non-empty does not mean valid format, valid byte length, valid charset, or absence of control characters.

## 11. Practice Exercises and Evaluation Criteria

**Exercise 1 — Distinguish empty and blank.** Predict `isEmpty()` and `isBlank()` for `""`, `" "`, `"\t\n"`, and `"Java"`. **Pass** when all cases are identified accurately and you explain why `" \t"` is non-empty yet blank.

**Exercise 2 — Inherit the default method.** Create a `CharSequence` implementation for a slice of a source string, properly implementing `length`, `charAt`, `subSequence`, and `toString` while **not overriding `isEmpty()`**. **Pass** when the subrange `[start,start)` yields `true` and a range with at least one `char` yields `false`.

**Exercise 3 — Mutable data.** Create an empty `StringBuilder`, check `isEmpty()`, append text, check again, call `setLength(0)`, and check one last time. **Pass** when the results are `true`, `false`, `true` in order and you understand why `capacity()` is unrelated.

**Exercise 4 — Buffer data.** Create `CharBuffer.wrap("abc")` and advance `position` to `limit`. **Pass** when you understand `isEmpty() == true` yet `capacity() == 3`, distinguishing remaining elements from underlying memory.

**Exercise 5 — Polymorphic stream.** Create a `List<CharSequence>` containing `String`, `StringBuilder`, and a whitespace string; use `CharSequence::isEmpty` to remove empty elements. **Pass** when you know `"  "` is retained, and then use `String.isBlank()` if the task requires removing whitespace-only entries.

**Exercise 6 — Null and Unicode.** Write `absentOrEmpty(CharSequence)` without throwing NPE, then inspect `"😀".length()` and `codePointCount`. **Pass** when results 2 and 1 are explained as UTF-16 code units versus code points, and `isEmpty() == false`.

## 12. Official Sources for Verification

- [Java SE 15 API — CharSequence](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/CharSequence.html): confirms `isEmpty()` is a `default method` introduced in Java 15 with default implementation `length() == 0`.
- [Java SE 25 API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html): current contract and definition of `length()` in terms of 16-bit `char` values.
- [Java SE 25 API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): distinguishes `isEmpty()` and `isBlank()`, and Unicode character contracts.
- [Java SE 25 API — CharBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/CharBuffer.html): `length() == remaining()`, `isEmpty()` when no elements remain.
- [Oracle — JDK 15 Release Notes](https://www.oracle.com/java/technologies/javase/15all-relnotes.html): notes the addition of default `CharSequence.isEmpty()`.

**Takeaway:** For any `CharSequence` adhering to the Java contract, **`isEmpty()` means `length() == 0`**, not "visually blank". The object may be an immutable `String`, a mutable builder, or a `CharBuffer` with zero remaining elements. To validate business content, explicitly define how to handle `null`, whitespace, Unicode, and state mutation, then choose the appropriate API.
