# StringBuilder and Choosing How to Concatenate Strings in Java 27

String concatenation is a frequent operation when building notifications, generating report content, displaying lists, or assembling text from multiple pieces of data. In **Java 27**, an expression like `"Hello, " + name` is often the simplest and clearest choice. However, when appending thousands of text fragments inside a loop, a `StringBuilder` can be more appropriate. And when joining a list with a delimiter, `String.join` or `Collectors.joining` usually expresses intent best.

This lesson belongs to the **Strings and Text Data** chapter. The goal is not always to pick the single "fastest" API, but to **choose the right tool based on data structure, scope of mutation, and readability**. The examples use stable, actively supported APIs in Java SE 27, without relying on outdated optimization tricks or JVM internals.

## 1. Foundation: `String` Is Immutable, `StringBuilder` Is Mutable

`String` is an **immutable** sequence of characters: once the object is created, the content of that object itself does not change. Any operation that appears to "modify" a string actually creates or returns another `String`.

```java
String message = "Hello";
String original = message;

message = message + ", Java 27";

System.out.println(original); // Hello
System.out.println(message);  // Hello, Java 27
```

The variable `message` is **reassigned** to reference the new string; the object that `original` references still holds its initial content.

By contrast, `StringBuilder` is a **mutable sequence of characters**. Instead of creating a new `String` after every append operation, you can incrementally build the content inside the same builder:

```java
StringBuilder builder = new StringBuilder();

builder.append("Hello");
builder.append(", ");
builder.append("Java 27");

String message = builder.toString();

System.out.println(message); // Hello, Java 27
```

The `append` calls mutate the content of `builder`. Calling `toString()` produces a `String` result; mutating the builder afterward **does not alter** the string already obtained:

```java
StringBuilder builder = new StringBuilder("A");
String snapshot = builder.toString();

builder.append("B");

System.out.println(snapshot);           // A
System.out.println(builder.toString()); // AB
```

In summary:

| Property | `String` | `StringBuilder` |
| --- | --- | --- |
| Content after creation | Immutable | Can append, delete, insert, replace |
| Common concatenation style | `+`, `+=`, `concat` | `append(...)` |
| Result for general use | Already a `String` | Call `toString()` when the resulting string is needed |
| Well suited for | Text values, API parameters, a few simple joins | Step-by-step text construction, especially in loops |
| Sharing across threads | Content is immutable; publishing references still follows Java concurrency rules | **Not safe** if multiple threads mutate concurrently without synchronization |

Do not use `StringBuilder` in place of every `String`: a builder is a tool for **constructing**, whereas `String` is typically the **final value** form to return, store, or pass across APIs.

## 2. The `+` Operator: Prefer It for Short, Readable Joins

With a small number of parts, `+` syntax is easy to understand and requires less code:

```java
String user = "Lan";
int unread = 3;

String message = "Hi " + user + ", you have " + unread + " messages.";
System.out.println(message);
// Hi Lan, you have 3 messages.
```

When one operand of `+` is a `String`, Java performs string concatenation; the other values are converted to an appropriate text representation. A `null` reference value is represented as the string `"null"` during concatenation.

```java
String name = null;
System.out.println("Name: " + name); // Name: null
```

This **does not mean** `"null"` is a business-appropriate display value. If the data lacks a name, choose an explicit fallback:

```java
String displayName = name == null ? "(unnamed)" : name;
String label = "Name: " + displayName;
```

### 2.1. Evaluation Order of `+` Matters

`+` associates from left to right. When the first two operands are still numeric, Java performs numeric addition before encountering a `String`:

```java
System.out.println(1 + 2 + " items");   // 3 items
System.out.println("Item " + 1 + 2);    // Item 12
System.out.println("Item " + (1 + 2));  // Item 3
```

If an arithmetic result is a text component, use parentheses to avoid accidentally concatenating digits.

### 2.2. The Compiler Can Optimize String Concatenation

A constant expression such as:

```java
String title = "Java " + "27";
```

can be treated as a single string constant at compile time.

For expressions with dynamic data, modern compilers and JVMs apply optimization strategies for string concatenation. Since Java 9, `javac`'s default implementation switched to compiling string concatenation in a way that can use `invokedynamic`; **specific bytecode and allocation strategies are not something an application should depend on**.

Practical takeaway: **there is no need to write `new StringBuilder(...)` by hand for every `"A" + value + "B"` expression** out of a belief that every `+` creates an independent intermediate string. Prioritize clarity; change only if a loop structure or actual measurements show it is needed.

## 3. Common Problem: Repeated `+=` in a Loop

Consider building a list of numbers:

```java
String result = "";

for (int i = 1; i <= 5; i++) {
    result += i + " ";
}

System.out.println(result); // Prints: "1 2 3 4 5 " (with a trailing space)
```

The code is correct, yet on each iteration, `result` is assigned a new `String`. As the accumulated result grows longer, subsequent concatenations may have to process existing content repeatedly. With a large number of iterations, allocation and copying overhead can become significant.

Use a single accumulating builder instead of repeatedly compounding `String` values:

```java
StringBuilder result = new StringBuilder();

for (int i = 1; i <= 5; i++) {
    result.append(i).append(' ');
}

System.out.println(result.toString()); // Prints: "1 2 3 4 5 " (with a trailing space)
```

Using `+` in a **short expression** differs from repeated `+=` on an **ever-growing string variable**. The latter is the primary scenario where `StringBuilder` should be considered first.

Do not conclude that every loop using `+=` is always slow by a fixed factor: data length, iteration count, compiler, JIT, GC, and target runtime environment all play a role. When performance matters, measure with an appropriate benchmark on your actual JDK and workload (such as JMH), not just a few `System.nanoTime()` checks.

## 4. Using `StringBuilder` Correctly and Clearly

### 4.1. Creating a Builder

```java
StringBuilder empty = new StringBuilder();
StringBuilder fromText = new StringBuilder("Hello");
StringBuilder reserved = new StringBuilder(128);
```

- `new StringBuilder()` creates an empty builder with an initial *capacity* of **16** `char` units.
- `new StringBuilder("Hello")` initializes the builder from existing string content.
- `new StringBuilder(128)` creates an empty builder with an initial capacity of **128** `char` units; this is reserved space, not 128 characters of existing content.

### 4.2. `append` Has Many Overloads

`StringBuilder.append(...)` accepts `String`, `CharSequence`, `char`, numbers, `boolean`, `Object`, `char[]` arrays, and several other types:

```java
StringBuilder sb = new StringBuilder();

sb.append("Code ")
  .append(27)
  .append(": ")
  .append(true);

System.out.println(sb); // Code 27: true
```

Each `append` call returns **that same builder**, allowing calls to be written as *method chaining* in the desired order.

```java
StringBuilder sb = new StringBuilder("A");
System.out.println(sb.append("B") == sb); // true
```

Line breaks should help readers recognize the content components:

```java
StringBuilder message = new StringBuilder();
message.append("User: ").append(userName).append('\n')
       .append("Quantity: ").append(quantity).append('\n')
       .append("Status: ").append(status);
```

### 4.3. Converting to a String When Finished

When the result must pass into an API expecting `String`, call `toString()` at the end of construction:

```java
static String buildGreeting(String name) {
    StringBuilder sb = new StringBuilder();
    sb.append("Hello, ").append(name).append('!');
    return sb.toString();
}
```

Do not call `toString()` after **every** `append` if your goal is accumulating inside the same builder. Doing so does not produce wrong output, but it can create unnecessary intermediate strings.

## 5. String Manipulation Methods of `StringBuilder`

`StringBuilder` provides more than just `append`. It supports inserting, deleting, replacing, and reading content:

| Method | Effect | Notes |
| --- | --- | --- |
| `append(value)` | Appends content to the end | Can be chained repeatedly |
| `insert(index, value)` | Inserts at a position | Index must be valid |
| `delete(start, end)` | Deletes the range `[start, end)` | `end` is exclusive |
| `deleteCharAt(index)` | Deletes one `char` unit | Be careful with surrogate pairs |
| `replace(start, end, text)` | Replaces the range `[start, end)` | Mutates builder content |
| `setCharAt(index, ch)` | Sets one `char` at a position | Can break a surrogate pair |
| `charAt(index)` | Reads one `char` | Returns a UTF-16 unit |
| `length()` | Current length | Measured in UTF-16 units |
| `capacity()` | Current capacity | Not the content length |
| `ensureCapacity(n)` | Requests minimum capacity | Use when size can be estimated |
| `setLength(n)` | Changes the builder's logical length | `setLength(0)` is often used to clear logical content |
| `toString()` | Obtains the `String` result | Result does not change on subsequent builder edits |

Example:

```java
StringBuilder sb = new StringBuilder("Java Text");

sb.insert(5, "27 ");
System.out.println(sb); // Java 27 Text

sb.replace(8, 12, "String");
System.out.println(sb); // Java 27 String

sb.delete(4, 7);
System.out.println(sb); // Java String
```

In this example, the indexes refer to positions in the current string, not fixed positions of the initial content. With Unicode text containing characters outside the BMP, distinguish `char` indexes from user-perceived character positions (see the Unicode section).

### 5.1. `length()` Differs from `capacity()`

```java
StringBuilder sb = new StringBuilder(64);

System.out.println(sb.length());        // 0
System.out.println(sb.capacity() >= 64); // true

sb.append("abc");
System.out.println(sb.length()); // 3
```

- `length` is the number of UTF-16 units **currently holding content**.
- `capacity` is the number of UTF-16 units the builder can hold before needing to expand.
- When appends exceed capacity, the builder expands automatically. There is no need to call `ensureCapacity` before every `append`.
- If you know in advance that the text will be very long, reserving a reasonable capacity can reduce the number of expansions. Do not allocate a huge capacity based on vague guesses.

You can use `setLength(0)` to logically clear and reuse a builder:

```java
StringBuilder sb = new StringBuilder(256);
sb.append("Report run 1");

// After finishing with the first result:
sb.setLength(0);
sb.append("Report run 2");
```

However, the builder can still retain a large buffer in memory. `setLength(0)` **is not a mechanism for wiping sensitive information from memory** and is unsuitable as a security measure for sensitive data. For most applications, creating a new local builder per task is clearer and less risky.

## 6. Choosing a Concatenation Approach by Problem

| Problem | Option to consider | Why |
| --- | --- | --- |
| Joining a few parts in clear order | `+` | Readable; compiler/JVM can optimize |
| Generating content incrementally in loops or across branches | `StringBuilder` | Accumulates in one mutable object |
| Joining a list of strings with a delimiter | `String.join(delimiter, ...)` | Avoids manual "last element" checks |
| Adding elements over time, needing prefix/suffix | `StringJoiner` | Delimiter, prefix, and suffix managed centrally |
| Existing `Stream<CharSequence>` or need filter/map then join | `Collectors.joining(...)` | Joins as a step in a pipeline |
| Formatting numbers, dates, widths, decimal separators by locale | `String.format(locale, format, args...)` or dedicated formatter API | Separates **data formatting** from **string concatenation** |
| Fixed multi-line text block | Text block `"""..."""` | More readable than many literal concatenations |
| Building text written to an `Appendable`/`Writer` target | Write parts directly when appropriate | Avoids necessarily holding the entire text as a single `String` |

Rule of thumb: choose the style that **immediately communicates the business requirement when read**, then consider performance when data volume is large enough or concrete measurements warrant it.

## 7. `String.join`: Joining Elements with a Delimiter

When you already have string elements, `String.join` is a great fit:

```java
import java.util.List;

List<String> languages = List.of("Java", "Kotlin", "Scala");

String names = String.join(", ", languages);
System.out.println(names); // Java, Kotlin, Scala
```

Use varargs when the number of elements is known:

```java
String path = String.join("/", "api", "v1", "users");
System.out.println(path); // api/v1/users
```

`String.join` places the delimiter **between** elements without adding a leading or trailing delimiter. It is useful when a linear list is required.

A few points to keep in mind:

- The API accepts elements of type `CharSequence` (e.g., `String`, `StringBuilder`); it does not directly accept arbitrary object types without conversion.
- A `null` element may be represented as `"null"`; do not let missing data enter the output unintentionally.
- You cannot call `String.join(", ", numbers)` if `numbers` is a `List<Integer>`: convert the numbers to strings first.
- `String.join` only inserts delimiters; it **does not** automatically escape commas, quotes, or newlines inside CSV data.

If you want to treat `null` as a placeholder value, handle it while preparing the data:

```java
String displayName = userName == null ? "(unknown)" : userName;
String row = String.join(" | ", userId, displayName);
```

## 8. `StringJoiner`: Building Lists Incrementally with Prefix/Suffix

When elements are not yet collected into a collection or you need output shaped like `[a, b, c]`, `StringJoiner` is a clear choice:

```java
import java.util.StringJoiner;

StringJoiner joiner = new StringJoiner(", ", "[", "]");

joiner.add("red");
joiner.add("green");
joiner.add("blue");

System.out.println(joiner); // [red, green, blue]
```

Unlike manual builder code, the author does not need to check whether a comma should precede the next element.

```java
StringJoiner labels = new StringJoiner(" | ");
labels.add("processing").add("high priority");
System.out.println(labels.toString()); // processing | high priority
```

With `new StringJoiner(", ", "[", "]")`, if no element has been added yet, `toString()` returns `"[]"` by default. You can customize the empty-state string:

```java
StringJoiner joiner = new StringJoiner(", ", "[", "]");
joiner.setEmptyValue("(no data)");
System.out.println(joiner.toString()); // (no data)
```

When the data is not a simple list but a multi-line structure mixing headers, totals, and optional parts, `StringBuilder` remains more flexible.

## 9. `Collectors.joining`: Joining After `map` or `filter`

If elements are already being processed in a stream, use the `Collectors.joining` collector:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> tags = List.of(" Java ", " ", "JDK27", " StringBuilder ");

String result = tags.stream()
        .map(String::strip)
        .filter(tag -> !tag.isEmpty())
        .collect(Collectors.joining(" | ", "[", "]"));

System.out.println(result); // [Java | JDK27 | StringBuilder]
```

Available overloads:

- `Collectors.joining()`: joins with no delimiter.
- `Collectors.joining(delimiter)`: inserts a delimiter.
- `Collectors.joining(delimiter, prefix, suffix)`: adds both prefix and suffix.

For a stream that is not yet strings, convert to strings first:

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> ids = List.of(10, 20, 30);

String csvLike = ids.stream()
        .map(String::valueOf)
        .collect(Collectors.joining(", "));

System.out.println(csvLike); // 10, 20, 30
```

This example produces a comma-separated string, but it is **not a complete CSV serializer** when input data contains delimiters, quotes, or newlines.

Use streams when you already have a pipeline or need filtering/transformation. If you just want to join three static strings, creating a dedicated stream only makes the code longer without benefit.

## 10. `String.format` and `formatted`: When Formatting Is the Primary Need

Not every problem is just "joining a few strings." When you need to display numbers with a specific decimal precision, column widths, or multiple placeholders, using a formatter is usually easier to control.

```java
import java.util.Locale;

String line = String.format(
        Locale.ROOT,
        "Product: %s | Quantity: %d | Price: %.2f",
        "Notebook",
        3,
        12.5
);

System.out.println(line);
// Product: Notebook | Quantity: 3 | Price: 12.50
```

`String.format` supports conversions like `%s`, `%d`, `%f`, along with width and precision syntax. For locale-dependent formatting, choose `Locale` according to the target user or system requirement:

```java
Locale displayLocale = Locale.forLanguageTag("vi-VN");
String text = String.format(displayLocale, "Quantity: %,d", 12000);
```

Specifying the locale explicitly is especially important for formatting used in exported reports or data with stability requirements. Do not assume thousands separators are identical across every environment.

For short format expressions, `String.formatted(Object...)` is also a current API:

```java
String message = "Hello %s, you have %d notifications."
        .formatted("Lan", 3);
```

`formatted` formats using the environment's default locale. If you need locale control, use the `String.format(Locale, ...)` overload.

**Distinguish intent:** `+` and `StringBuilder` primarily concatenate components, whereas `String.format` provides a **formatting language**. A formatter can incur higher overhead than simple concatenation; do not use it for every short message when `+` syntax is already clear.

For dates/times, currencies, or numbers requiring business-standard formatting, consider specialized APIs such as `DateTimeFormatter` or `NumberFormat` instead of assembling strings manually and assuming locale rules.

## 11. Text Blocks and Multi-Line Text

Java stably supports *text blocks* for multi-line literals:

```java
String instructions = """
        Instructions:
        1. Sign in.
        2. Select a document.
        3. Confirm.
        """;
```

A text block still produces an immutable `String`; it is **not** a builder and does not automatically interpolate dynamic variables.

When you need to insert a few values into multi-line text, you can combine a text block with `formatted`:

```java
String summary = """
        Account: %s
        Status: %s
        """.formatted(accountId, status);
```

If multi-line content is generated from a variable number of records, using `StringBuilder` or writing parts directly to a `Writer` is more flexible than trying to declare many static placeholders.

Do not confuse text blocks with string template proposals that previously appeared as previews in earlier JDK releases and did not become stable syntax. This lesson uses only officially supported mechanisms in Java 27.

## 12. Complete Example: Generating an Invoice from a Product List

Suppose an application receives a list of line items and needs to output a text string containing a header, individual lines, and a total. Because the number of lines varies, `StringBuilder` expresses the intent well; `Collectors.joining` serves separately for a list of tags.

Create `StringCompositionDemo.java`:

```java
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

public class StringCompositionDemo {

    record LineItem(String name, int quantity, long unitPrice) {}

    static String buildReceipt(List<LineItem> items) {
        StringBuilder sb = new StringBuilder(128);
        sb.append("INVOICE").append('\n');

        long total = 0;

        for (LineItem item : items) {
            long amount = Math.multiplyExact(item.quantity(), item.unitPrice());
            total = Math.addExact(total, amount);

            sb.append("- ")
              .append(item.name())
              .append(" x ")
              .append(item.quantity())
              .append(": ")
              .append(amount)
              .append(" VND")
              .append('\n');
        }

        sb.append("Total: ").append(total).append(" VND");
        return sb.toString();
    }

    static String formatTags(List<String> tags) {
        return tags.stream()
                .map(String::strip)
                .filter(tag -> !tag.isEmpty())
                .collect(Collectors.joining(" | ", "[", "]"));
    }

    public static void main(String[] args) {
        List<LineItem> items = List.of(
                new LineItem("Pen", 2, 5_000),
                new LineItem("Notebook", 1, 18_000)
        );

        System.out.println(buildReceipt(items));
        System.out.println(formatTags(List.of("java", " text ", "", "JDK27")));

        String footer = String.format(
                Locale.ROOT, "There are %d line items.", items.size()
        );
        System.out.println(footer);
    }
}
```

Run with JDK 27, saving the file in UTF-8:

```bash
javac -encoding UTF-8 StringCompositionDemo.java
java StringCompositionDemo
```

Output:

```text
INVOICE
- Pen x 2: 10000 VND
- Notebook x 1: 18000 VND
Total: 28000 VND
[java | text | JDK27]
There are 2 line items.
```

Analysis of tool selection:

1. `StringBuilder(128)` reserves a reasonable initial capacity for a small report. The value 128 is only an example; it does not mean every report needs this capacity.
2. The `for` loop appends each line with `append` instead of repeatedly executing `receipt += line`.
3. The method returns a `String` via `toString()` so the caller receives a stable text value.
4. `formatTags` already has list data requiring filtering and transformation, so `Collectors.joining` fits better than a manual builder.
5. The footer has a count placeholder, so `String.format` clarifies the formatting intent.
6. `Math.multiplyExact` and `Math.addExact` are used to detect `long` overflow instead of silently producing a wrong total. In production, you also need constraints on non-negative quantities and unit prices, currency units, and an error-handling strategy.

The example uses three tools in the same program because **each tool solves a different problem shape**, not because an application must pick only one concatenation style.

## 13. String Concatenation and Unicode: `length()` Does Not Count "Visible Characters"

Both `String` and `StringBuilder` operate on character sequences according to Java's UTF-16 representation. Therefore:

- `length()` returns the number of **UTF-16 code units**, which does not necessarily equal the number of Unicode code points.
- Characters outside the *Basic Multilingual Plane* (BMP) typically require **two** UTF-16 units (*surrogate pair*).
- A user-perceived character can consist of **multiple code points**, such as a letter with combining marks or a joined emoji sequence.

Example with a rocket emoji:

```java
StringBuilder sb = new StringBuilder("A");
sb.appendCodePoint(0x1F680); // 🚀

System.out.println(sb);                              // A🚀
System.out.println(sb.length());                     // 3 UTF-16 units
System.out.println(sb.codePointCount(0, sb.length())); // 2 code points
```

Here `A` takes one UTF-16 unit and the emoji takes two; total `length()` equals 3, while total code points equal 2.

When assembling text, `append` handles character units; this is generally safe for joining whole strings. However, when inserting, deleting, or slicing by **`char` index**, avoid splitting a surrogate pair or breaking a display character cluster. For operations by *grapheme cluster*, use an appropriate Unicode segmentation algorithm; `length()` alone does not solve this requirement.

### 13.1. `append(CharSequence, start, end)` Avoids Intermediate Substrings When Appropriate

```java
CharSequence source = "ABCDE";
StringBuilder sb = new StringBuilder();

sb.append(source, 1, 4);
System.out.println(sb); // BCD
```

With the `CharSequence` overload, `start` is the starting index and `end` is the **exclusive** index. By contrast, with the three-argument `char[]` overload, the third argument is the **length** rather than the ending index:

```java
char[] chars = {'A', 'B', 'C', 'D', 'E'};
StringBuilder sb = new StringBuilder();

sb.append(chars, 1, 3);
System.out.println(sb); // BCD: offset=1, len=3
```

When working with UTF-16, both overloads require valid indexes, and developers must still guard Unicode boundaries if they want to avoid cutting in the middle of a surrogate pair.

## 14. `null` Cases and Surprising Overloads

### 14.1. `append` Is Not an Input Validation Mechanism

With certain overloads, `null` is represented as the four characters `"null"`:

```java
String text = null;
StringBuilder sb = new StringBuilder();

sb.append("Value: ").append(text);
System.out.println(sb); // Value: null
```

When input data may be missing, decide the replacement value explicitly:

```java
String label = text == null ? "(empty)" : text;
sb.append(" / ").append(label);
```

Do not assume that **every** `StringBuilder` overload or constructor handles `null` identically: some other calls can throw `NullPointerException`. Rely on actual method signatures and API documentation.

### 14.2. `append(char[])` Differs from `append(Object)`

```java
char[] letters = {'J', 'D', 'K'};

System.out.println(new StringBuilder().append(letters));          // JDK
System.out.println(new StringBuilder().append((Object) letters)); // Form like [C@...
```

When the argument is `char[]`, the matching overload appends the **contents of the character array**. When cast to `Object`, Java uses the array object's representation, which is rarely the text a reader wants to see.

If data is typed as `Object` while actually holding a `char[]`, handle the type before appending rather than calling `append(obj)` and hoping it renders nicely. A similar issue applies to other arrays: when you need to display contents, use `Arrays.toString` or `Arrays.deepToString` depending on the data structure.

### 14.3. `StringBuilder` Does Not Override `equals` by Content

`StringBuilder` implements `Comparable<StringBuilder>` but **does not override `Object.equals`**. Do not use `builderA.equals(builderB)` to compare text:

```java
StringBuilder a = new StringBuilder("abc");
StringBuilder b = new StringBuilder("abc");

System.out.println(a.equals(b)); // false: two separate objects
System.out.println(a.toString().equals(b.toString())); // true
```

When storing keys in a `HashMap` or comparing content, using a finalized `String` is usually more sensible than a mutable builder. Be especially cautious when placing `StringBuilder` into collections with sorting or comparison rules: `compareTo` compares content, whereas `equals` retains identity semantics.

## 15. Thread Safety and Builder Lifecycle

`StringBuilder` **provides no synchronization guarantees**. Two threads concurrently calling `append`, `delete`, or `toString` on the same builder without proper coordination can produce inconsistent behavior.

**Recommended design:** use a **local** builder scoped to a single method invocation or task; do not share a mutable builder across threads.

```java
static String makeMessage(String user, int count) {
    StringBuilder sb = new StringBuilder();
    sb.append(user).append(": ").append(count);
    return sb.toString();
}
```

In this example, each call creates its own builder. Even if multiple threads invoke `makeMessage` concurrently, they never mutate the same builder.

The `StringBuffer` API remains supported and provides synchronization on appropriate methods. However, do not default to `StringBuffer` in new code when a builder is used within a single thread; if state is shared across multiple threads, design synchronization for the **entire workflow** properly rather than relying on a single mutable class to solve all concurrency issues.

Another note: if a source object (such as a mutable `CharSequence`) is modified by another thread while the builder reads from it, synchronizing on the builder **is not enough** to guarantee consistent source content.

## 16. Building Text Is Not the Same as Escaping Data

Many security bugs appear when concatenating strings into **another language**:

- **SQL:** Do not concatenate user data into SQL statements. Use `PreparedStatement` with parameters.
- **HTML:** Escape user content according to the HTML context before placing it on a page.
- **JSON:** Use an appropriate JSON serializer rather than manually concatenating quotes and commas.
- **CSV:** Handle commas, newlines, and quotes according to CSV rules; `String.join` does not do this automatically.
- **URL:** Use URI encoding or builder APIs properly per component rather than concatenating raw input.

`StringBuilder` can be an efficient tool for constructing text, yet it **does not sanitize data**. Choosing the right specialized representation/escaping API matters far more than whether you join with `+` or `append`.

## 17. Common API Selection Mistakes

| Practice | Problem | Better approach |
| --- | --- | --- |
| Using `StringBuilder` for every `"A" + value + "B"` | Verbose, harder to read, not necessarily faster | Use `+` for short expressions |
| Using `result += part` thousands of times | Repeatedly creates new string values while accumulating | One `StringBuilder` for the whole process |
| Writing manual "add comma except last element" logic | Error-prone boundary conditions and extra code | `String.join`, `StringJoiner`, or `Collectors.joining` |
| Using `String.format` to join a few plain strings | Unnecessarily complex syntax | Use `+` |
| Calling `builder.toString()` in every iteration | Can create many intermediate string copies | Convert to `String` when the result is needed |
| Using `builder.length()` to count displayed characters | `length` counts UTF-16 units | Consider code points/graphemes per requirements |
| Sharing one builder across multiple threads | No thread-safety guarantees | Create local builders or design synchronization |
| Using `builder.equals(otherBuilder)` to compare text | `equals` still checks identity | Compare `String` values or use an appropriate content API |
| Putting `StringBuilder` in identifier keys | Mutable, lacks value equality | Finalize and use an immutable `String` |
| Treating `String.join` as a CSV/JSON serializer | Does not handle escaping or schema | Use a dedicated API |
| Allocating huge capacity for every request | Holds unnecessary memory | Reserve only when a reliable size estimate exists |
| Using `setLength(0)` to "wipe secrets" | Does not guarantee clearing the backing buffer | Apply an appropriate sensitive-data handling model |

## 18. A Quick Selection Workflow

When generating text in Java 27, ask yourself in order:

1. **Just joining two to a few values?** Use `+` if readable.
2. **Have a collection of elements and a delimiter?** Use `String.join`.
3. **Have a `Stream` processing pipeline?** Use `Collectors.joining`.
4. **Adding elements incrementally with delimiter and wrapper?** Use `StringJoiner`.
5. **Building many segments across loops or conditional branches?** Use `StringBuilder`.
6. **Need formatted numbers, dates, currencies, or aligned columns?** Use the formatter matching the data type.
7. **Only static multi-line text?** Use a text block.
8. **Output is SQL, HTML, JSON, CSV, or a URL?** Use a dedicated API for context and escaping.
9. **Output is huge or sent to a stream/file?** Consider writing incrementally to a `Writer`/`Appendable` to avoid holding everything in RAM.
10. **Is performance genuinely an issue?** Measure on your target workload and deployed JDK before optimizing details.

A concise rule to remember: **`String` represents a text value; `StringBuilder` accumulates text; `join`/`format` APIs express the structure and formatting of text**.

## 19. Java SE 27 Documentation

- [`java.lang.StringBuilder` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/StringBuilder.html): mutable builder, `append`, `insert`, `capacity`, `ensureCapacity`, `appendCodePoint`, multithreading and comparison considerations.
- [`java.lang.String` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/String.html): immutability, `join`, `formatted`, `format`, string conversion.
- [`java.util.StringJoiner` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/StringJoiner.html): delimiter, prefix/suffix, and empty value.
- [`java.util.stream.Collectors` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Collectors.html): `joining` overloads for streams.
- [`java.util.Formatter` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Formatter.html): formatting rules for numbers, strings, and locales.
- [`java.io.Writer` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Writer.html): writing character data to a destination instead of always building one complete string.
- [Java Language Specification 27 — §15.18.1, String Concatenation Operator `+`](https://docs.oracle.com/javase/specs/jls/se27/html/jls-15.html#jls-15.18.1): semantics of `+` for string concatenation.
- [JEP 280 — Indify String Concatenation](https://openjdk.org/jeps/280): background on modern string concatenation compilation; bytecode details should not become application assumptions.
