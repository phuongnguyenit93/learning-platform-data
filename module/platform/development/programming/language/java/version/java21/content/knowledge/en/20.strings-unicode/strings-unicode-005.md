# StringBuilder.repeat with Code Point or CharSequence

Java 21 adds two `repeat` overloads to `StringBuilder`, making it easy to append a Unicode code point or a character sequence multiple times to the current builder. The method mutates the `StringBuilder` itself and returns the same instance so calls can be chained.

The two overloads address two different needs: repeating a single Unicode character by its code point, or repeating an entire `CharSequence` that may consist of multiple characters/code points. When working with Unicode text, distinguish code points from UTF-16 `char`s and from grapheme clusters (user-perceived character units).

## 1. Two repeat overloads in Java 21

`StringBuilder` provides two signatures:

```java
StringBuilder repeat(int codePoint, int count)
StringBuilder repeat(CharSequence cs, int count)
```

Both methods were added in Java 21, modify the current builder, and return a reference to that same builder.

| Overload | First parameter | Repeated content |
|---|---|---|
| `repeat(int codePoint, int count)` | A Unicode code point | The character representation of that code point |
| `repeat(CharSequence cs, int count)` | A character sequence | The entire content of `CharSequence` |

Simple example:

```java
StringBuilder line = new StringBuilder("Tasks: ");

line.repeat('*', 5);
line.append(" done");

System.out.println(line); // Tasks: ***** done
```

The character `'*'` has type `char`, which is widened to `int` when calling the code point overload. The builder is modified in place; no new `StringBuilder` is returned.

## 2. Repeating a Unicode code point

The overload `repeat(int codePoint, int count)` is used when you want to repeat a single code point. The `codePoint` parameter is a Unicode code value, not a position in the string and not a repeat count.

For characters inside the Basic Multilingual Plane (BMP), you can pass a `char` literal directly:

```java
StringBuilder stars = new StringBuilder();
stars.repeat('★', 4);

System.out.println(stars); // ★★★★
```

For characters outside the BMP, such as the rocket emoji `U+1F680`, you need to pass the code point as an `int`:

```java
StringBuilder rockets = new StringBuilder();
rockets.repeat(0x1F680, 3);

System.out.println(rockets); // 🚀🚀🚀
System.out.println(rockets.length());
// 6: each rocket occupies two UTF-16 code units

System.out.println(rockets.codePointCount(0, rockets.length()));
// 3: there are three Unicode code points
```

Java represents a code point outside the BMP using a UTF-16 surrogate pair. Thus, each rocket in the example occupies two `char`s, even though it is only a single code point. `StringBuilder.length()` counts UTF-16 code units; `codePointCount()` counts code points in the specified range.

If you pass a value that is not a valid Unicode code point, this overload throws `IllegalArgumentException`. A negative `count` also causes `IllegalArgumentException`. The `count` value is the number of copies to append, not the number of bytes or UTF-16 code units.

### Do not confuse code points with char

In Java, `char` is a 16-bit UTF-16 code unit. A Unicode character outside the BMP cannot be represented by a single `char`; it requires two code units. Therefore, you cannot write a `char` literal directly containing an emoji like `🚀`.

Use an `int` code point for the first overload:

```java
StringBuilder sb = new StringBuilder();
sb.repeat(0x1F680, 2); // U+1F680, twice
```

Do not pass a high surrogate or low surrogate separately when the goal is to repeat a supplementary character. Pass the full Unicode code value so Java produces the proper UTF-16 representation of the code point.

## 3. Repeating a CharSequence

The overload `repeat(CharSequence cs, int count)` is appropriate when the unit to repeat contains multiple code points or multiple UTF-16 code units. `CharSequence` can be a `String`, `StringBuilder`, `StringBuffer`, or another `CharSequence` implementation.

```java
StringBuilder message = new StringBuilder("Result: ");

message.repeat("OK ", 3);

System.out.println(message); // Result: OK OK OK
```

You can repeat a string containing emojis or combining characters:

```java
StringBuilder labels = new StringBuilder();
labels.repeat("👩‍💻", 3);

System.out.println(labels); // 👩‍💻👩‍💻👩‍💻
```

The string `👩‍💻` consists of multiple code points: the woman emoji, the zero-width joiner (ZWJ), and the laptop emoji. The `repeat(CharSequence, int)` overload repeats the entire string each time, preserving the code point sequence used to represent the combined emoji.

### Null in CharSequence

Unlike many reference-accepting methods of `StringBuilder`, this overload explicitly specifies that if `cs` is `null`, it repeats the four characters `"null"`:

```java
StringBuilder sb = new StringBuilder();
sb.repeat((CharSequence) null, 2);

System.out.println(sb); // nullnull
```

If `count` is `0`, no copies are appended. If `cs` is the empty string, the length does not increase even if `count` is greater than `0`. If `count` is negative, the method throws `IllegalArgumentException`.

Do not rely on `null` being converted to the text `"null"` as a way to handle missing business data. If `null` represents invalid data, validate and report an error explicitly before calling `repeat`.

## 4. Code points and grapheme clusters are not the same

A code point is a value in the Unicode codespace. However, a character perceived by a user on screen (*grapheme cluster*) can consist of multiple code points.

For example, the letter `é` can be represented in two ways:

- Precomposed form `U+00E9`: one code point.
- Decomposed form `e` (`U+0065`) plus combining acute accent `U+0301`: two code points.

If you use the code point overload to repeat only the letter `e`, the combining acute accent will not be repeated along with it:

```java
StringBuilder letters = new StringBuilder();
letters.repeat(0x0065, 3);

System.out.println(letters); // eee
```

If you want to repeat the entire sequence consisting of `e` and the combining acute accent, use the `CharSequence` overload:

```java
String accent = "e\u0301";

StringBuilder text = new StringBuilder();
text.repeat(accent, 3);

System.out.println(text); // ééé
System.out.println(text.codePointCount(0, text.length()));
// 6 code points: each cluster consists of e and a combining acute accent
```

`repeat(int, int)` repeats one code point; it does not segment a string into grapheme clusters. `repeat(CharSequence, int)` repeats the exact sequence passed in, making it more suitable when the unit to repeat consists of multiple code points. Even so, the method does not normalize Unicode and does not detect grapheme cluster boundaries; the caller must supply the exact sequence to repeat.

## 5. Chaining calls and combining with append

Because `repeat` returns the builder itself, you can chain multiple operations to build text templates:

```java
StringBuilder report = new StringBuilder();

report.repeat('=', 24)
      .append("\nJAVA 21\n")
      .repeat('-', 24)
      .append("\nCompleted: ")
      .repeat(0x2713, 3);

System.out.println(report);
```

Output:

```text
========================
JAVA 21
------------------------
Completed: ✓✓✓
```

You can combine `repeat` with `append`, `insert`, or other `StringBuilder` operations. Use `repeat` when appending the exact same content multiple times; if each item needs to vary by index or individual data, a regular loop is easier to read and more flexible.

## 6. Comparison with String.repeat

`String.repeat(int count)` has existed since Java 11 and remains a current API. This method creates and returns a new `String` containing the repeated content. Meanwhile, `StringBuilder.repeat` was added in Java 21 and appends the content to an existing builder.

```java
String token = "ab";

String repeated = token.repeat(3);
// repeated = "ababab"; token is unchanged

StringBuilder builder = new StringBuilder("prefix:");
builder.repeat(token, 3);
// builder = "prefix:ababab"; builder is modified
```

| Criterion | `String.repeat(count)` | `StringBuilder.repeat(..., count)` |
|---|---|---|
| Available since | Java 11 | Java 21 |
| Repeated unit | Content of the `String` itself | A code point or a `CharSequence` |
| Result | Returns a `String` | Returns the same `StringBuilder` |
| Mutates the receiver | No; `String` is immutable | Yes; `StringBuilder` is mutable |
| Can append directly into content under construction | Must concatenate result with other content | Can be called on the current builder |

If the final result needs to be a `String`, call `toString()` after finishing with the builder:

```java
StringBuilder builder = new StringBuilder("ha");
builder.repeat("!", 3);

String result = builder.toString(); // ha!!!
```

## 7. Capacity, memory, and thread safety

`StringBuilder` automatically grows its capacity when content exceeds its current size. Calling `repeat` with a large `count` can significantly increase the builder's memory usage; if the input data or `count` comes from a user, impose bounds to avoid generating unexpectedly large strings or causing memory pressure.

When the output size is known in advance, you can initialize the builder with an appropriate capacity or call `ensureCapacity(minimumCapacity)` before repeating. Capacity is measured in UTF-16 code units, not code points:

```java
String token = "🚀";
int count = 100;

int expectedChars = token.length() * count; // 2 * 100 UTF-16 code units
StringBuilder builder = new StringBuilder(expectedChars);
builder.repeat(token, count);
```

For the code point overload, a BMP code point typically adds one UTF-16 code unit; a code point outside the BMP adds two. For the `CharSequence` overload, the length grows by `cs.length()` multiplied by `count`.

`StringBuilder` is not synchronized and is not safe when multiple threads concurrently modify the same instance. If a mutable buffer must be shared across multiple threads, synchronize it using an appropriate mechanism or use `StringBuffer` when the API contract requires a synchronized buffer. Usually, it is better for each task to own its own builder and pass the finished `String` result to other threads.

## 8. Common mistakes

| Situation | Outcome | Solution |
|---|---|---|
| Passing a value outside the valid Unicode code point range | `IllegalArgumentException` | Validate the code point value before calling |
| Passing a negative `count` | `IllegalArgumentException` | Validate that `count` is non-negative |
| Expecting an emoji outside the BMP to increase `length()` by 1 | Incorrect because that emoji uses a UTF-16 surrogate pair | Use `codePointCount()` when counting code points |
| Using the code point overload to repeat a combined emoji or accented character with combining marks | Repeats only one code point, omitting the remaining code points | Pass the entire sequence via the `CharSequence` overload |
| Passing `null` expecting a `NullPointerException` | The `CharSequence` overload repeats the string `"null"` | Check for `null` explicitly if data is required |
| Using an excessively large `count` | Builder may require huge memory or fail to allocate | Cap `count` and output size |
| Multiple threads modifying the same builder concurrently | Race conditions or inconsistent data can occur | Do not share a mutable builder without synchronization |

## 9. Checklist for using StringBuilder.repeat

- [ ] Choose `repeat(int codePoint, int count)` when the repeated unit is a single code point.
- [ ] Choose `repeat(CharSequence cs, int count)` when you need to repeat an entire string or an identified grapheme cluster.
- [ ] Use an `int` code point for characters outside the BMP.
- [ ] Distinguish `StringBuilder.length()` (UTF-16 code units) from `codePointCount()`.
- [ ] Validate that `count` is non-negative and the code point is valid.
- [ ] Remember that `null` in the `CharSequence` overload is repeated as `"null"`.
- [ ] Bound the output size if `count` comes from external data.
- [ ] Do not share a mutable `StringBuilder` across multiple threads without synchronization.
- [ ] Call `toString()` when you need an independent `String` result.

## References

- [StringBuilder — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StringBuilder.html): both `repeat` overloads, return value, `IllegalArgumentException` conditions, `null` handling, and capacity.
- [Character — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Character.html): Unicode code points, code point bounds, and the number of UTF-16 code units needed to represent a code point.
- [String — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html): `String.repeat(int)` available since Java 11, which returns a new string.
- [Unicode Standard Annex #29: Unicode Text Segmentation](https://www.unicode.org/reports/tr29/): the concept of grapheme clusters and user-perceived character boundaries.
