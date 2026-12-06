# Initializing with Initial Content or Capacity

## 1. Two different meanings when initializing StringBuilder

`StringBuilder` is a mutable sequence of characters. When creating an instance, two questions must be distinguished:

- **What is the initial content?** Use a constructor taking `String` or `CharSequence`.
- **How many characters is it expected to hold?** Use a constructor taking `capacity` or call `ensureCapacity()`.

These two concepts do not replace each other. Capacity is the size of the internal storage, not the number of currently existing characters, and it does not automatically create whitespace in the string.

Example:

```java
StringBuilder withContent = new StringBuilder("Hello");
StringBuilder withCapacity = new StringBuilder(100);

System.out.println(withContent.length());   // 5
System.out.println(withContent.capacity()); // 21

System.out.println(withCapacity.length());   // 0
System.out.println(withCapacity.capacity()); // ít nhất 100
```

`withContent` starts with five characters. `withCapacity` starts empty but has an expected capacity of at least 100 characters.

## 2. Commonly used constructors

| Initialization | Initial content | Initial capacity |
| --- | --- | --- |
| `new StringBuilder()` | Empty | 16 |
| `new StringBuilder(capacity)` | Empty | According to the passed capacity value |
| `new StringBuilder(string)` | Copy of String content | String length plus 16 |
| `new StringBuilder(charSequence)` | Content of CharSequence | CharSequence length plus 16 |

### 2.1. No-argument constructor

```java
StringBuilder builder = new StringBuilder();
builder.append("order=");
builder.append(1024);
```

The no-argument constructor creates an empty builder with an initial capacity of 16. This is the simple choice when the result size is unknown or not worth estimating in advance.

### 2.2. Constructor taking capacity

```java
StringBuilder builder = new StringBuilder(256);

System.out.println(builder.length());   // 0
System.out.println(builder.capacity()); // 256
```

This constructor is for cases where the result size is known in advance or can be estimated. The capacity value must be non-negative; a negative number causes the constructor to throw `NegativeArraySizeException`.

Do not misunderstand `new StringBuilder(256)` as creating a string of 256 spaces or 256 empty characters. The length remains 0 until appending or changing length.

### 2.3. Constructor taking content

```java
String header = "id,name,status";
StringBuilder builder = new StringBuilder(header);

builder.append(System.lineSeparator());
builder.append("101,An,ACTIVE");
```

The content of `header` is placed into the builder right upon initialization. The builder is a separate mutable object; subsequent changes on the builder do not modify the source String.

For constructors taking String or CharSequence, the initial capacity is calculated from the content length plus a default reserve of 16 characters. If more reserve is needed, call `ensureCapacity()` after initialization.

### 2.4. Constructor taking CharSequence

```java
CharSequence source = new StringBuilder("configuration");
StringBuilder copy = new StringBuilder(source);

copy.append("-backup");
System.out.println(copy);
```

The constructor taking `CharSequence` is useful when the source may be a `String`, `StringBuilder`, or another type implementing this interface. The builder receives the content at initialization time; it does not become a synchronized view of the source.

## 3. Capacity, length, and content

Three concepts must be kept separate:

| Component | Meaning |
| --- | --- |
| `length()` | Number of `char` units currently in the sequence |
| `capacity()` | Current capacity before needing to expand storage |
| Content | Actual characters readable via `charAt`, `toString`, or string operations |

Typically:

```java
StringBuilder builder = new StringBuilder(80);
builder.append("Java");

int length = builder.length();       // 4
int capacity = builder.capacity();   // ít nhất 80
String value = builder.toString();   // "Java"
```

Capacity larger than length does not mean the remaining positions are readable characters. `charAt(index)` is only valid when `index` is in the range from 0 to `length() - 1`.

Do not use `capacity()` to determine the content to process. Use `length()` for the number of existing characters and `toString()` when an immutable String is needed.

## 4. Estimating capacity by result size

If you know the result has an opening part and a quantity of content to be appended, you can reserve the total number of `char` units:

```java
String prefix = "report:";
int expectedAdditionalChars = 500;

int expectedCapacity =
        prefix.length() + expectedAdditionalChars;

StringBuilder builder = new StringBuilder(expectedCapacity);
builder.append(prefix);
```

When appending the remainder, the builder has a chance to use the pre-allocated memory without having to expand multiple times.

An example of building a string from multiple rows:

```java
int expectedRows = 100;
int averageCharsPerRow = 64;
int expectedCapacity = expectedRows * averageCharsPerRow;

StringBuilder report = new StringBuilder(expectedCapacity);
for (int row = 0; row < expectedRows; row++) {
    report.append("row-")
          .append(row)
          .append(": processed")
          .append(System.lineSeparator());
}
```

The average number is only an estimate. If each row varies widely in size, choose a reasonable reserve level instead of trying to guess down to the exact character.

### 4.1. Calculating capacity when content already exists

If content already exists and only afterward do you know how much more needs to be appended, use `ensureCapacity()`:

```java
String prefix = "SELECT id, name";
StringBuilder sql = new StringBuilder(prefix);

int expectedAdditionalChars = 300;
sql.ensureCapacity(sql.length() + expectedAdditionalChars);

sql.append(" FROM customers WHERE active = true");
```

This is a clear approach when the content constructor was already convenient and the addition is only estimated at a later step.

If manually summing total capacity from multiple lengths, pay attention to `int` type limits. With large data or element counts controlled by input, avoid addition/multiplication that could overflow before passing to the constructor.

## 5. ensureCapacity and automatic expansion

The builder can automatically expand when appended content exceeds current capacity. There is no need to manually allocate a new builder every time the limit is exceeded.

`ensureCapacity(minimumCapacity)` requests the builder to have capacity at least equal to the passed value:

```java
StringBuilder builder = new StringBuilder(16);
builder.append("Java");

builder.ensureCapacity(128);

System.out.println(builder.length());   // vẫn là 4
System.out.println(builder.capacity()); // ít nhất 128
```

Key points:

- If current capacity is already sufficient, the call does not need to expand.
- If not sufficient, the builder may allocate larger storage.
- `ensureCapacity()` does not change content or `length()`.
- When append exceeds capacity, the builder automatically expands to continue accepting data.

The specific capacity growth rule is an implementation detail. Do not write application logic relying on a fixed growth factor or assuming capacity after expansion always equals a specific number.

## 6. Do not confuse ensureCapacity with setLength

`ensureCapacity()` changes minimum capacity; `setLength()` changes content length. The two methods serve different purposes.

```java
StringBuilder builder = new StringBuilder(100);
builder.append("Java");

builder.ensureCapacity(200);
System.out.println(builder.length()); // 4

builder.setLength(8);
System.out.println(builder.length()); // 8
```

When `setLength()` increases length, new positions are filled with the NUL character (U+0000). When decreasing length, trailing content is discarded. Do not use `setLength(capacity())` merely to reserve memory; that turns the extra positions into actual content.

## 7. Capacity and Unicode

In Java, `String.length()` and `StringBuilder.length()` count UTF-16 code units (`char`), not displayed characters or graphemes. Capacity is also measured in `char` units.

For example, an emoji often requires a surrogate pair:

```java
String emoji = "😀";
StringBuilder builder = new StringBuilder(emoji);

System.out.println(builder.length()); // 2
System.out.println(builder.capacity()); // 18
System.out.println(builder.codePointCount(0, builder.length())); // 1
```

Therefore, when estimating capacity based on Unicode data, use `String.length()` or the total UTF-16 length of the parts to be appended. Do not use the number of characters visible on screen as capacity if the string contains emoji or characters outside the Basic Multilingual Plane.

If you need to operate by Unicode code point, you can use `codePointCount`, `codePointAt`, and `appendCodePoint`. These APIs do not change how `capacity()` and `length()` are measured.

## 8. trimToSize and when to reduce capacity

`trimToSize()` requests the builder to attempt reducing storage close to the level needed for current content:

```java
StringBuilder builder = new StringBuilder(4096);
builder.append("small result");

builder.trimToSize();
```

You should not call `trimToSize()` after every append or inside a string-building loop. If many characters are appended afterward, the builder may have to expand again, causing extra allocations and copies.

Only consider reducing capacity when:

- The builder has completed most building operations.
- The final content is much smaller than the reserved memory.
- The builder will be kept in memory for a long time and reducing storage is beneficial.

`trimToSize()` is a memory optimization request, not a mandatory operation for string correctness.

## 9. Choosing between empty, content, and capacity initialization

| Situation | Initialization approach |
| --- | --- |
| Content or size unknown | `new StringBuilder()` |
| Result known in advance to be roughly N `char` units | `new StringBuilder(N)` |
| Prefix or initial content already available | `new StringBuilder(initialContent)` |
| Initial content exists and many additions expected | Initialize from content then call `ensureCapacity()` |
| Multiple parts to join but no initial content | Compute expected total length then use capacity constructor |
| Small result and not frequently repeated | Default constructor is usually sufficient |

There is no need to optimize capacity for every builder. Pre-estimation is most useful in large loops or when the result is known to potentially be long; for small strings, the default constructor is usually more readable.

## 10. Practical example: creating a report with a prefix

Suppose a report starts with a header and has many result rows. We know the expected number of rows and average size:

```java
import java.util.List;

public final class ReportFormatter {
    public static String createReport(List<String> rows) {
        String header = "ORDER REPORT" + System.lineSeparator();
        int estimatedRowChars = 72;

        long estimate = (long) header.length()
                + (long) rows.size() * estimatedRowChars;

        if (estimate > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Report is too large");
        }

        StringBuilder report = new StringBuilder((int) estimate);
        report.append(header);

        for (String row : rows) {
            report.append(row)
                  .append(System.lineSeparator());
        }

        return report.toString();
    }
}
```

The example uses `long` in the estimation calculation to avoid overflow in multiplication before casting back to `int`. Capacity is still bounded by the int type and available memory; an arithmetically valid estimate does not guarantee the JVM has enough heap to allocate.

If input data is untrusted, limits should be placed on report size and row count before allocating. Do not directly use user-submitted capacity without validation.

## 11. Is StringBuilder safe to share across multiple threads?

`StringBuilder` is not guaranteed to be thread-safe. A larger initial capacity does not make the builder safer when multiple threads append concurrently.

Options:

- Each thread or task uses its own builder, then converts the result to a `String`.
- If a mutable buffer must be shared, synchronize the entire sequence of operations with a common lock.
- `StringBuffer` provides synchronized methods, but multiple operations combined into one business action may still need external synchronization to preserve business-level atomicity.

Do not share a global `StringBuilder` just to avoid allocation. In many cases, a local builder is easier to control and has less contention.

## 12. Common mistakes

| Mistake | Why it is wrong | How to handle |
| --- | --- | --- |
| Thinking `new StringBuilder(100)` creates 100 characters | The constructor only sets capacity; length remains 0 | Use `append()` or the constructor taking content |
| Thinking capacity is the number of existing characters | Capacity is only storage space | Use `length()` to know the content |
| Allocating overly large capacity from input | Can cause large allocations, increase heap pressure, or memory errors | Validate and limit estimates |
| Not pre-sizing when concatenating very many parts | Can cause multiple expansions/copies | Estimate total length or call `ensureCapacity()` |
| Calling `trimToSize()` repeatedly | Can create a cycle of shrinking then expanding again | Only reduce capacity when finished or keeping the builder long-term |
| Using `setLength()` to reserve memory | Creates null-character content instead of just increasing capacity | Use `ensureCapacity()` |
| Calculating capacity using visible characters | Emoji and some Unicode require multiple UTF-16 units | Estimate using `String.length()` |
| Relying on internal capacity growth factor | Implementation details may change | Only rely on the `capacity()` and `ensureCapacity()` contracts |
| Sharing StringBuilder across threads | Mutable operations are not thread-safe | Separate builder or properly scoped synchronization |

## 13. Self-check exercises

### Exercise 1: Is capacity equal to length?

What is the `length()` of `new StringBuilder(80)` immediately after creation?

**Answer:** Equal to 0. Capacity is 80 or greater per the constructor contract; content is still empty.

### Exercise 2: Initializing from String

If `source` has length 12, what is the initial content of `new StringBuilder(source)`?

**Answer:** Initial content is a character copy of `source`. Initial capacity per the constructor contract is the content length plus 16.

### Exercise 3: Reserving for additional concatenation

A builder already has a prefix 20 `char` units long, and 300 more units are expected to be appended. What minimum capacity should be requested?

**Answer:** At least 320. You can call `ensureCapacity(builder.length() + 300)`.

### Exercise 4: ensureCapacity

Does calling `ensureCapacity(500)` increase `length()` to 500?

**Answer:** No. The method only guarantees minimum capacity and does not create content.

### Exercise 5: setLength

What does calling `setLength(10)` on a builder with length 3 produce?

**Answer:** Length becomes 10; the seven new positions are filled with null characters. This is not how to reserve capacity.

### Exercise 6: Unicode

Why can an emoji make `String.length()` return 2 even though the user sees one symbol?

**Answer:** Emoji outside the BMP are typically represented by a UTF-16 surrogate pair. StringBuilder capacity is also counted in `char` units, not displayed glyphs.

### Exercise 7: trimToSize

Should `trimToSize()` be called after every append inside a loop?

**Answer:** No. Repeated shrinking can force the builder to reallocate on subsequent appends. Only consider it after completion or when keeping a builder long-term with significant excess capacity.

### Exercise 8: Choosing a constructor

You already have a prefix and expect to append a lot of content. Which approach is clear?

**Answer:** Use `new StringBuilder(prefix)` then `ensureCapacity(builder.length() + expectedAdditionalChars)`, or calculate total capacity first then create an empty builder and append the prefix.

## 14. References

- [Java SE 25 API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): constructors, `length()`, `capacity()`, `ensureCapacity()`, and `trimToSize()`.
- [Java SE 25 API — AbstractStringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AbstractStringBuilder.html): foundational behaviors shared among mutable builders.
- [Java SE 25 API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): UTF-16 length, code points, and string operations.
- [Java SE 25 API — CharSequence](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/CharSequence.html): character sequence abstraction for content-taking constructors.

**Remember:** Constructors taking String/CharSequence set initial content; the constructor taking int sets capacity for an empty builder. Use `length()` to know the current number of char units, `capacity()` to observe storage capacity, and `ensureCapacity()` when expecting many additions. Estimate by UTF-16 length, bound allocations according to real data, and do not depend on internal capacity growth algorithms.
