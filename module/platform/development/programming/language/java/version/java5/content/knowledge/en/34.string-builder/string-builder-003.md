# append for Strings, Primitives, and Objects

`StringBuilder` is a mutable sequence of characters, added in Java 5. The `append()` method appends data to the end of the current content and returns the builder itself, so multiple operations can be chained in a single expression. This is an appropriate way to build text across multiple steps, especially when accumulating content in a loop.

`append()` has many overloads for `String`, `CharSequence`, `char[]` arrays, primitives, and `Object`. Choosing the right overload helps control how data is converted into characters, how `null` is handled, and Unicode representation. `StringBuilder` is not synchronized; each builder should be owned by a single thread while being modified.

## 1. Why use StringBuilder.append()?

`String` is immutable: each concatenation creates a new string value. `StringBuilder` holds an expandable and mutable character buffer:

```java
StringBuilder message = new StringBuilder();
message.append("Order ");
message.append(1024);
message.append(" is ");
message.append("ready");

String result = message.toString();
// Order 1024 is ready
```

`append()` mutates the current builder and returns the same object:

```java
StringBuilder message = new StringBuilder();
message.append("Order ")
       .append(1024)
       .append(" is ")
       .append("ready");
```

The string is only created as an immutable `String` when `toString()` is called. Subsequent append calls can still modify the builder without altering Strings created earlier.

## 2. Overload groups of append()

Important overloads in `StringBuilder`:

| Data group | Representative overload | How it is added |
| --- | --- | --- |
| String | `append(String)` | Appends the characters of the string |
| String buffer | `append(StringBuffer)` | Appends the current characters of the StringBuffer |
| General sequence | `append(CharSequence)` | Appends the characters of the sequence |
| Sequence slice | `append(CharSequence, int, int)` | Appends the slice from start to end, excluding end |
| Character array | `append(char[])` | Appends all array elements |
| Array slice | `append(char[], int, int)` | Appends len characters starting from offset |
| Character | `append(char)` | Appends one UTF-16 code unit |
| Unicode code point | `appendCodePoint(int)` | Appends a code point, including code points requiring a surrogate pair |
| Boolean | `append(boolean)` | Appends `true` or `false` |
| Integer | `append(int)`, `append(long)` | Appends decimal representation |
| Floating-point | `append(float)`, `append(double)` | Appends floating-point representation |
| Object | `append(Object)` | Appends the conversion result via `String.valueOf(Object)` |

The overloads return `StringBuilder` to continue appending. They do not automatically add spaces, commas, brackets, or newlines; the application must append the needed separator characters.

## 3. append(String) and append(CharSequence)

`String` implements `CharSequence`, so both overloads can accept a String:

```java
String name = "Minh";

StringBuilder builder = new StringBuilder();
builder.append("Hello, ");
builder.append(name);

builder.append(" / ");
CharSequence status = "ACTIVE";
builder.append(status);

System.out.println(builder);
// Hello, Minh / ACTIVE
```

`CharSequence` is an abstraction for a sequence of characters; besides String, it can also be a `StringBuilder`, `StringBuffer`, or another implementation. When passing a mutable sequence, avoid letting another thread concurrently modify that sequence during append; `StringBuilder` does not provide a synchronized snapshot for a shared mutable source.

### 3.1. append(CharSequence, start, end)

This overload appends a character slice according to a half-open range: taking the character at `start` and stopping before `end`:

```java
StringBuilder builder = new StringBuilder();
builder.append("infrastructure", 0, 5);
System.out.println(builder); // infra
```

Indices must lie within the valid range of the sequence. `start` greater than `end`, negative `start`, or `end` exceeding the sequence length will cause `IndexOutOfBoundsException`.

With this overload, if the sequence is `null`, `StringBuilder` treats it as the string `"null"` and extracts the specified slice. For example:

```java
StringBuilder builder = new StringBuilder();
builder.append((CharSequence) null, 1, 3);
System.out.println(builder); // ul
```

This case is rarely used in ordinary applications; rely on it only when you want to represent null according to the exact contract of the overload.

## 4. append(char[]) and appending an array slice

When data is already in a character array, appending directly avoids manually creating an intermediate String:

```java
char[] header = {'J', 'a', 'v', 'a'};
StringBuilder builder = new StringBuilder();
builder.append(header);

System.out.println(builder); // Java
```

To append only part of an array:

```java
char[] buffer = {'A', 'B', 'C', 'D', 'E'};
StringBuilder builder = new StringBuilder();

builder.append(buffer, 1, 3);
System.out.println(builder); // BCD
```

The second parameter is `offset`, and the third parameter is `len` (number of elements), not the ending index. The validity condition is that `offset` and `len` are non-negative and the selected slice lies within the array. If the array is null, this overload throws `NullPointerException`; if the range is invalid, it throws `IndexOutOfBoundsException`.

Do not confuse the array overload with the `CharSequence` overload: `append(char[], offset, len)` uses offset and length; `append(CharSequence, start, end)` uses start and end bounds.

## 5. append(char) and appendCodePoint(int)

Java represents Strings in UTF-16. A `char` is a 16-bit code unit, not always a complete Unicode code point:

- Characters in the Basic Multilingual Plane are usually represented by a single `char`.
- Code points outside the BMP require two `char`s (a high surrogate and low surrogate pair).

`append(char)` appends only a single code unit:

```java
StringBuilder builder = new StringBuilder();
builder.append('A');
```

`appendCodePoint(int)` appends a valid Unicode code point. If the code point is outside the BMP, the builder appends the entire required surrogate pair:

```java
StringBuilder builder = new StringBuilder();
builder.appendCodePoint(0x1F600);

String emoji = builder.toString();
System.out.println(emoji);
```

If the value is not a valid Unicode code point (less than 0 or greater than `Character.MAX_CODE_POINT`), `appendCodePoint()` throws `IllegalArgumentException`.

When processing multilingual text or supplementary characters, do not assume `length()` counts the number of code points the user sees. `StringBuilder.length()` counts UTF-16 code units. You can use `codePointCount()` on CharSequence/String content when you need to count code points; a user-perceived grapheme cluster may consist of multiple code points.

## 6. Appending primitive types

`StringBuilder` has overloads for boolean, char, and numeric types:

```java
StringBuilder builder = new StringBuilder();

builder.append(true)
       .append(' ')
       .append(42)
       .append(' ')
       .append(9000000000L)
       .append(' ')
       .append(3.14f)
       .append(' ')
       .append(2.71828d);

System.out.println(builder);
```

Values are converted to their corresponding text representations:

| Type | Example | Appended form |
| --- | --- | --- |
| `boolean` | `true` | `true` |
| `char` | `'A'` | `A` |
| `int` | `42` | `42` |
| `long` | `9000000000L` | `9000000000` |
| `float` | `3.14f` | Decimal representation of Float |
| `double` | `2.71828d` | Decimal representation of Double |

`append(int)` and `append(long)` produce decimal integer representations. The floating-point overloads use the conversion of the corresponding numeric type, do not use the machine's locale, and do not allow setting precision like Formatter.

If grouping separators, fixed decimal places, or locale-specific formatting are needed, use `Formatter`/`String.format()` or an appropriate formatting API and then append the resulting string. `append(double)` does not replace `printf("%.2f", value)`.

### 6.1. Do not confuse appending a number with appending a string

`append(42)` selects the integer overload; `append("42")` selects the String overload. Both produce the same characters in this case, but have different data-type semantics. When formatting varies by locale or business rules, format the value first and then append the result:

```java
String formatted = String.format(Locale.US, "%,.2f", 12345.6);
StringBuilder builder = new StringBuilder("Total: ");
builder.append(formatted);
```

## 7. append(Object) and the toString() method

`append(Object)` converts an object to a string via `String.valueOf(Object)`:

```java
final class User {
    private final int id;

    User(int id) {
        this.id = id;
    }

    @Override
    public String toString() {
        return "User#" + id;
    }
}

User user = new User(27);
StringBuilder builder = new StringBuilder("owner=");
builder.append(user);

System.out.println(builder); // owner=User#27
```

For a non-null object, the object's `toString()` is called. Therefore:

- `toString()` may produce a long string or be expensive.
- `toString()` may throw an exception.
- `toString()` may read mutable state and produce different results over time.
- You should not rely on the default `toString()` of an object for a stable communication format; that format typically contains the class name and a hash-like identity.

If the object is null, `append(Object)` appends the literal text `"null"`:

```java
StringBuilder builder = new StringBuilder();
builder.append((Object) null);
System.out.println(builder); // null
```

If an object needs to be formatted according to business rules, convert it explicitly before appending instead of letting a default `toString()` determine the output.

## 8. null and the ambiguous append(null) case

Many overloads accept reference types such as `String`, `StringBuffer`, `CharSequence`, `char[]`, and `Object`. Therefore the call:

```java
StringBuilder builder = new StringBuilder();
builder.append(null); // Compile-time error: ambiguous
```

may fail to compile because `null` can match multiple overloads that do not have a direct subtype relationship with each other. Specify the type you want to pass:

```java
builder.append((String) null);       // nối "null"
builder.append((CharSequence) null); // nối "null"
builder.append((Object) null);       // nối "null"
```

Note that `char[]` behaves differently: `append((char[]) null)` throws `NullPointerException`, because the array overload accesses the array's length and elements. Therefore, if data can be null, check or normalize before appending:

```java
String value = findOptionalValue();
builder.append(value == null ? "" : value);
```

Choose a clear rule: append `"null"`, append an empty string, append a placeholder, or reject the data. Do not let an overload's incidental null behavior determine business formatting.

## 9. Appending multiple components in a loop

`append()` is especially useful when building content piece by piece:

```java
String[] names = {"An", "Binh", "Chi"};
StringBuilder csv = new StringBuilder();

for (int i = 0; i < names.length; i++) {
    if (i > 0) {
        csv.append(',');
    }
    csv.append(names[i]);
}

String result = csv.toString();
// An,Binh,Chi
```

The builder is reused in the loop, avoiding creating a new intermediate String for the entire result after every element. With repetitive concatenation logic, this approach usually reduces allocations and avoids escalating copying costs.

If the problem only concatenates a few values in a single expression, the `+` operator is usually easier to read and modern compilers/runtimes can optimize it. There is no need to replace every simple String concatenation with a builder. Use a builder when multiple append steps, loops, or structured output accumulation are needed.

## 10. Capacity and buffer expansion

`StringBuilder` stores content in a buffer with a capacity. Capacity is the current storage limit; length is the number of currently stored characters:

```java
StringBuilder builder = new StringBuilder(128);
builder.append("header");

System.out.println(builder.length());   // 6
System.out.println(builder.capacity()); // ít nhất 128
```

Related methods:

| Method | Meaning |
| --- | --- |
| `capacity()` | Current capacity of the buffer |
| `length()` | Current number of UTF-16 code units |
| `ensureCapacity(minimum)` | Requests minimum capacity |
| `setLength(newLength)` | Changes length; can truncate or expand content |
| `trimToSize()` | Requests reducing capacity close to current length |

When append exceeds capacity, the builder automatically expands. If the approximate size is known in advance, pass an initial capacity or call `ensureCapacity()` to reduce the number of buffer expansions and copies.

Do not rely on a specific internal capacity growth formula; that is an implementation detail that may change across JDKs. Rely only on the contract that capacity is enough to hold the content and can grow when needed.

### 10.1. Reusing a builder

Content can be cleared while retaining capacity using `setLength(0)`:

```java
StringBuilder builder = new StringBuilder(256);

builder.append("first result");
String first = builder.toString();

builder.setLength(0);
builder.append("second result");
String second = builder.toString();
```

This approach is useful when a sequential task generates multiple results of similar size. If the builder once held very large content, the large capacity may remain retained for a long time; consider creating a new builder or calling `trimToSize()` when there is a specific measured reason.

## 11. append returns the builder: writing readable expressions

Because each overload returns `StringBuilder`, a string can be built field by field:

```java
StringBuilder line = new StringBuilder(80);
line.append("id=").append(1024)
    .append(", state=").append("READY")
    .append(", active=").append(true);

String output = line.toString();
```

You should not build an overly long chained expression when there are conditions or complex business rules. You can split it into steps for easier debugging:

```java
StringBuilder line = new StringBuilder();
line.append("id=").append(id);

if (active) {
    line.append(", state=ACTIVE");
} else {
    line.append(", state=INACTIVE");
}
```

## 12. Thread safety and builder ownership

`StringBuilder` is not thread-safe. If two threads append to the same instance concurrently, they may race when modifying the buffer and the result has no guaranteed order. Do not use a shared mutable builder as a thread coordination mechanism.

Typical design:

- Each method or task owns a local builder.
- Each worker creates its own result and sends an immutable `String` via a queue or Future.
- An aggregator thread joins the results after receiving them.
- If a builder truly must be shared, protect the entire sequence of operations with the same lock; do not lock only individual calls when a record consists of multiple appends.

`StringBuffer` is a mutable class with synchronized methods. It is still a standard Java API, but you do not need to choose it by default simply because a program has multiple threads. In many cases, a separate builder per thread followed by merging results is clearer and has less contention. Method-level synchronization of `StringBuffer` also does not automatically make a sequence of multiple append calls an atomic transaction.

## 13. StringBuilder and StringBuffer

| Criterion | `StringBuilder` | `StringBuffer` |
| --- | --- | --- |
| Mutable | Yes | Yes |
| Internal synchronization | No | Yes |
| Thread-safe for single calls | No | Methods are synchronized |
| Single-thread performance | Usually less overhead | Has synchronization overhead |
| Usage in new code | Default choice for local builders | When method-level buffer synchronization semantics are needed |

Do not share a `StringBuilder` across threads just to avoid the overhead of `StringBuffer`. Choose an appropriate ownership model and measure performance on real workloads.

## 14. Performance and correctness considerations

- Do not call `toString()` after every append inside a loop if only the final result is needed; each conversion can create a new String.
- Do not append arbitrary objects if `toString()` has side effects, is expensive, or contains data that should not be logged.
- Do not use numeric append when locale-specific display rules or fixed precision are required.
- Do not share a mutable builder across threads without synchronization.
- Do not assume capacity grows by a fixed formula across JDK versions.
- If data comes from users, escaping must still be handled when putting the string into HTML, SQL, shell, or other formats; `append()` does not sanitize input.
- If appending multiple lines, add an appropriate line separator (`System.lineSeparator()` when platform-specific is needed) instead of assuming append adds a newline automatically.

## 15. Comprehensive example: creating a structured log line

Example building a log line from a string, integer, boolean, and object:

```java
final class RequestInfo {
    private final String path;

    RequestInfo(String path) {
        this.path = path;
    }

    @Override
    public String toString() {
        return path;
    }
}

int requestId = 2048;
boolean successful = true;
RequestInfo request = new RequestInfo("/api/orders");

StringBuilder log = new StringBuilder(96);
log.append("requestId=").append(requestId)
   .append(", path=").append(request)
   .append(", success=").append(successful)
   .append(", status=").append(successful ? 200 : 500);

String logLine = log.toString();
```

In the example:

- `append(int)` adds the request ID as a decimal number.
- `append(Object)` calls `RequestInfo.toString()` to get the path.
- `append(boolean)` adds `true` or `false`.
- `append(int)` adds the status code.
- `toString()` creates an immutable result string to pass to the logger.

In real systems, prefer a structured logger if querying by field is needed; `StringBuilder` is only responsible for concatenating text, and does not replace logging policies or sensitive-data masking.

## 16. Common mistakes

| Mistake | Consequence | How to handle |
| --- | --- | --- |
| Calling `append(null)` directly | Compile-time ambiguity among multiple overloads | Cast explicitly or normalize null |
| Thinking all overloads handle null the same way | Null `char[]` can throw NPE, null String/Object appends `"null"` | Check the overload contract |
| Confusing offset/length with start/end | Appends the wrong slice of an array or sequence | `char[]`: offset + len; `CharSequence`: start + end |
| Using `append(char)` for code points outside the BMP | Can append only half of a surrogate pair | Use `appendCodePoint(int)` |
| Thinking `length()` is the number of user-visible characters | UTF-16 code units differ from code points/graphemes | Choose the appropriate counting method |
| Calling `toString()` repeatedly in a loop | Creates many intermediate Strings | Convert once after appending finishes |
| Using `append(double)` to format currency | No control over business locale/precision | Use Formatter or an appropriate numeric API |
| Assuming appending Object only reads fields | `toString()` can be expensive or throw exceptions | Define a safe toString or convert explicitly |
| Sharing a StringBuilder across threads | Race conditions and undefined content | Local builder or synchronize the entire operation |
| Thinking capacity is length | Wrong memory estimates and logic conditions | Use `length()` for content, `capacity()` for capacity |
| Assuming append automatically adds delimiter/newline | Output fields stick together | Append delimiters explicitly |
| Using StringBuilder to sanitize input | Does not prevent XSS, SQL injection, or shell injection | Escape/parameterize according to output target |

## 17. Practice exercises

### Exercise 1 — Appending primitive types

Create the string `count=12, ready=true` using a `StringBuilder`, without using the `+` operator.

**Answer:**

```java
StringBuilder builder = new StringBuilder();
builder.append("count=").append(12)
       .append(", ready=").append(true);
```

### Exercise 2 — Selecting an array slice

Given `char[] data = {'J','a','v','a','5'}`. Append three characters starting at offset 1.

**Answer:**

```java
builder.append(data, 1, 3); // ava
```

The last parameter is the number of characters to append, not the ending index.

### Exercise 3 — Null overload

Why might `builder.append(null)` fail to compile? How do you intentionally append the text `"null"`?

**Answer:** multiple overloads taking reference types match the null literal equally. Explicitly choose a type, such as `builder.append((String) null)`, or append an explicit placeholder string.

### Exercise 4 — Unicode supplementary character

To add code point `0x1F600`, should you use `append(char)` or `appendCodePoint(int)`?

**Answer:** use `appendCodePoint(0x1F600)` because this code point requires two UTF-16 code units.

### Exercise 5 — Object

Which method does `append(user)` call when `user` is non-null?

**Answer:** conversion goes through `String.valueOf(Object)`, which calls `user.toString()`. If the object is null, the result is the text `"null"`.

### Exercise 6 — Capacity

A builder has capacity 100 and length 20. What happens when appending 90 more characters?

**Answer:** the builder automatically expands capacity enough to hold the new content. Do not rely on a specific internal capacity growth formula.

### Exercise 7 — Sharing across threads

Two workers concurrently append into one `StringBuilder`. Which organization is clearer?

**Answer:** each worker uses its own builder, passes the String result via Future/queue, and then an aggregator thread joins them. If a single builder must be shared, protect the entire operation with the same lock.

## Remember

- `StringBuilder` is a mutable sequence; `append()` appends to the end and returns the builder itself for chaining.
- Choose the overload according to the data: String, CharSequence, char array, char, code point, primitive, or Object.
- `append(char[])` uses offset and length; `append(CharSequence, start, end)` uses a half-open range.
- `appendCodePoint()` handles code points outside the BMP; `append(char)` appends only one UTF-16 code unit.
- `append(Object)` converts via `String.valueOf(Object)` and calls `toString()` when the object is non-null.
- `append(null)` can be ambiguous at compile time; specify the type explicitly or normalize null. Null `char[]` behaves differently from null String/Object.
- Use a builder for multi-step appends or loops; there is no need to replace every simple String concatenation.
- Capacity is storage capacity, and length is the current number of UTF-16 code units; the builder expands automatically when needed.
- `StringBuilder` is not thread-safe; prefer local builders and combine immutable Strings across threads.
- Use Formatter when precision, grouping, or locale is needed; append only joins characters and does not format by locale.
