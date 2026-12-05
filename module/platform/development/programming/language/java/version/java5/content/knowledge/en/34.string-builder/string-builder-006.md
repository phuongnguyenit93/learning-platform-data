# setLength and Zero-Padded Expansion

## 1. Context and objectives

`StringBuilder` is a mutable string, introduced in Java 5 to build and edit text without creating a new `String` object after every concatenation operation. In addition to `append`, `insert`, `delete`, and `replace`, the `setLength(int)` method allows changing the logical length of the buffer.

`setLength` has two behaviors:

- If the new length is smaller than the current length, the trailing characters are discarded.
- If the new length is larger than the current length, the buffer is expanded with NUL characters (U+0000, char value 0).

An easy point of confusion is that the added part is not spaces, not the literal string `"null"`, and not a C-style string terminator. These are actual characters inside the `StringBuilder` content; `length()` counts them like normal characters.

After the lesson, you can:

- Use `setLength` to truncate, clear all content, or expand the buffer.
- Distinguish `length` from `capacity`.
- Read and replace NUL characters added during expansion.
- Use `setLength(0)` to reuse a builder and understand the consequence of retaining capacity.
- Avoid introducing unintended NUL characters into logs, files, or text protocols.
- Handle UTF-16 properly when truncating strings containing surrogate pairs.

## 2. Syntax and contract of setLength

Signature:

~~~java
void setLength(int newLength)
~~~

`newLength` is the new logical length of the string. The value must be non-negative; if a negative number is passed, the method throws `IndexOutOfBoundsException`.

Example:

~~~java
StringBuilder builder = new StringBuilder("JavaBuilder");

builder.setLength(4);
System.out.println(builder);        // Java
System.out.println(builder.length()); // 4

builder.setLength(7);
System.out.println(builder.length()); // 7
~~~

After the first call, characters from index 4 onward are discarded. After the second call, the builder has length 7; the three new positions are filled with NUL characters.

The method does not return the builder. It modifies the current object directly, so subsequent operations can be performed on the same instance.

## 3. Truncating: discarding the trailing part

When `newLength` is less than `length()`, `setLength` keeps characters at indices from 0 to `newLength - 1` and discards the rest.

~~~java
StringBuilder message = new StringBuilder("Order-2026-READY");

message.setLength(10);

System.out.println(message);        // Order-2026
System.out.println(message.length()); // 10
~~~

This is a simple way to truncate the end when the cut position is already determined. If you need to delete a middle slice, use `delete(start, end)`; if you need to replace a slice, use `replace(start, end, text)`.

### 3.1. Clearing all content while keeping the builder

`setLength(0)` sets the logical length to 0:

~~~java
StringBuilder buffer = new StringBuilder(128);
buffer.append("request payload");

buffer.setLength(0);

System.out.println(buffer.length()); // 0
buffer.append("next request");
~~~

This approach is useful when a worker sequentially processes multiple records and wants to reuse a builder. It avoids creating a new builder in each loop iteration.

## 4. Expanding: new positions contain NUL characters

When `newLength` is greater than the current length, `StringBuilder` expands the content with NUL characters. This can be observed by reading each character:

~~~java
StringBuilder builder = new StringBuilder("AB");
builder.setLength(5);

System.out.println(builder.length()); // 5
System.out.println((int) builder.charAt(0)); // 65 ('A')
System.out.println((int) builder.charAt(1)); // 66 ('B')
System.out.println((int) builder.charAt(2)); // 0
System.out.println((int) builder.charAt(3)); // 0
System.out.println((int) builder.charAt(4)); // 0
~~~

The first two characters remain `A` and `B`. The three expanded positions have char value 0.

You can check for NUL with:

~~~java
if (builder.charAt(2) == (char) 0) {
    System.out.println("position 2 is NUL");
}
~~~

You should not just print the builder and look at the output to determine whether content was expanded. NUL usually does not render as a visible glyph; some terminals or logging tools may ignore it, display a replacement symbol, or handle it specially. Inspect `length()` and character values.

### 4.1. NUL is not the string "null"

The following two contents are completely different:

~~~java
StringBuilder nul = new StringBuilder("A");
nul.setLength(3); // A + U+0000 + U+0000

StringBuilder word = new StringBuilder("Anull");
~~~

The first builder has three characters: `A` and two NUL characters. The second builder has five visible characters: `A`, `n`, `u`, `l`, `l`.

NUL also does not terminate the content of `StringBuilder`. Java stores the length separately; characters after NUL can still be read and modified by index.

### 4.2. NUL is preserved in the resulting String

`toString()` creates a `String` containing the exact current content, including NUL characters:

~~~java
StringBuilder builder = new StringBuilder("A");
builder.setLength(3);

String value = builder.toString();
System.out.println(value.length());       // 3
System.out.println(value.charAt(1) == 0); // true
System.out.println(value.indexOf("A"));   // 0
~~~

If passing the result to a file, log, JSON, CSV, or text protocol, NUL can make data hard to read or invalid under the target system's conventions. Only expand with `setLength` when you genuinely want NUL code units; if padding is desired, write the padding character explicitly.

## 5. Filling the newly expanded positions

One intentional usage is pre-allocating length and then assigning values to each position using `setCharAt`:

~~~java
StringBuilder code = new StringBuilder("AB");
int oldLength = code.length();
int targetLength = 5;

code.setLength(targetLength);
for (int i = oldLength; i < targetLength; i++) {
    code.setCharAt(i, '0');
}

System.out.println(code); // AB000
~~~

Here `setLength` creates three NUL positions, and then the loop overwrites each position with `'0'`. The result no longer contains NUL.

If the goal is to append padding, a clearer approach is usually appending directly:

~~~java
StringBuilder code = new StringBuilder("AB");
while (code.length() < 5) {
    code.append('0');
}
~~~

Choose `setLength` when you need to prepare a fixed-index region to write into; choose `append` when you simply need to append characters.

### 5.1. setCharAt only writes within current length

`setCharAt(index, ch)` requires `0 <= index < length()`. You cannot call `setCharAt` at a position outside the current length just because capacity has spare room.

~~~java
StringBuilder builder = new StringBuilder(20);
builder.setCharAt(0, 'X'); // Lỗi: length vẫn bằng 0

builder.setLength(1);
builder.setCharAt(0, 'X'); // Hợp lệ
~~~

Capacity is the storage space that can be allocated; it does not automatically turn indices beyond length into accessible characters.

## 6. length and capacity are two different concepts

- `length()` is the number of logical characters currently in the builder.
- `capacity()` is the number of characters the builder can hold before needing to expand internal storage.

Example:

~~~java
StringBuilder builder = new StringBuilder(32);
builder.append("ABC");

System.out.println(builder.length());   // 3
System.out.println(builder.capacity()); // ít nhất 32

builder.setLength(10);
System.out.println(builder.length());   // 10
System.out.println(builder.capacity()); // vẫn ít nhất 32
~~~

If `newLength` is set larger than current capacity, the builder automatically increases capacity to hold the new content. The specific growth rule is an implementation detail; do not rely on a fixed growth formula. After every operation, capacity is always sufficient to hold length.

`ensureCapacity(minimumCapacity)` only requests storage large enough; it does not change length and does not add NUL characters:

~~~java
StringBuilder builder = new StringBuilder();
builder.ensureCapacity(100);

System.out.println(builder.length()); // 0
~~~

Distinction:

| Method | Changes length? | Changes logical content? |
| --- | --- | --- |
| `setLength(n)` | Yes | Yes; truncates or appends NUL. |
| `ensureCapacity(n)` | No | No. |
| `append(value)` | Yes | Appends value to the end. |
| `setCharAt(i, ch)` | No | Replaces one character within length. |

## 7. Practical usage patterns

### 7.1. Reusing a buffer when generating multiple lines

A worker can use one builder to generate multiple output lines:

~~~java
StringBuilder line = new StringBuilder(128);

for (int i = 1; i <= 3; i++) {
    line.setLength(0);
    line.append("item-");
    line.append(i);
    line.append(",status=READY");

    writeLine(line.toString());
}
~~~

`setLength(0)` clears the logical content before building the next line. If the buffer already has an appropriate capacity, the builder can reuse storage without allocating a new buffer for each iteration. Still, `toString()` creates an independent result `String`.

### 7.2. Creating a fixed-length character region

Some internal formats need a fixed character region to fill by index:

~~~java
StringBuilder record = new StringBuilder();
record.setLength(8);

for (int i = 0; i < record.length(); i++) {
    record.setCharAt(i, ' ');
}

record.setCharAt(0, 'A');
record.setCharAt(1, 'B');
record.setCharAt(7, 'Z');
~~~

After the loop, all positions have had NUL replaced with spaces before writing fields. If the filling step is omitted, unassigned positions still contain NUL.

For data transmitted over a network or files with a fixed byte layout, `StringBuilder` does not replace a byte buffer/charset encoder. Character length does not equal byte length after encoding to UTF-8 or another charset.

## 8. Be careful with Unicode and surrogate pairs

`StringBuilder` stores content in UTF-16. `length()` and `setLength(int)` operate on `char` code units, not Unicode code points or user-visible characters.

A character outside the Basic Multilingual Plane is represented by a surrogate pair consisting of two code units. If truncated mid-pair, the string can be left with a lone surrogate:

~~~java
StringBuilder text = new StringBuilder("A😀B");
System.out.println(text.length()); // 4 code units

text.setLength(2); // Giữ A và high surrogate, cắt low surrogate
~~~

The result no longer holds a valid surrogate pair for the original emoji. If you need to truncate by code point count, compute the UTF-16 position using `offsetByCodePoints` first:

~~~java
StringBuilder text = new StringBuilder("A😀B");
int codePointsToKeep = 2;
int end = text.offsetByCodePoints(0, codePointsToKeep);
text.setLength(end);
~~~

In the example, the first two code points are `A` and the emoji; `offsetByCodePoints` returns the UTF-16 position immediately after that surrogate pair. For truncating by grapheme cluster (for example, letters with combining marks or joined emoji), code points are still not enough; an appropriate grapheme-handling library is needed.

## 9. Input errors and index bounds

You cannot set a negative length:

~~~java
StringBuilder builder = new StringBuilder("data");
builder.setLength(-1); // Ném IndexOutOfBoundsException
~~~

Additionally:

- `charAt(index)` is only valid when index is in `[0, length())`.
- `setCharAt(index, ch)` has the same index bounds.
- `getChars(srcBegin, srcEnd, dst, dstBegin)` requires the source range to lie within length and the destination array to have enough space.
- `setLength(0)` is valid and leaves the builder empty.
- Expanding length does not automatically fill spaces or business default values; it fills NUL.

If length is calculated from external data, check business limits before calling `setLength`. An abnormally large value can force the builder to allocate a large memory region and cause memory pressure.

## 10. Thread safety and builder ownership

`StringBuilder` is not thread-safe. `setLength`, `append`, and `setCharAt` all modify the same internal state; if multiple threads operate on one instance concurrently, content and length may no longer match expectations.

Simple design rule:

- Create the builder locally inside a method or for each task.
- Do not pass a builder currently being modified for another thread to read.
- Only publish `toString()` after construction is complete.
- If a mutable buffer truly must be shared, synchronize the entire sequence of operations; usually sharing should be avoided.

`StringBuffer` has synchronized methods and remains a valid Java API, but do not switch to it purely out of habit if a builder can be privately owned by a single thread. Choose the structure according to the actual sharing model.

## 11. Common mistakes

| Wrong assumption | Reality |
| --- | --- |
| Expanding length adds spaces. | `setLength` fills NUL characters (U+0000). |
| NUL is the same as the literal string `"null"`. | NUL is one code unit with value 0; the string `"null"` has four ordinary characters. |
| NUL terminates the builder's content. | The builder stores length separately; characters after NUL still exist and can be accessed. |
| Capacity equals length. | Capacity is storage limit; length is logical character count. |
| ensureCapacity increases length. | It only requests storage space without adding content. |
| setCharAt can write to any index smaller than capacity. | The index must lie within the current length. |
| setLength(0) frees the entire buffer. | It sets length to 0; capacity may still be retained for reuse. |
| Truncating by length always keeps Unicode characters intact. | length counts UTF-16 code units; it can cut mid-surrogate pair. |
| Newly expanded content can be used safely as text payload. | NUL may be unsuitable for logs, files, or target protocols; handle proactively. |
| StringBuilder is safe when shared across multiple threads. | StringBuilder is mutable and not thread-safe. |

## 12. Self-check exercises

**Question 1.** A builder has content `"HELLO"`. Calling `setLength(2)` produces what result?

**Answer:** Logical content becomes `"HE"` and length equals 2.

**Question 2.** A builder has content `"AB"`. Calling `setLength(4)` puts what in the two new positions?

**Answer:** Two NUL characters (U+0000), not spaces or the text `"null"`.

**Question 3.** How do you check whether an expanded position is NUL?

**Answer:** Read with `charAt(index)` and compare with `(char) 0`.

**Question 4.** Does `setLength(0)` set capacity to 0?

**Answer:** No. It sets length to 0; existing capacity is usually still retained.

**Question 5.** Does `ensureCapacity(100)` make the builder contain 100 characters?

**Answer:** No. It only requests a minimum capacity; length and content do not change.

**Question 6.** Why shouldn't an emoji be truncated by arbitrarily decreasing length by one code unit?

**Answer:** Emoji outside the BMP use a surrogate pair; cutting mid-pair leaves an unpaired surrogate. Use `offsetByCodePoints` when truncating by code point is needed.

**Question 7.** Should one StringBuilder be shared across multiple workers?

**Answer:** Not without explicit synchronization. Give each task or thread its own builder.

## Remember

`StringBuilder.setLength(n)` changes the logical length: truncating the tail if n is smaller than length, or adding NUL characters (U+0000) if n is larger. NUL is real content, not a space, the text `"null"`, or a string terminator. `setLength(0)` is useful for reusing a builder but does not automatically release capacity; `ensureCapacity` only reserves capacity without increasing length. Indices for `setCharAt` must lie within length. Because StringBuilder operates on UTF-16 code units, avoid cutting mid-surrogate pair and do not share a mutable instance across multiple threads.

### References

- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): contract of `setLength`, `length`, `capacity`, and character operations.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): UTF-16, surrogates, and code point operations.
