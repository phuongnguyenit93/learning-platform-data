# String.join and Joining Strings with a Delimiter (Java 8+)

`String.join` is a `static` method of `java.lang.String`, available since **Java 8** and still supported in modern Java. It takes a **delimiter** and multiple `CharSequence` elements, then creates a new `String`, placing the delimiter **between** elements in the order they are iterated. This seemingly small task directly relates to display formatting, data export, reporting, label generation, logical paths, and building strings from collections.

This lesson explains the two overloads of `String.join`, how empty lists, empty elements, and `null` are handled; how to combine it with `StringJoiner` and `Stream`/`Collectors.joining`; the difference between collection order and callback execution order; using delimiters when the data itself contains that delimiter; and how to avoid performance or security bugs when joining strings. The core content applies to **Java 8+**. APIs added after Java 8 are explicitly version-noted when mentioned; deprecated or legacy APIs are not used as preferred solutions.

## 1. The Problem: Joining Multiple Values into One String

Suppose we have three names:

~~~text
Java
Stream
API
~~~

To display them on one line separated by `" - "`:

~~~java
String result = String.join(" - ", "Java", "Stream", "API");
System.out.println(result);
// Java - Stream - API
~~~

The `" - "` delimiter is inserted **twice**, right between the three elements; there is no trailing or leading delimiter. For data in a `List`:

~~~java
List<String> languages = Arrays.asList("Java", "Kotlin", "Scala");
String result = String.join(", ", languages);
// Java, Kotlin, Scala
~~~

Both approaches use `String.join`, but Java selects a different **overload**. `String.join` is not ambiguous concatenation via `Object.toString()`: elements must be compatible with `CharSequence`, such as `String` or `StringBuilder`.

### Imports

`String` is in `java.lang`, so no separate import is required. For lists, streams, and joiners:

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.StringJoiner;
import java.util.stream.Collectors;
import java.util.stream.Stream;
~~~

## 2. Two `String.join` Overloads Since Java 8

API signatures:

~~~java
public static String join(
        CharSequence delimiter,
        CharSequence... elements)

public static String join(
        CharSequence delimiter,
        Iterable<? extends CharSequence> elements)
~~~

Both return a **new String**. They copy the content of the `CharSequence` values at the time of joining; the result does not become a live "view" that updates automatically when the collection or elements are mutated later.

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `delimiter` | Character sequence inserted **between** elements | Can be multiple characters long; `""` is valid |
| Varargs `elements` | Zero, one, or more `CharSequence` values passed directly or as an array | Accepts `String[]`, `CharSequence[]` |
| Iterable `elements` | An iterable group of elements: `List`, `Set`, etc. | Result order follows the order provided by the iterator |
| Return value | A `String` | Does not modify the source collection |
| `delimiter == null` | Invalid | `NullPointerException` |
| The `elements` array/Iterable itself `== null` | Invalid | `NullPointerException` |
| **An individual element** is `null` | Accepted | Appends the literal characters `"null"` |

### 2.1. The Varargs Overload

~~~java
String a = String.join("/", "2026", "11", "06");
// 2026/11/06

String b = String.join("", "J", "a", "v", "a");
// Java

String c = String.join("::", "alpha", "beta");
// alpha::beta
~~~

Varargs is convenient syntax for passing consecutive arguments. A `String[]` array can also be passed:

~~~java
String[] parts = {"home", "images", "avatar"};
String joined = String.join("/", parts);
// home/images/avatar
~~~

The delimiter does not have to be a single character. `" / "`, `" - "`, `"::"`, and `"\n"` can all be delimiters. `String.join` only **concatenates content**: it does not validate that components are valid paths, valid URLs, valid SQL, or syntactically correct CSV records.

### 2.2. The Iterable Overload

~~~java
List<String> fruits = Arrays.asList("apple", "orange", "grape");

String joined = String.join(", ", fruits);
// apple, orange, grape
~~~

`Iterable<? extends CharSequence>` allows use with `List<String>`, `List<StringBuilder>`, or other containers holding `CharSequence` elements. The result depends on the order traversed by the iterator.

Example with `LinkedHashSet`:

~~~java
Set<String> ordered = new LinkedHashSet<>(
        Arrays.asList("first", "second", "third"));

String label = String.join(">", ordered);
// first>second>third
~~~

`LinkedHashSet` preserves insertion order; `HashSet` **does not guarantee** a stable iteration order. If business logic requires a specific order, use a `List`, a set with an appropriate ordering contract, or sort before joining.

### 2.3. When `String.join` Cannot Accept the Input Type

`String.join(",", List<Integer>)` **does not compile** because `Integer` does not implement `CharSequence`. Convert each value to a string:

~~~java
List<Integer> ids = Arrays.asList(10, 20, 30);

String text = ids.stream()
        .map(String::valueOf)
        .collect(Collectors.joining(","));
// 10,20,30
~~~

For primitive integer arrays, use `IntStream.of(...).mapToObj(String::valueOf)` or an equivalent algorithm. Do not use raw types or unsafe casts to "convince" `String.join` to accept `Integer`.

## 3. Delimiter Rule: No Default Leading/Trailing Delimiters

For the elements `["a", "b", "c"]`:

| Delimiter | Call | Result |
| --- | --- | --- |
| `","` | `join(",", "a","b","c")` | `"a,b,c"` |
| `", "` | `join(", ", "a","b","c")` | `"a, b, c"` |
| `"|"` | `join("|", "a","b","c")` | `"a|b|c"` |
| `" / "` | `join(" / ", "a","b","c")` | `"a / b / c"` |
| `""` | `join("", "a","b","c")` | `"abc"` |
| `"\n"` | `join("\n", "a","b","c")` | Three lines of text |

`String.join` **does not add a delimiter at the start or end**. If both a prefix and suffix are needed, use `StringJoiner` or `Collectors.joining(delimiter, prefix, suffix)`:

~~~java
String wrapped = Stream.of("a", "b", "c")
        .collect(Collectors.joining(", ", "[", "]"));
// [a, b, c]
~~~

You do not need to manually append the delimiter in a loop and then trim the trailing character, especially when the delimiter is multi-character or the list is empty.

### Empty Delimiter vs. Empty Element

~~~java
String noSeparator = String.join("", "A", "B", "C");
// ABC

String emptyMiddle = String.join(",", "A", "", "C");
// A,,C

String twoEmpty = String.join(",", "", "");
// ","
~~~

In `emptyMiddle`, there are still **three elements**; the middle element is simply a zero-length string. `String.join` does not automatically drop empty elements.

## 4. Empty Lists, Empty Strings, and `null`

These three cases have different semantics and must be checked separately:

~~~java
String noElements = String.join(
        ";", Collections.<String>emptyList());
// "" (empty string).

String oneEmpty = String.join(",", "");
// "" (still one element).

String twoEmpty = String.join(",", "", "");
// "," (two elements, one delimiter).
~~~

Both having zero elements and having one `""` element return `""`. **The resulting string does not contain enough information to distinguish the two original cases.** This is why `String.join` should not be used for serialization if an exact round-trip is required without explicit encoding/escaping.

### 4.1. A null Element Becomes the Literal `"null"`

According to the current specification:

~~~java
String value = String.join("|", Arrays.asList("A", null, ""));
// "A|null|"
~~~

Note: this is the **four-character string `"null"`**, not a `null` preserved as typed data. If split back later, you cannot tell automatically whether `"null"` came from an original null value or the literal string `"null"`.

### 4.2. A null Delimiter or null Container Throws an Exception

~~~java
// WRONG: delimiter must not be null.
// String.join(null, "a", "b") -> NullPointerException.

// WRONG: the elements array itself is null.
// String.join(",", (CharSequence[]) null) -> NullPointerException.

// WRONG: the Iterable itself is null.
// String.join(",", (Iterable<String>) null) -> NullPointerException.
~~~

This is **different** from an element inside the array/Iterable being null. Do not write code assuming every null is automatically converted to the string `"null"`; only an **individual element** has that behavior.

### 4.3. Skipping null, Replacing null, or Rejecting null

If business logic wants to **skip null elements**:

~~~java
List<String> values = Arrays.asList("A", null, "B");

String text = values.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.joining("|"));
// A|B
~~~

Requires `import java.util.Objects;`. If you want an explicit placeholder:

~~~java
String text = values.stream()
        .map(s -> s == null ? "(missing)" : s)
        .collect(Collectors.joining("|"));
// A|(missing)|B
~~~

If null is invalid data, **validate and return an error** instead of silently converting it to `"null"` or skipping it. Choosing between "skip / null marker / error" must be based on the business contract, not an arbitrary choice.

## 5. `StringJoiner`: Incremental Adding with Prefix/Suffix

`java.util.StringJoiner` is a Java 8 class designed to build delimited strings through repeated `add` calls:

~~~java
StringJoiner joiner = new StringJoiner("; ", "[", "]");
joiner.add("java").add("stream").add("api");

String result = joiner.toString();
// [java; stream; api]
~~~

Constructor parameters:

~~~java
new StringJoiner(delimiter)
new StringJoiner(delimiter, prefix, suffix)
~~~

`delimiter` sits **between** elements; `prefix` appears before the first element, and `suffix` appears after the last element. The result is built when `toString()` is called, and you can continue calling `add` before the next conversion.

### 5.1. When No Elements Have Been Added Yet

~~~java
StringJoiner joiner = new StringJoiner(";", "[", "]");
String emptyDefault = joiner.toString();
// "[]"
~~~

With prefix/suffix, the **no elements added yet** state displays `prefix + suffix` by default. Without prefix and suffix, `new StringJoiner(";").toString()` returns `""`.

Use `setEmptyValue(...)` to change the display for the **nothing added yet** state:

~~~java
joiner.setEmptyValue("<none>");
String beforeAdd = joiner.toString();
// "<none>"

joiner.add("java");
String afterAdd = joiner.toString();
// "[java]"
~~~

`setEmptyValue` does not mean "empty elements will be replaced by this string." Calling `add("")` even once makes the joiner **no longer empty by state**, even though the added content has length 0.

### 5.2. `StringJoiner.add(null)`

`add(null)` adds the literal `"null"`, matching the per-element rule of `String.join`:

~~~java
StringJoiner j = new StringJoiner("|");
j.add("A").add(null).add("B");
// "A|null|B"
~~~

Before relying on this behavior, decide whether your data needs to keep null, skip null, or reject null. The Joiner itself does not retain metadata about typed nulls.

### 5.3. `merge` Two Joiners

~~~java
StringJoiner left = new StringJoiner(",");
StringJoiner right = new StringJoiner(",");

left.add("a");
right.add("b").add("c");
left.merge(right);
// left.toString() = "a,b,c".
~~~

`merge(other)` brings the content of `other` into the receiver **without carrying over the prefix/suffix of `other`**. If `other` is empty by state, merge has no effect. With **different delimiters**, the joined content of `other` is treated as **one new element** of the receiver; do not assume merge always flattens all elements independently regardless of delimiter.

`StringJoiner` is a mutable builder; it is **not thread-safe**. Do not let multiple threads concurrently call `add` on the same instance without proper synchronization. Use one joiner per thread or use `Collectors.joining` so the stream framework manages intermediate containers according to its contract.

### 5.4. `length()`

`StringJoiner.length()` returns the length of the **current string representation**, equivalent to the length of `toString()`, including prefix/suffix and emptyValue. This is the count of **UTF-16 code units**, not necessarily the number of Unicode characters visible to the user (grapheme clusters). Do not use `length()` directly to count displayed characters or pixel width.

## 6. `Collectors.joining` for Stream Pipelines

When you need `filter`, `map`, `sorted`, or dataset processing before joining, `Collectors.joining` is the natural tool:

~~~java
List<String> names = Arrays.asList("java", "stream", "api");

String output = names.stream()
        .filter(s -> !s.equals("stream"))
        .map(String::toUpperCase)
        .collect(Collectors.joining(" | "));
// JAVA | API
~~~

Main overloads of `Collectors`, all available since Java 8:

| API | How It Joins | Example |
| --- | --- | --- |
| `Collectors.joining()` | No delimiter | `"J", "a", "v", "a"` → `"Java"` |
| `Collectors.joining(delimiter)` | Delimiter between elements | `"a", "b"` → `"a,b"` if delimiter is comma |
| `Collectors.joining(delimiter,prefix,suffix)` | With surrounding wrappers | `"a", "b"` → `"[a,b]"` with comma, `[`, `]` |

Examples:

~~~java
String compact = Stream.of("J", "a", "v", "a")
        .collect(Collectors.joining());
// Java

String bracketed = Stream.of("java", "stream")
        .map(String::toUpperCase)
        .collect(Collectors.joining(" | ", "{", "}"));
// {JAVA | STREAM}
~~~

`Collectors.joining` uses `CharSequence`; if a stream emits `Integer` or domain objects, convert them to `String` in `map`—**do not cast the collector to accept the wrong data type**.

### 6.1. Joining Numbers and Non-String Values

~~~java
String numbers = IntStream.of(10, 20, 30)
        .mapToObj(String::valueOf)
        .collect(Collectors.joining(","));
// 10,20,30
~~~

This is a valid pipeline with `IntStream` and `Collectors` in Java 8. If elements are `BigDecimal`, dates/times, or enums, convert them to text representations according to application policy (e.g., an appropriate formatter and locale/zone) before joining. Do not assume `String.valueOf` is always the right format for customer-facing data export.

### 6.2. `String.join` or `Collectors.joining`?

Choose based on the data source and goal:

- Already have a `String[]` or `List<String>`, and only need to join: **`String.join(delimiter, elements)`** is concise.
- Already processing a `Stream` through `filter`/`map`/`sorted`: **`collect(Collectors.joining(delimiter))`**.
- Need to add incrementally in conditional loops, with prefix/suffix or custom empty result: **`StringJoiner`**.
- Need to build a more complex format than just joining a list (conditional branches, multi-layer escaping, logical tokens): you may choose `StringBuilder` or a dedicated serializer/parser.

Do not assume one approach always has the best performance; benchmark with real data when performance matters.

### 6.3. `Collectors.joining` and Empty Sources

~~~java
String a = Stream.<String>empty()
        .collect(Collectors.joining(","));
// "".

String b = Stream.<String>empty()
        .collect(Collectors.joining(",", "[", "]"));
// "[]".
~~~

When there are no elements, the collector with prefix/suffix returns `prefix + suffix` by default. This matches the behavior of `StringJoiner` with no elements added. If you want a custom emptyValue like `"<none>"`, use `StringJoiner.setEmptyValue` or check the result based on the input as needed; `Collectors.joining` has no separate emptyValue parameter.

## 7. Element Order and Parallel Streams

`String.join` with an `Iterable` relies on **iterator order**. Therefore:

~~~java
List<String> sequence = Arrays.asList("first", "second", "third");
String result = String.join(" > ", sequence);
// first > second > third
~~~

With `HashSet`, **order is not guaranteed**:

~~~java
Set<String> values = new HashSet<>(
        Arrays.asList("first", "second", "third"));

String unstableDisplay = String.join(" > ", values);
// Order depends on HashSet's iterator.
~~~

If a stable order is needed:

~~~java
String sorted = values.stream().sorted()
        .collect(Collectors.joining(" > "));
~~~

Or use `LinkedHashSet` if the requirement is to preserve **insertion order**, or `TreeSet` if the requirement is **comparison order**. Do not rely on a single run of `HashSet.toString()` as a guaranteed ordering contract.

### 7.1. Does Parallel Execution Change the Joining Order?

With an **ordered stream** from a `List`:

~~~java
List<String> source = Arrays.asList("a", "b", "c");

String result = source.parallelStream()
        .collect(Collectors.joining(","));
// a,b,c
~~~

`Collectors.joining` preserves **encounter order** when the pipeline has an ordering constraint. In a parallel stream, processing tasks may run interleaved across multiple threads, yet the collector can still combine results in the source's encounter order. **Callback execution order != result element order.**

If `unordered()` is called or the source inherently has no encounter order, joining has no contract to preserve source order. Do not use `parallel().forEach(builder::append)` on a shared `StringBuilder`: that is a non-thread-safe mutable side effect with no guaranteed order.

### 7.2. Do Not Add `parallel()` Just Because There Are Many Lines

Joining many strings requires allocating memory for the final result. Parallel streams incur partitioning, combiner, and synchronization overhead; for small datasets or light pre-join processing, sequential is usually simpler. Run a representative benchmark if actually evaluating optimization—do not assume "parallel equals fast."

## 8. String Joining vs. Reversible Serialization

A plain join **does not escape delimiters** present in the data. For example:

~~~java
List<String> source = Arrays.asList("A,B", "C");
String text = String.join(",", source);
// A,B,C
~~~

If split by comma, we cannot tell whether the original source had 2 elements `["A,B", "C"]` or 3 elements `["A", "B", "C"]`. Adding `null` and `""` strings further destroys round-trip capability.

### 8.1. Do Not Use `String.join` Directly for CSV Export

CSV has specific rules for commas, double quotes, and newlines inside a field. For example:

~~~java
List<String> fields = Arrays.asList(
        "Alice, Jr.", "He said \"OK\"", "line\nbreak");

String raw = String.join(",", fields);
// Not safe CSV for all fields.
~~~

A **minimal** CSV-style escaping helper for commas and double quotes:

~~~java
static String csvField(String value) {
    if (value == null) return "";
    boolean quote = value.indexOf(',') >= 0
            || value.indexOf('"') >= 0
            || value.indexOf('\n') >= 0
            || value.indexOf('\r') >= 0;
    return quote ? "\"" + value.replace("\"", "\"\"") + "\"" : value;
}
~~~

When called:

~~~java
String csv = fields.stream()
        .map(MyClass::csvField)
        .collect(Collectors.joining(","));
~~~

`MyClass::csvField` is **illustrative**: replace `MyClass` with your own class name defining that method, or use the complete program below. When a field contains a delimiter, double quote, or line break, the field must be **quoted** and internal double quotes doubled. In practice, use a trusted CSV library that handles headers, record separators, charsets, null rules, schemas, and spreadsheet formula injection prevention per security requirements; a hand-written example only demonstrates the basic principle, **not a full CSV library**.

### 8.2. Do Not Build SQL from Data via String Joining

~~~java
// Unsafe: do not use String.join to embed user-supplied values.
String inClause = String.join(",", userSuppliedIds);
~~~

Even if the delimiter is right, SQL injection and escaping/type issues remain. Use **prepared statements** with bound parameters, or list/parameter facilities supported by your database driver or ORM. `String.join` is appropriate for joining **system-validated placeholders or tokens**, not for replacing SQL parameterization.

### 8.3. Do Not Use It to Escape URLs, JSON, or Shell Commands

The delimiter in `String.join` is unaware of URL, JSON, HTML, CSV, or shell syntax. For example, joining path segments with `"/"` **does not URL-encode**, does not normalize separators, and does not prevent path traversal. For URLs, use proper URI/URL encoding APIs; for JSON, use a serializer; for the filesystem, use `Path.resolve(...)`; for shell execution, pass an argument array through a process API rather than manually constructing a command string.

## 9. `String.join` and `String.split` Are Not General Inverses

Even for data without the delimiter, `String.split(regex)` uses a **regular expression**, not a literal delimiter like `join`:

~~~java
String joined = String.join("|", "A", "B", "C");
// A|B|C.

// Must escape the regex metacharacter "|":
String[] parts = joined.split("\\|");
// ["A", "B", "C"].
~~~

If you call `joined.split("|")`, `|` is interpreted as **regex alternation**, not the literal `|` character. Use `Pattern.quote(delimiter)` when the delimiter is a dynamic literal string:

~~~java
String[] parts = joined.split(Pattern.quote("|"), -1);
~~~

This snippet requires `import java.util.regex.Pattern;`. Passing `limit = -1` preserves **trailing empty fields**, because default `split(regex)` can discard trailing empty elements. However, even with `Pattern.quote` and `-1`, data containing delimiters **inside elements** or nulls still cannot round-trip accurately without a dedicated escaping/format mechanism.

Example:

~~~java
String s = String.join(",", "A", "", "B");
// A,,B — has an empty field in the middle.

String endEmpty = String.join(",", "A", "");
// A, — trailing empty field.

String[] a = endEmpty.split(",", -1);
// ["A", ""].
~~~

Do not confuse `split` with a CSV parser: regex split does not understand double quotes protecting commas in CSV.

## 10. Comparison with `StringBuilder` and `+` Concatenation in Loops

Before `String.join`, people often used a loop:

~~~java
StringBuilder builder = new StringBuilder();

for (String part : parts) {
    if (builder.length() > 0) {
        builder.append(", ");
    }
    builder.append(part);
}

String output = builder.toString();
~~~

**This approach has a subtle bug:** if the first element is `""`, `builder.length() == 0` stays true on the next element, causing a missing delimiter. You need a separate `first` flag:

~~~java
StringBuilder builder = new StringBuilder();
boolean first = true;

for (String part : parts) {
    if (!first) builder.append(", ");
    builder.append(part);
    first = false;
}
~~~

Although valid, when simply joining data with a delimiter, `String.join(", ", parts)` is clearer and less error-prone. `StringBuilder` fits when there are multiple conditional branches, heterogeneous values, complex escaping, or when building a large text structure under fine control.

### Avoid `result += element` in Large Loops

~~~java
String result = "";
for (String part : parts) {
    result += part; // Can allocate intermediate strings repeatedly.
}
~~~

Because `String` is immutable, cumulative `+` concatenation can create many intermediate strings and incur high cost as data grows. The compiler/JVM performs optimizations, but do not assume this is suitable for a large list. `String.join`/`StringJoiner`/`StringBuilder` usually express intent more clearly.

No API automatically solves oversized output: the final result is still a single `String` that must fit in memory. If writing millions of elements to a file or network, consider **streaming writes** using `Writer`/`BufferedWriter` instead of building a giant String in RAM.

## 11. Performance, Memory, and Unicode Length

Conceptually, a join must traverse all elements and copy the required characters into the output. Cost depends on total element length, number of delimiters, and element count. For small data, prioritize **correct and readable** APIs; for large data, measure with an appropriate benchmark.

### 11.1. `String.join` Does Not Automatically Cap Output Size

If you join a huge number of values into a single string, the output can become very large. Even when input comes from a stream, `collect(joining(...))` still has to construct one final `String` containing the entire result. If size limits are needed, enforce a policy checking element count/total length before joining or switch to streaming writes.

### 11.2. Unicode Does Not Mean Every Glyph Has Length 1

~~~java
String emoji = "😀";
int codeUnits = emoji.length();
// In UTF-16, an emoji outside the BMP typically takes 2 code units.
~~~

`StringJoiner.length()` and `String.length()` measure **UTF-16 code units**, not the number of graphemes or visual display width. For multilingual display labels, do not use code unit counts to infer visible character counts. In `String.join`, the delimiter is also a Unicode `CharSequence`, not restricted to ASCII.

### 11.3. Processing Order and Mutable Data

`String.join` creates a new result from the data it reads. Do not mutate a `List` while another thread is iterating over it during a join; behavior can become unstable or throw an exception depending on the collection. If consistent output is required, use an immutable/snapshot input or synchronize by design.

## 12. Complete Java Program — From Varargs to CSV Escaping

Create the file **`StringJoinLessonDemo.java`**. All Java APIs in the example have existed since Java 8. The program uses fixed data so output lines are independent of machine date/time and locale. The code was compiled with JDK 17 using `--release 17` and includes **13 checks**; it prints `all checks passed` only if every condition succeeds.

~~~java
import java.util.*;
import java.util.stream.*;

public final class StringJoinLessonDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static String csvField(String value) {
        if (value == null) return "";
        boolean quote = value.indexOf(',') >= 0
                || value.indexOf('"') >= 0
                || value.indexOf('\n') >= 0
                || value.indexOf('\r') >= 0;
        return quote ? "\"" + value.replace("\"", "\"\"") + "\"" : value;
    }

    public static void main(String[] args) {
        String varargs = String.join(" - ", "Java", "Stream", "API");
        List<String> fruit = Arrays.asList("táo", "cam", "nho");
        String iterable = String.join(", ", fruit);
        String empty = String.join(";", Collections.<String>emptyList());
        String withNull = String.join("|", Arrays.asList("A", null, ""));
        String filtered = fruit.stream().filter(s -> !s.equals("cam"))
                .collect(Collectors.joining(" / "));

        System.out.println("varargs: " + varargs);
        System.out.println("iterable: " + iterable);
        System.out.println("empty: <" + empty + ">");
        System.out.println("null and empty: <" + withNull + ">");
        System.out.println("filtered: " + filtered);
        System.out.println("no delimiter: " + String.join("", "A", "B", "C"));

        StringJoiner joiner = new StringJoiner("; ", "[", "]");
        System.out.println("joiner empty default: " + joiner);
        joiner.setEmptyValue("<none>");
        System.out.println("joiner empty custom: " + joiner);
        joiner.add("java").add(null);
        System.out.println("joiner populated: " + joiner);
        System.out.println("joiner length: " + joiner.length());

        StringJoiner left = new StringJoiner(",");
        StringJoiner right = new StringJoiner(",");
        left.add("a");
        right.add("b").add("c");
        left.merge(right);
        System.out.println("merged: " + left);

        String bracketed = Stream.of("java", "stream")
                .map(String::toUpperCase)
                .collect(Collectors.joining(" | ", "{", "}"));
        String joinedInts = IntStream.of(10, 20, 30)
                .mapToObj(String::valueOf)
                .collect(Collectors.joining(","));
        System.out.println("collector: " + bracketed);
        System.out.println("numbers: " + joinedInts);
        String compact = Stream.of("J", "a", "v", "a")
                .collect(Collectors.joining());
        System.out.println("joining without delimiter: " + compact);

        LinkedHashSet<String> ordered = new LinkedHashSet<>(
                Arrays.asList("first", "second", "third"));
        System.out.println("linked set: " + String.join(">", ordered));

        List<String> fields = Arrays.asList("Alice, Jr.", "He said \"OK\"", "line\nbreak");
        String unsafeCsv = String.join(",", fields);
        String safeCsv = fields.stream().map(StringJoinLessonDemo::csvField)
                .collect(Collectors.joining(","));
        System.out.println("raw CSV line breaks: " + unsafeCsv.contains("\n"));
        System.out.println("escaped CSV: " + safeCsv.replace("\n", "\\n"));

        boolean nullDelimiterRejected = false;
        try {
            String.join(null, "a", "b");
        } catch (NullPointerException ex) {
            nullDelimiterRejected = true;
        }
        System.out.println("null delimiter rejected: " + nullDelimiterRejected);

        check(varargs.equals("Java - Stream - API"), "varargs");
        check(iterable.equals("táo, cam, nho"), "iterable");
        check(empty.isEmpty(), "empty iterable");
        check(withNull.equals("A|null|"), "null element");
        check(filtered.equals("táo / nho"), "collector filter");
        check(joiner.toString().equals("[java; null]"), "StringJoiner");
        check(joiner.length() == "[java; null]".length(), "length");
        check(left.toString().equals("a,b,c"), "merge");
        check(bracketed.equals("{JAVA | STREAM}"), "collector with wrappers");
        check(joinedInts.equals("10,20,30"), "nonstring mapping");
        check(compact.equals("Java"), "joining no delimiter");
        check(safeCsv.equals("\"Alice, Jr.\",\"He said \"\"OK\"\"\",\"line\nbreak\""),
                "CSV quoting");
        check(nullDelimiterRejected, "null delimiter");
        System.out.println("all checks passed");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 StringJoinLessonDemo.java
java StringJoinLessonDemo
~~~

**Verified full stdout:**

~~~text
varargs: Java - Stream - API
iterable: táo, cam, nho
empty: <>
null and empty: <A|null|>
filtered: táo / nho
no delimiter: ABC
joiner empty default: []
joiner empty custom: <none>
joiner populated: [java; null]
joiner length: 12
merged: a,b,c
collector: {JAVA | STREAM}
numbers: 10,20,30
joining without delimiter: Java
linked set: first>second>third
raw CSV line breaks: true
escaped CSV: "Alice, Jr.","He said ""OK""","line\nbreak"
null delimiter rejected: true
all checks passed
~~~

### Output Explanation

1. `varargs` and `iterable` are two different overloads, both preserving source element order.
2. `empty: <>` shows that an empty `Iterable` joins to an empty String; `< >` is just a printing marker to distinguish an empty String.
3. `null and empty: <A|null|>` illustrates that a null element becomes the literal `"null"`, and the trailing `""` element still produces a `|` before it.
4. `filtered` shows a pipeline using `filter` then `Collectors.joining`, without creating an intermediate List.
5. `joiner empty default` is `[]`, but after `setEmptyValue("<none>")` while nothing is added, the value is `<none>`; after `add`, prefix/suffix resume working normally.
6. `joiner populated` keeps `"; "` between elements; `length()` measures the displayed string length, here 12 UTF-16 code units.
7. `merged` combines two delimiter-compatible joiners to produce `a,b,c`, adding no extra prefix/suffix.
8. `collector` composes cleanly with filter/map; `numbers` converts int data to String before joining; `joining without delimiter` joins continuously into `Java`.
9. `LinkedHashSet` preserves insertion order; do not assume the same behavior for `HashSet`, which has no guaranteed order.
10. Raw CSV data contains a newline inside a field, so direct joining is insufficient. The escaped version doubles `"` and wraps needed fields in `"..."`. To print stdout on **one line**, the program replaces newline with the literal `\n` when printing.
11. `null delimiter rejected` confirms that a null delimiter throws `NullPointerException`.
12. `all checks passed` is printed after **13 checks**; the null, empty collection, prefix/suffix, merge, Unicode, numbers, and escaping examples have all been tested.

This is a learning example, not a general-purpose CSV import/export tool. In data or security-sensitive applications, choose a serializer/CSV library with appropriate encoding, line ending, quoting, escaping, and formula injection policies.

## 13. Applied Examples: Names, Permission Lists, and Report Labels

### 13.1. Displaying Team Names

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");

String label = String.join(", ", names);
// An, Bình, Chi
~~~

If a name contains a comma, the resulting string is only a **display label**, not safe enough to recover the original list of names via `split(",")`. Keep typed lists in the data layer; do not treat display labels as a storage schema.

### 13.2. Permission List in Stable Order

~~~java
Set<String> permissions = new HashSet<>(
        Arrays.asList("READ", "WRITE", "EXPORT"));

String display = permissions.stream()
        .sorted()
        .collect(Collectors.joining(" | "));
// EXPORT | READ | WRITE
~~~

Sorting is a deliberate decision for stable output; do not rely on the unspecified iterator of `HashSet`. If product-defined permission ordering differs from alphabetical order, use an explicit comparator instead of default `sorted()`.

### 13.3. Joining Notification Lines

~~~java
List<String> lines = Arrays.asList(
        "Processing completed",
        "Saved: 3 records",
        "Errors: 0");

String message = String.join(System.lineSeparator(), lines);
~~~

`System.lineSeparator()` may be `\r\n` or `\n` depending on the environment. It makes sense when generating text for the current system, **but is inappropriate if a protocol or file requires a fixed line ending**. For standardized formats, pass an explicit delimiter such as `"\n"`.

### 13.4. Creating a Bracketed Representation

~~~java
String label = Stream.of("A", "B", "C")
        .collect(Collectors.joining(";", "<", ">"));
// <A;B;C>
~~~

When there are no elements, the result is `<>`, **not** `""`. If the application wants `"<empty>"` instead, use `StringJoiner.setEmptyValue("<empty>")`, or decide before joining.

## 14. Common Mistakes and Fixes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Manually appending delimiter on every iteration | Extra trailing or leading delimiter | Use `String.join` |
| Removing trailing delimiter with `substring` | Breaks on empty lists or multi-char delimiters | `StringJoiner`/`String.join` |
| Checking `StringBuilder.length()>0` to detect prior elements | Fails if the previous element was `""` | `first` flag or `StringJoiner` |
| Assuming `String.join` skips empty elements | `"A", "", "B"` becomes `"A,,B"` | Explicit `filter` if desired |
| Assuming `String.join` skips null | Null elements become literal `"null"` | `filter(Objects::nonNull)` or map/validate |
| Assuming passing a null container also becomes `"null"` | `NullPointerException` | Validate container and delimiter first |
| Passing `List<Integer>` directly | Does not satisfy `Iterable<? extends CharSequence>` | `map(String::valueOf)` then `Collectors.joining` |
| Using `HashSet` and expecting consistent output order | No guaranteed encounter order | `List`, `LinkedHashSet`, `TreeSet`, or sort |
| Using `parallel().forEach(sharedBuilder::append)` | Race condition and undefined order | Use a Collector with contract / ordered collection |
| Assuming `setEmptyValue` applies to a `""` element | No, the joiner already has an element | Distinguish never-added vs. added empty |
| Assuming `merge` always flattens even with different delimiters | `other` may be added as one text element | Check the `merge` contract |
| Using `String.join` directly for CSV with commas in fields | Breaks record structure | CSV serializer/escaping |
| Joining SQL from user-supplied data | SQL injection risk | Prepared statements and bind parameters |
| Joining paths with `"/"` across all OSes | Ignores filesystem/path rules | `Path.resolve` |
| Joining URL segments without encoding | Malformed URI or injection | Context-appropriate URI/URL encoding |
| Assuming `String.split` always inverts `String.join` | Data with delimiters, null, or empty loses info | Use a round-trip format/escaping |
| Using `split("|")` to split on literal `|` | `|` is a regex metacharacter | `Pattern.quote("|")` |
| Forgetting `split(...,-1)` when trailing empty fields matter | Trailing empty data is dropped | Pass `limit=-1` |
| Using `+=` in very large loops | Can allocate many intermediate strings | `StringBuilder`/`StringJoiner` |
| Joining millions of elements into one String | RAM pressure and String limits | Stream writes where appropriate |
| Using `String.length()` as visible glyph count | UTF-16 length differs from grapheme count | Pick the Unicode API matching the requirement |
| Using `String.join` to automatically serialize objects | Does not handle schema, quoting, escaping | Choose the right serializer |

## 15. Exercises with Answers

### Exercise 1 — Create a String from Varargs

Join `"a"`, `"b"`, `"c"` with `" - "`.

**Answer:**

~~~java
String result = String.join(" - ", "a", "b", "c");
// a - b - c
~~~

### Exercise 2 — Join a List

A `List<String>` contains `"Hà"`, `"Mai"`, `"Nam"`. Join with `", "`.

**Answer:**

~~~java
String result = String.join(", ", Arrays.asList("Hà", "Mai", "Nam"));
// Hà, Mai, Nam
~~~

### Exercise 3 — Empty Array/List

What does `String.join(";", Collections.<String>emptyList())` return?

**Answer:** `""`, an empty string. With no elements, there is no delimiter. If using a collector with prefix/suffix, empty output differs: `Collectors.joining(",", "[", "]")` returns `"[]"` for an empty stream.

### Exercise 4 — Null Element

Does `String.join("|", Arrays.asList("A", null, "B"))` throw an error?

**Answer:** No. A null element becomes the literal `"null"`, yielding `"A|null|B"`. However, a null delimiter or **the Iterable itself** being null throws `NullPointerException`.

### Exercise 5 — Skip Null Before Joining

From `["A", null, "B"]`, get `A|B`.

**Answer:**

~~~java
String result = values.stream()
        .filter(Objects::nonNull)
        .collect(Collectors.joining("|"));
// A|B.
~~~

`values` is the List from the prompt and requires `import java.util.Objects;`. If null should be displayed as "no data" rather than skipped, replace it with a deliberate placeholder.

### Exercise 6 — Join Numbers

From `[10,20,30]`, get `"10,20,30"`.

**Answer:**

~~~java
String result = IntStream.of(10, 20, 30)
        .mapToObj(String::valueOf)
        .collect(Collectors.joining(","));
~~~

Do not pass `List<Integer>` directly to `String.join`.

### Exercise 7 — Surrounding Wrappers

Join `"x"` and `"y"` with a comma so the output is `"[x,y]"`.

**Answer:**

~~~java
String result = Stream.of("x", "y")
        .collect(Collectors.joining(",", "[", "]"));
~~~

Or create `new StringJoiner(",", "[", "]")` and call `add("x").add("y")`.

### Exercise 8 — StringJoiner Empty Value

Create `StringJoiner(";", "[", "]")`, call `setEmptyValue("<none>")`, then `add("")`. Is `toString()` `"<none>"` or `"[]"`?

**Answer:** `"[]"` because **one `add` occurred**; `emptyValue` applies only when no elements have been added. The added element is a zero-length string, yet the joiner is no longer in the empty state.

### Exercise 9 — HashSet Ordering

A `HashSet<String>` holds `READ`, `WRITE`, `EXPORT`. How do you get alphabetical output?

**Answer:**

~~~java
String sorted = permissions.stream()
        .sorted()
        .collect(Collectors.joining(" | "));
// EXPORT | READ | WRITE
~~~

`permissions` is the Set from the prompt. Do not rely on `HashSet` iteration order.

### Exercise 10 — Splitting Data That Contains the Delimiter

Source is `["A,B", "C"]`. Joined with comma into `"A,B,C"`. Can it be reversed using `split(",")`?

**Answer:** No, because the comma inside `"A,B"` is confused with the delimiter. A round-trip requires a format with quoting/escaping and a matching parser.

### Exercise 11 — Split Literal Pipe

`String.join("|", "A", "B")` produces `"A|B"`. How do you split strictly on the literal `|` using regex?

**Answer:**

~~~java
String[] tokens = "A|B".split(Pattern.quote("|"), -1);
~~~

Requires `java.util.regex.Pattern`. `split("|")` is wrong because `|` is a regex metacharacter.

### Exercise 12 — CSV with Commas and Quotes

A field is `He said "OK"`. Does `String.join(",", fields)` escape it automatically?

**Answer:** No. CSV fields must be quoted when needed, and internal double quotes must be doubled. Use a CSV library in production; `String.join` only places delimiters and does not implement CSV grammar.

### Exercise 13 — The StringBuilder Issue

Why can using `builder.length() > 0` to decide whether to append a delimiter fail?

**Answer:** If the first element is an empty string, after appending it the builder still has length 0. The second element gets appended without a delimiter. Use a `first` boolean or `StringJoiner`.

### Exercise 14 — Parallel Joining

Does `List.of("a", "b", "c").parallelStream().collect(Collectors.joining(","))` guarantee output order?

**Answer:** For an **ordered stream** from a List, joining preserves encounter order, resulting in `"a,b,c"`. However, `List.of` was introduced in **Java 9** and does not exist in Java 8; if the project targets Java 8, replace it with `Arrays.asList("a", "b", "c")`. This illustrates the need to distinguish **the API version creating the input** from **the joining contract**.

## 16. Pre-Use Checklist

- [ ] Is the input a `CharSequence` array/Iterable or a Stream needing processing?
- [ ] Have you chosen the right tool among `String.join`, `StringJoiner`, or `Collectors.joining`?
- [ ] Is `delimiter` clearly defined (can be multi-character or empty string)?
- [ ] Have you decided how to handle empty collections and `""` elements?
- [ ] Have you decided separately how to handle null elements: keep literal `"null"`, skip, placeholder, or reject?
- [ ] Have you ensured the delimiter and the elements container itself are non-null?
- [ ] For non-String elements, have you formatted/mapped them to String per domain rules?
- [ ] If order matters, does the source have an appropriate encounter order/iterator order?
- [ ] For `HashSet`, have you sorted or used an ordered collection if needed?
- [ ] Have you avoided `parallel().forEach` mutating a shared `StringBuilder`?
- [ ] When using `StringJoiner.setEmptyValue`, have you distinguished never-added state from an empty element?
- [ ] If prefix/suffix are needed, are you using `StringJoiner`/`Collectors.joining` instead of manually trimming delimiters?
- [ ] Can the data contain delimiters, quotes, or newlines? If so, are you using a proper serializer/escaping?
- [ ] Are you avoiding plain joining to build SQL, URLs, JSON, or commands from untrusted data?
- [ ] If round-trip is needed, have you designed encoding/parsing instead of assuming `split` is the inverse?
- [ ] If using `split`, did you account for regex syntax, `Pattern.quote`, and trailing empty fields?
- [ ] For very large lists, have you evaluated the cost of materializing the whole String?
- [ ] Have you distinguished Java 8 `String.join`/`Collectors.joining` from newer APIs like `List.of` (Java 9+) and `Stream.toList` (Java 16+)?
- [ ] Have examples, stdout, Unicode data, and null behaviors been tested?

**Remember:** `String.join(delimiter, elements)` joins `CharSequence` elements and inserts the delimiter only **between** elements; `StringJoiner` supports incremental adding along with prefix/suffix/emptyValue; `Collectors.joining` fits `Stream` pipelines. These tools **do not validate, escape, or serialize complex data**. To avoid bugs, clarify source ordering, null, empty, charset/format, and output bounds.

### Official Supported API Documentation

- [`String.join` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html): varargs/Iterable overloads, `NullPointerException` for null delimiter/collection, and literal `"null"` for null elements.
- [`StringJoiner` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/StringJoiner.html): prefix/suffix, `add`, `merge`, `setEmptyValue`, and `length`.
- [`Collectors` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Collectors.html): three forms of `joining`, stream reduction, and result ordering.
- [`Stream` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html): `filter`, `map`, `collect`, ordered/parallel processing.
- [`Pattern` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html): `quote` to treat a delimiter as a regex literal.
