# Mutable Character Sequences and the Role of StringBuilder

`String` in Java is immutable: after creation, the content of the object does not change. When you need to concatenate multiple text fragments across several steps, edit a region of a string, or build a result inside a loop, `StringBuilder` provides a mutable character buffer. You can append, insert, delete, replace, and reverse content on the same builder and then create a result `String` using `toString()`.

`StringBuilder` is not a mandatory choice for every concatenation. For simple concatenation expressions, the `+` operator is often clearer and modern compilers/JDKs can optimize it. A builder shows its value when accumulation happens across many operations or multiple loops where you want to avoid creating unnecessary intermediate strings.

This lesson belongs to the **StringBuilder** chapter of the `JAVA_VERSION_JAVA5` module. The content systematizes the immutability of `String`, content-manipulation APIs, capacity, Unicode, performance, and thread safety; focusing only on usage patterns that remain appropriate in modern Java.

## 1. Why is String immutable?

A `String` object does not allow changing its content after it is created. Operations such as `concat()`, `replace()`, `substring()`, or `toUpperCase()` return a new result string; they do not modify the original object.

```java
String text = "Java";
String changed = text.concat(" 5");

System.out.println(text);    // Java
System.out.println(changed); // Java 5
```

Immutability makes strings easy to share across many parts of a program:

- Content is not unexpectedly modified after being passed to another method.
- It can be used as a key in a map without worrying about the key changing its content after insertion.
- String literals and shared strings can be safely reused.
- Passing strings across thread boundaries is simpler because there are no content-modifying operations.

In return, if you continuously create new results from string fragments in a loop, the program may create many intermediate objects. This is the situation where a builder can help accumulate content more efficiently.

## 2. StringBuilder is a mutable buffer

`StringBuilder` stores a sequence of characters in an expandable buffer. Methods such as `append()`, `insert()`, `delete()`, and `replace()` update the builder itself and return the builder so calls can be chained. Some index-based access/modification methods such as `setCharAt()` return `void`.

```java
StringBuilder builder = new StringBuilder();
builder.append("Java");
builder.append(' ');
builder.append(5);

String result = builder.toString();
System.out.println(result); // Java 5
```

Unlike `String`, `append()` calls do not create a new result `String` after each operation. They modify the internal content of the builder.

A builder can be initialized empty, from a `String`, or with an initial capacity:

```java
StringBuilder empty = new StringBuilder();
StringBuilder fromText = new StringBuilder("Hello");
StringBuilder sized = new StringBuilder(128);
```

Capacity is the size of the buffer, not the current text length. A builder can have a capacity larger than its length.

## 3. When should you use StringBuilder?

Use a builder when:

- Concatenating many parts in a loop.
- Building content across multiple conditional branches.
- Creating reports, display statements, or multiline content from fields.
- Editing a string multiple times in the same buffer.
- Needing to pass an accumulation buffer through multiple helper methods within the same execution flow.

Example of accumulating a list:

```java
List<String> names = List.of("An", "Bình", "Chi");
StringBuilder output = new StringBuilder();

for (int i = 0; i < names.size(); i++) {
    if (i > 0) {
        output.append(", ");
    }
    output.append(names.get(i));
}

String result = output.toString();
```

Here the builder holds the entire result in a single buffer. There is no need to create a new string for each concatenation step in the loop.

If there is only a simple expression like `String message = "Hello, " + name;`, the `+` operator is usually easier to read. Do not convert every concatenation into a builder according to a mechanical rule.

## 4. The + operator and modern string concatenation optimizations

The Java compiler can translate a string concatenation expression into an efficient concatenation mechanism at bytecode/runtime. Modern JDKs use optimized string concatenation mechanisms; therefore, you should not assume that every `+` expression creates an intermediate string for each operand.

Example:

```java
String label = "user=" + userId + ", state=" + state;
```

This expression is short, readable, and is the appropriate way to write it. Use `StringBuilder` when there is a clear accumulation process:

```java
StringBuilder report = new StringBuilder();
for (Record record : records) {
    report.append(record.id())
          .append(':')
          .append(record.status())
          .append('\n');
}
```

Do not replace the `+` operator merely because of a general claim that a builder is always faster. Write clear code first; if string concatenation is a performance hotspot, measure on the actual JDK and data using an appropriate benchmark.

## 5. append() — adding content to the end

`append()` is the most frequently used method. The builder supports many data types and reference types:

```java
StringBuilder builder = new StringBuilder();

builder.append("count=").append(12);
builder.append(", active=").append(true);
builder.append(", ratio=").append(0.75);
builder.append(", marker=").append('X');

String text = builder.toString();
```

Useful overloads:

| Method | Added content |
| --- | --- |
| `append(String)` | String content |
| `append(CharSequence)` | Content of the character sequence |
| `append(char)` | A single character |
| `append(char[])` | Character array |
| `append(Object)` | Representation from `String.valueOf(object)` |
| `append(int)`, `append(long)` | Integer |
| `append(float)`, `append(double)` | Floating-point number |
| `append(boolean)` | Boolean value |

There are overloads accepting a character range, such as `append(CharSequence, start, end)`, to add a slice without creating an intermediate substring.

When appending an object, the builder uses the string representation of the object. Make sure the object's `toString()` is suitable for display purposes and does not expose sensitive data.

## 6. insert() — inserting at a position

`insert(index, value)` inserts content at the specified position, shifting the subsequent part to the right:

```java
StringBuilder builder = new StringBuilder("Jva");
builder.insert(1, "a");

System.out.println(builder); // Java
```

Indices are measured in UTF-16 code units, similar to `String` indices. Valid indices range from 0 to length, including the end of the string to insert at the end.

Inserting near the beginning or middle of a builder usually requires shifting the subsequent characters. If performing this many times on a very long string, consider the order of operations or how the result is constructed from the start.

## 7. delete() and deleteCharAt() — deleting content

`delete(start, end)` deletes the slice from start to before end; `deleteCharAt(index)` deletes a single UTF-16 code unit:

```java
StringBuilder builder = new StringBuilder("Java 2025!");
builder.delete(4, 9);
System.out.println(builder); // Java!

builder.deleteCharAt(4);
System.out.println(builder); // Java
```

The deletion range uses the half-open convention [start, end), like many string and collection APIs in Java. If start == end, no characters are deleted.

When deleting content containing characters outside the BMP, do not assume one displayed character corresponds to one char; the Unicode section below explains the difference between a code unit and a code point.

## 8. replace() and reverse()

`replace(start, end, text)` replaces a slice with new content:

```java
StringBuilder builder = new StringBuilder("Hello Java");
builder.replace(6, 10, "World");
System.out.println(builder); // Hello World
```

`reverse()` reverses the order of content and returns the builder itself:

```java
StringBuilder builder = new StringBuilder("drawer");
builder.reverse();
System.out.println(builder); // reward
```

`reverse()` handles surrogate pairs to avoid reversing the two code units of a valid surrogate pair apart. However, reversing a string by code point still does not mean properly reversing every grapheme cluster the user sees; emoji with combining marks, variation selectors, or joined character sequences can consist of multiple code points.

## 9. Reading and modifying characters at a position

`StringBuilder` has index-based access methods:

| Method | Function |
| --- | --- |
| `charAt(index)` | Reads the UTF-16 code unit at the position |
| `setCharAt(index, ch)` | Replaces the UTF-16 code unit at the position |
| `indexOf(text)` | Finds the first occurrence position |
| `lastIndexOf(text)` | Finds the last occurrence position |
| `substring(start, end)` | Creates a String from a slice |
| `subSequence(start, end)` | Returns a CharSequence representing the slice |

Example:

```java
StringBuilder builder = new StringBuilder("JXva");
builder.setCharAt(1, 'a');

int position = builder.indexOf("va");
String part = builder.substring(position);
System.out.println(builder); // Java
System.out.println(part);    // va
```

`substring()` does not return a sub-builder for independent editing; it returns a `String`. If you need to continue editing the slice, create a new builder from that slice.

## 10. length() and capacity() are different

Two concepts need to be distinguished:

- `length()` is the number of UTF-16 code units currently stored in the builder.
- `capacity()` is the buffer capacity it can hold before needing to expand.

```java
StringBuilder builder = new StringBuilder(32);
builder.append("Java");

System.out.println(builder.length());   // 4
System.out.println(builder.capacity()); // ít nhất 32
```

Capacity is neither the number of remaining free characters nor a limit on the final length. The builder can automatically expand when needed.

The no-argument constructor creates a builder with an initial capacity of 16. The constructor taking a String creates a capacity based on the initial string length plus a reserve. This is an initialization detail; you should not depend on a specific JDK capacity growth algorithm.

## 11. ensureCapacity() and trimToSize()

If you know the approximate size of the result, you can allocate capacity in advance to reduce the number of expansions:

```java
StringBuilder builder = new StringBuilder();
builder.ensureCapacity(10_000);

for (int i = 0; i < 1_000; i++) {
    builder.append("record-").append(i).append('\n');
}
```

`ensureCapacity(minimumCapacity)` ensures the capacity is at least the requested value. If the builder is already large enough, the method does not need to change the buffer.

`trimToSize()` requests reducing capacity to approximately the current length:

```java
builder.trimToSize();
```

Do not call `trimToSize()` after every append. Shrinking and then expanding again can cause extra allocation and copying work. Only consider it when the builder will be kept around for a long time with a large excess capacity and the memory benefit has been measured.

## 12. setLength() and the buffer

`setLength(newLength)` adjusts the length:

- If the new length is smaller than the current length, the trailing part is truncated.
- If the new length is larger than the current length, the added positions are filled with the UTF-16 null character (U+0000).

Example:

```java
StringBuilder builder = new StringBuilder("JavaScript");
builder.setLength(4);
System.out.println(builder); // Java
```

Expanding length:

```java
StringBuilder builder = new StringBuilder("A");
builder.setLength(3);

System.out.println(builder.length()); // 3
System.out.println((int) builder.charAt(1)); // 0
```

Null characters are not the same as spaces. Only increase length when you genuinely need a region of characters with such initial values; if the goal is to add text, use `append()`.

## 13. Unicode: indices are UTF-16 code units

`StringBuilder` is compatible with Java's UTF-16 string model. `length()`, `charAt()`, `insert()`, `delete()`, and other indices operate on UTF-16 code units, not the number of Unicode code points or the number of characters the user sees.

For example, emoji typically use a surrogate pair:

```java
String emoji = "😀";
StringBuilder builder = new StringBuilder(emoji);

System.out.println(builder.length()); // 2 code unit
System.out.println(builder.codePointCount(0, builder.length())); // 1 code point
```

When you need to iterate by code point:

```java
StringBuilder builder = new StringBuilder("A😀B");

for (int i = 0; i < builder.length();) {
    int codePoint = builder.codePointAt(i);
    System.out.println(Character.toChars(codePoint));
    i += Character.charCount(codePoint);
}
```

`codePointAt(index)` reads the code point starting at index, and `Character.charCount(codePoint)` indicates whether that code point occupies one or two UTF-16 code units. Index-based methods still take indices in code units; you need to compute the right offset when slicing or modifying Unicode strings.

If you need to add a Unicode code point from an integer, use `appendCodePoint(int)`:

```java
StringBuilder builder = new StringBuilder("Hello ");
builder.appendCodePoint(0x1F600);

System.out.println(builder); // Hello 😀
```

This method adds the proper UTF-16 representation of the code point. Before using a value coming from input, you can check it with `Character.isValidCodePoint(codePoint)`.

## 14. Do not assume one code point is one displayed character

A character the user sees may consist of multiple code points, such as a letter combined with a diacritic or an emoji with a skin tone/ZWJ sequence. Even iterating by code point is not enough to split a string by grapheme cluster.

If business requirements involve displayed characters, display length limits, or truncating text without splitting emoji, you need appropriate Unicode grapheme-boundary handling. Do not use `length()` as the number of displayed characters.

Example:

```java
String text = "e\u0301"; // Chữ e và combining acute accent.
System.out.println(text.length()); // 2 UTF-16 code unit
System.out.println(text.codePointCount(0, text.length())); // 2 code point
```

The two code points in the example may be displayed as a single grapheme. Unicode normalization with `Normalizer` is a separate issue; normalization does not replace a grapheme segmentation algorithm.

## 15. toString() creates the String result

After finishing building the content, call `toString()` to obtain a `String`:

```java
StringBuilder builder = new StringBuilder();
builder.append("Hello").append(' ').append("Java");

String result = builder.toString();
```

The returned string has the content corresponding to the time of the call. Afterward, continuing to modify the builder does not change the received String:

```java
StringBuilder builder = new StringBuilder("draft");
String snapshot = builder.toString();

builder.append("-updated");

System.out.println(snapshot); // draft
System.out.println(builder);  // draft-updated
```

Call `toString()` at the boundary where an immutable value is needed, such as returning a result from a method, using it as a key, passing it to an API that only accepts String, or publishing it to another thread.

Do not call `toString()` after every append if an intermediate result is not yet needed; doing so can create many unnecessary Strings.

## 16. StringBuilder is not thread-safe

`StringBuilder` does not synchronize its operations. If multiple threads modify the same builder without coordination, the result may be incorrect or operations may observe an inconsistent state.

The appropriate pattern is to create a local builder for each processing flow:

```java
String buildMessage(String user, int count) {
    StringBuilder builder = new StringBuilder();
    builder.append("user=").append(user);
    builder.append(", count=").append(count);
    return builder.toString();
}
```

Each call has its own builder, so there is no contention between threads over this builder variable. If you need to share the result, publish the immutable String after completion.

If multiple threads must update the same builder, a synchronization mechanism is needed around the entire sequence of related operations. Synchronizing only individual calls without protecting the overall invariant can still produce logically incorrect results.

## 17. Joining a list with a delimiter

If the goal is simply to join strings with a delimiter, standard APIs can express the intent more clearly than managing a builder manually:

```java
List<String> names = List.of("An", "Bình", "Chi");
String result = String.join(", ", names);
```

With streams:

```java
String result = names.stream()
    .map(String::trim)
    .collect(Collectors.joining(", "));
```

`String.join()` is suitable when you already have elements of type CharSequence. `Collectors.joining()` fits inside a stream pipeline and allows specifying a delimiter, prefix, and suffix. Use `StringBuilder` when you need step-by-step accumulation control or content built from multiple logic branches.

## 18. Common index and boundary checks

Position-based manipulation methods check index bounds. For example, `charAt(index)` and `deleteCharAt(index)` require index to be in the range from 0 to length - 1; `insert(index, value)` allows index equal to length; slice-taking methods require start and end to form a valid range.

```java
StringBuilder builder = new StringBuilder("Java");

builder.insert(builder.length(), " 5"); // Chèn ở cuối, hợp lệ.
builder.delete(0, 1);                   // Xóa ký tự đầu.
```

If the index is invalid, the method throws a string index exception such as `StringIndexOutOfBoundsException`. Do not manually compute offsets from the number of displayed characters when the string contains surrogate pairs; clearly identify whether the offset is measured in UTF-16 code units or code points.

## 19. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Using `String` to accumulate in a large loop | Can create many intermediate strings | Use a local builder when profiling or algorithm structure shows it is appropriate |
| Using `StringBuilder` for a simple concatenation expression | Longer and harder-to-read code | Keep the `+` operator when the expression is short and clear |
| Calling `toString()` after every append | Creates many intermediate String results | Only create a String at boundaries where a result is needed |
| Confusing `capacity()` with `length()` | Mispredicting content size | Use length for existing content, capacity for the buffer |
| Calling `trimToSize()` repeatedly | Can incur unnecessary allocation/copying | Only consider when the builder is kept long-term with significant excess capacity |
| Sharing a builder across multiple threads | Race conditions and inconsistent content | Use a separate builder per thread or synchronize all operations |
| Treating index as the number of displayed characters | Can split a surrogate pair or grapheme in half | Distinguish UTF-16 code units, code points, and graphemes |
| Using `deleteCharAt()` on half of a surrogate pair | Creates an invalid Unicode string | Iterate and modify by code point when needed |
| Using `setLength()` to add whitespace | Can add null characters instead of spaces | Use append with the desired string/character |
| Using a builder to join a simple delimited list | Must manually handle delimiters and first/last elements | Consider `String.join()` or `Collectors.joining()` |

## 20. Practice exercises

### Exercise 1: Distinguishing String and StringBuilder

```java
String text = "Java";
text.concat(" 5");

StringBuilder builder = new StringBuilder("Java");
builder.append(" 5");
```

**Question:** After the two code snippets, what are the contents of text and builder?

**Answer:** `text` is still `"Java"` because the result of `concat()` was not reassigned. `builder` contains `"Java 5"` because `append()` mutates the builder.

### Exercise 2: Capacity and length

```java
StringBuilder builder = new StringBuilder(100);
builder.append("abc");
```

**Question:** How do length and capacity differ?

**Answer:** length equals 3; capacity is at least 100. Capacity describes the buffer size, not the number of existing characters.

### Exercise 3: Inserting and deleting by range

```java
StringBuilder builder = new StringBuilder("abcdef");
builder.insert(3, "-");
builder.delete(1, 3);
```

**Question:** What is the final content?

**Answer:** After insert it is `"abc-def"`; delete(1, 3) deletes two characters at indices 1 and 2, resulting in `"a-def"`.

### Exercise 4: Unicode code point

A builder contains the string `"A😀B"`.

**Question:** Why is length greater than the number of code points?

**Answer:** The emoji in the example is represented by a surrogate pair consisting of two UTF-16 code units but is one Unicode code point. length counts code units.

### Exercise 5: Choosing an API

A method needs to join the names of a list with a comma and a space.

**Hint:** Use `String.join(", ", names)` or `Collectors.joining(", ")` if inside a stream pipeline. Only use a builder when custom accumulation logic is needed.

## 21. Rules for applying in modern Java

1. Understand that `String` is immutable and `StringBuilder` is mutable; builder-modifying methods update the same object.
2. Use a builder for multi-step or loop accumulation; keep the `+` operator for short, readable concatenation expressions.
3. Use `append()`, `insert()`, `delete()`, `replace()`, and `reverse()` with proper UTF-16 indices.
4. Distinguish `length()` from `capacity()`; only pre-set capacity before building if you have a useful estimate.
5. Do not depend on a specific capacity growth algorithm; use `ensureCapacity()` when a minimum capacity must be guaranteed.
6. Only use `trimToSize()` when there is a memory reason and the impact has been measured.
7. Use `appendCodePoint()` and code point APIs when handling code points outside the BMP; do not equate code points with graphemes.
8. Call `toString()` at boundaries where an immutable String is needed and avoid creating unnecessary intermediate snapshots.
9. Keep the builder within a single thread's scope; publish a String after completion if sharing is needed.
10. Use `String.join()` or `Collectors.joining()` for simple delimited element-joining tasks.

`StringBuilder` is a tool for accumulating and editing text in a mutable buffer. Use it when string construction involves multiple steps, manage indices and Unicode properly, keep the builder within a thread-safe scope, and then convert to an immutable String at boundaries requiring a stable result.
