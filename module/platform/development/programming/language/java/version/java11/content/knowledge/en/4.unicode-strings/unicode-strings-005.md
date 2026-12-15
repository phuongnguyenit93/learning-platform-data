# String.lines() and Lazy Line Parsing in Java 11

## 1. When to use String.lines()?

Starting in **Java 11**, `java.lang.String` provides the method:

```java
public Stream<String> lines()
```

This method returns a `Stream<String>` containing the lines of text in the exact order they appear in the string. Each element is **the content of a line, excluding line-ending characters**. The source data is a `String` object already existing in memory.

Example:

```java
import java.util.stream.Stream;

String text = "Java 11\nString.lines()\nStream API";
Stream<String> lines = text.lines();
lines.forEach(System.out::println);
```

Output:

```text
Java 11
String.lines()
Stream API
```

The main benefit is the ability to combine it with the Stream API to **iterate, filter, transform, and parse line by line on demand**. For operations that only need the first few lines or look for a line matching a condition, a sequential pipeline can often stop early without allocating an array of all lines upfront.

A distinction to make from the start:

- **Lazy when splitting and supplying line elements**: `lines()` does not need to build the entire list of lines before the pipeline consumes them.
- **Not lazy when loading the source string**: the `String` object is already in memory before `lines()` is called. If you just called `Files.readString(...)` to read an entire file, `String.lines()` does not make that file read streaming.
- `lines()` does not trim leading/trailing whitespace on lines, does not drop empty lines, and does not automatically parse content into numbers or objects. That is the job of `map`, `filter`, or a separate parser.

## 2. Rules for recognizing a line

According to the contract of `String.lines()`, there are exactly three recognized forms of **line terminators**:

| Java notation | Unicode character | Meaning |
| --- | --- | --- |
| `\n` | U+000A | LF (line feed) |
| `\r` | U+000D | CR (carriage return) |
| `\r\n` | U+000D then U+000A | CRLF, treated as **one** line terminator |

A line is defined as: (1) zero or more characters followed by a line terminator; or (2) one or more characters at the end of the string without requiring a line terminator. Line terminators **are not part of the line's `String` value**.

### Edge cases to remember

The following table shows **input strings as Java string literals** and the resulting sequence of lines (quotes in the table only serve to make empty lines visible and are not part of the data):

| Input | Returned lines | Line count |
| --- | --- | ---: |
| `""` | no elements | 0 |
| `"abc"` | `["abc"]` | 1 |
| `"abc\n"` | `["abc"]` | 1 |
| `"\n"` | `[""]` | 1 |
| `"abc\n\n"` | `["abc", ""]` | 2 |
| `"a\n\nb"` | `["a", "", "b"]` | 3 |
| `"a\r\nb\rc\nd"` | `["a", "b", "c", "d"]` | 4 |
| `"   "` | `["   "]` | 1 |

There are two rules that are easy to confuse:

1. **An empty string has 0 lines**. However, a standalone `\n` produces **1 empty line** because it terminates a line of 0 characters.
2. **No extra empty line is created after a trailing line terminator at the end of the string**. Thus `"abc\n"` has 1 line and `"abc\n\n"` has 2 lines; the empty line in the second example is the line *between two terminators*.

A string with consecutive newline characters can contain multiple meaningful empty lines. If you need to distinguish an empty list from a list containing an `""` element, check `count()` as well or wrap each line in delimiters when printing; `List.toString()` on a list containing empty strings is easy to misread.

### Not synonymous with all Unicode line separators

`String.lines()` treats only **LF, CR, and CRLF** as line terminators. Other characters that sometimes break lines when rendered, such as **U+0085 (NEL), U+2028 (LINE SEPARATOR), U+2029 (PARAGRAPH SEPARATOR)**, do not cause `lines()` to split lines.

```java
String text = "A\u2028B";
System.out.println(text.lines().count()); // 1
```

Even though the string contains the Unicode line separator U+2028, `lines()` still treats the whole string as one line. This **does not mean `String` lacks Unicode support**: Unicode characters in the content are preserved; only the line-boundary rule is restricted as shown above.

If a data format genuinely uses multiple Unicode line breaks, choose an appropriate splitter (such as the `\R` regex in `java.util.regex.Pattern`) and test trailing empty-line rules separately. `String.lines()` and `split("\\R")` are **not completely equivalent** in recognized boundaries or how empty lines are represented.

## 3. How does “laziness” work?

The Stream API distinguishes **intermediate operations** from **terminal operations**.

- `map`, `filter`, `skip`, and `limit` build the pipeline and generally do not consume lines immediately.
- `findFirst`, `anyMatch`, `count`, `collect`, and `forEach` trigger consumption when a result is needed.
- With a **sequential** pipeline, short-circuiting terminal operations like `findFirst`, `anyMatch`, and `limit(n)` combined with a terminal operation can stop scanning once enough data is obtained. A `filter` may have to scan more than `n` input lines to find `n` matching lines.

Example to observe execution order:

```java
import java.util.stream.Stream;

Stream<String> pipeline = "one\ntwo\nthree"
        .lines()
        .map(line -> {
            System.out.println("processing=" + line);
            return line.toUpperCase();
        });

System.out.println("pipelineReady");
System.out.println("result=" + pipeline.findFirst().orElse("none"));
```

Result when run sequentially:

```text
pipelineReady
processing=one
result=ONE
```

No `processing=...` line is printed when constructing the pipeline. `findFirst()` needs the first element, so in this example only `"one"` is transformed; `"two"` and `"three"` do not need to be transformed. This is a **way to observe the phenomenon**, not a recommendation to put side effects inside `map` in production code. In real code, keep lambdas pure and do not rely on every callback being executed.

### Do not confuse laziness with always executing every step

Some terminal operations can use source size information and skip intermediate operations when Stream API rules allow while preserving the final result. Do not rely on `peek` or side effects in `map` to count exact pipeline invocations when switching to `count()`; if you need ordered side effects, use `forEachOrdered` or a regular loop.

Also do not parallelize by default with `parallel()`: String inputs generally do not need parallel processing; adding parallelism complicates cost and side-effect ordering. For sequential line-parsing problems, using a sequential pipeline keeps the semantics of `findFirst`, `limit`, and line ordering clear.

## 4. Practical line-processing pipelines

Suppose you have configuration or line-based input:

```text
# options
  host = localhost

port = 8080
timeout = 30
```

To skip blank lines, skip comments, strip whitespace, and take only the first two settings:

```java
import java.util.List;
import java.util.stream.Collectors;

String config = "# options\r\n  host = localhost\n\nport = 8080\rtimeout = 30";

List<String> firstTwoSettings = config.lines()
        .map(String::strip)
        .filter(line -> !line.isBlank())
        .filter(line -> !line.startsWith("#"))
        .limit(2)
        .collect(Collectors.toList());

System.out.println(firstTwoSettings);
// [host = localhost, port = 8080]
```

Meaning of each step:

1. `lines()` supplies each line's content in order according to CR/LF/CRLF rules.
2. `map(String::strip)` removes Unicode whitespace recognized as whitespace by Java at the **start/end of each line**. `lines()` itself does not do this.
3. `filter(line -> !line.isBlank())` drops empty or whitespace-only lines.
4. `filter(line -> !line.startsWith("#"))` drops comments after `strip()`, thus handling comments with leading spaces.
5. `limit(2)` accepts at most two lines **after filtering**. With the `collect` terminal operation on this sequential pipeline, iteration can stop as soon as two valid lines are collected.
6. `collect(Collectors.toList())` materializes the result list. Java 11 has `Collectors.toList()`; `stream.toList()` was added in Java 16, so do not use it when compiling with `--release 11`.

If you only need to check whether any line matches a condition, you usually do not need to build a list:

```java
boolean hasPort = config.lines()
        .map(String::strip)
        .anyMatch(line -> line.startsWith("port ="));
```

Once the condition is found, `anyMatch` can stop early. And if you need the first valid line:

```java
String firstSetting = config.lines()
        .map(String::strip)
        .filter(line -> !line.isBlank() && !line.startsWith("#"))
        .findFirst()
        .orElse("not found");
```

`findFirst()` returns `Optional<String>`; `orElse` specifies a default value when no element is found. With an ordered pipeline, the element found is the first one in line order within the string.

### Transforming each line into structured data

`lines()` only determines boundaries; parsing fields is the application's responsibility. A **simple** `key=value` input example (without escapes, equals signs inside keys, multiline comments, or complex configuration syntax):

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, String> properties = config.lines()
        .map(String::strip)
        .filter(line -> !line.isBlank() && !line.startsWith("#"))
        .map(line -> {
            int separator = line.indexOf('=');
            if (separator <= 0) {
                throw new IllegalArgumentException("Invalid line: " + line);
            }
            return Map.entry(
                    line.substring(0, separator).strip(),
                    line.substring(separator + 1).strip());
        })
        .collect(Collectors.toMap(Map.Entry::getKey, Map.Entry::getValue));
```

This example is valid on Java 11; `Map.entry` has been available since Java 9. `Collectors.toMap` **throws an exception on duplicate keys** if no merge function is provided; for data that may contain duplicate keys, define an explicit handling rule. Do not use the short parser above for standard CSV, YAML, or formats with complex quoting/escaping.

## 5. Complete program: verifying boundaries and laziness

Save the following to **`StringLinesDemo.java`**:

```java
import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class StringLinesDemo {
    public static void main(String[] args) {
        String input =
                "  # ghi chu\r\n  Alice,10\rBob,20\n  \nCarol,30\r\n";

        System.out.println("total=" + input.lines().count());

        List<String> firstTwo = input.lines()
                .map(String::strip)
                .filter(line ->
                        !line.isBlank() && !line.startsWith("#"))
                .limit(2)
                .collect(Collectors.toList());

        System.out.println("firstTwo=" + firstTwo);

        System.out.println("first=" + input.lines()
                .map(String::strip)
                .filter(line ->
                        !line.isBlank() && !line.startsWith("#"))
                .findFirst()
                .orElse("none"));

        System.out.println("empty=" + "".lines().count());
        System.out.println("terminal=" + "x\n".lines().count());
        System.out.println("blankBetween=" + "x\n\ny"
                .lines().collect(Collectors.toList()));
        System.out.println("onlyTerminator=" + "\n".lines().count());
        System.out.println("mixed=" + "a\r\nb\rc\nd"
                .lines().collect(Collectors.toList()));
        System.out.println("unicodeSeparator=" + "a\u2028b"
                .lines().count());

        Stream<String> deferred = "one\ntwo\nthree"
                .lines()
                .map(line -> {
                    System.out.println("processing=" + line);
                    return line.toUpperCase();
                });

        System.out.println("pipelineReady");
        System.out.println("result=" +
                deferred.findFirst().orElse("none"));
    }
}
```

Compile and run with JDK 11 or later:

```bash
javac --release 11 StringLinesDemo.java
java StringLinesDemo
```

Output:

```text
total=5
firstTwo=[Alice,10, Bob,20]
first=Alice,10
empty=0
terminal=1
blankBetween=[x, , y]
onlyTerminator=1
mixed=[a, b, c, d]
unicodeSeparator=1
pipelineReady
processing=one
result=ONE
```

Explanation of easily confused lines:

- `total=5`: the input string has a comment line, two data lines `Alice`/`Bob`, a line containing only two spaces, and the `Carol` line. The trailing CRLF does not create a sixth line.
- `firstTwo=[Alice,10, Bob,20]`: drops comments and blank lines, then takes the first two data lines; `Carol` does not appear in the list because of `limit(2)`.
- `blankBetween=[x, , y]`: the empty line between `x` and `y` is preserved; there are three elements.
- `onlyTerminator=1` while `empty=0`: a single newline represents one empty line; an empty string has zero lines.
- `unicodeSeparator=1`: U+2028 is not among the three separator types of `String.lines()`.
- `pipelineReady` prints before `processing=one`: `map` does not run when declaring the pipeline. Calling `findFirst()` triggers processing of the first element.

## 6. Comparison with other line-splitting approaches

| Approach | Input | Primary mechanism | Points to note |
| --- | --- | --- | --- |
| `text.lines()` | `String` already in memory | Stream supplying lines lazily, recognizes CR/LF/CRLF | Does not keep line terminators; does not automatically support all Unicode separators |
| `text.split("\\R")` | `String` already in memory | Regex splits and allocates a `String[]` array | `\R` recognizes more Unicode line breaks; `split`'s trailing empty-line rules can differ |
| `Pattern.compile("\\R").splitAsStream(text)` | `String` already in memory | Stream splitting by regex | Supports regex, but does not inherently share the same empty-line rules as `String.lines()` |
| `Files.readString(path, UTF_8).lines()` | File | Reads the **entire file** into a `String`, then splits lines lazily | Unsuitable if the file is too large to hold completely in memory |
| `Files.lines(path, UTF_8)` | File | Reads the file incrementally into a `Stream<String>` | Must close the stream/resource; I/O errors can occur during consumption |

The JDK API documentation notes that `String.lines()` has implementation advantages over `split("\\R")` by providing elements lazily and scanning quickly for line terminators. However, **the two APIs are not semantically equivalent**, so choose according to the input format; actual performance benefits depend on string size and the pipeline.

If you need to read a large file without loading its entire content into a single `String`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

// Inside a method declared with throws IOException:
Path path = Path.of("data.txt");
try (Stream<String> lines =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlankCount = lines.filter(line -> !line.isBlank()).count();
    System.out.println(nonBlankCount);
}
```

`try-with-resources` is necessary because the stream from `Files.lines` is backed by a file resource. By contrast, a stream from `String.lines()` only scans an in-memory string and owns no file handle. Even though `Files.lines` is lazy, each very long line still requires enough memory for that line alone. When reading a file, some errors may arise during stream consumption as `UncheckedIOException`; handle them according to system requirements.

## 7. Important limitations and design choices

### Does not preserve original line-ending characters

`lines()` strips CR/LF/CRLF from elements. Therefore, joining the result with `Collectors.joining("\n")` may **turn CRLF into LF** and **lose the trailing newline**:

```java
import java.util.stream.Collectors;

String original = "A\r\nB\n";
String rebuilt = original.lines()
        .collect(Collectors.joining("\n"));

System.out.println(original.equals(rebuilt)); // false
```

If you need to preserve exact bytes, CRLF markers, trailing blank lines, or document formatting, `lines()` is not a splitter that can reconstruct the input faithfully. You need a parser that preserves delimiters or operates on an appropriate source representation.

### Each Stream can be consumed only once

```java
import java.util.stream.Stream;

Stream<String> stream = "A\nB".lines();
long count = stream.count();  // 2
// stream.findFirst();        // Invalid: stream has already been consumed
```

If you need multiple independent passes, call `text.lines()` each time to create a new stream, or materialize into a `List` when the input is small enough and repeated access is needed. A `Stream` object cannot be reused after a terminal operation.

### Multiline syntax is not handled automatically

One logical record can span multiple physical lines: CSV with newlines inside quoted fields, multiline JSON, stack trace logs, or paragraphs with block-merging rules. `String.lines()` only provides **physical lines** delimited by CR/LF/CRLF. Those cases require a format-aware parser; you cannot simply `filter`/`map` each line independently and assume the document is parsed accurately.

### Malformed input data and parsing errors

`lines()` does not validate format. On numeric data lines, `Integer.parseInt(...)` can still throw `NumberFormatException`. Explicitly decide whether to skip invalid lines, report errors with line numbers, or abort the entire process. If line numbers are needed, use a loop/iterator with a local counter or an explicit numbering stage rather than putting mutable state inside a parallel `map`.

### Data size and terminal operation behavior

- `limit`/`findFirst`/`anyMatch` can avoid processing the tail of the string in a sequential pipeline.
- `collect(Collectors.toList())`, `toArray()`, and aggregations that must traverse everything will process all relevant lines; `collect` also holds results in memory.
- `String.lines()` does not reduce the memory already used to store the initial `String`. If the source is not yet in memory, consider `Files.lines`/`BufferedReader` instead of reading the entire file first.
- Do not abuse side effects in `peek`/`map` to record business state; pipeline optimizations or parallel execution can change how many times or in what order callbacks are invoked.

## 8. Common errors and fixes

| Symptom | Actual cause | How to handle |
| --- | --- | --- |
| Thinking `"abc\n"` has two lines | No new empty line is created after a trailing terminator | Check the `lines()` specification; use a terminator-preserving representation if needed |
| Not splitting on U+2028 or U+0085 | `lines()` splits only on CR/LF/CRLF | Use an appropriate Unicode splitter and verify empty-line rules |
| Space-only lines still remain | `lines()` does not `trim`/`strip` or drop blank lines | Add `map(String::strip)` and `filter(s -> !s.isBlank())` when business rules require it |
| Pipeline `map` prints nothing yet | Stream is lazy; no terminal operation called yet | Call `collect`, `forEach`, `findFirst`, etc., and avoid relying on side effects |
| Getting `IllegalStateException` when reusing a stream | A terminal operation already ran on the same stream | Create a new stream via `text.lines()` |
| App still uses lots of memory despite `lines()` | Original `String` already holds all content; or `collect` holds all results | Read files via `Files.lines`, process immediately when possible, and retain minimal results |
| Rejoining strings loses CRLF/trailing newline | Delimiters are not included in elements | Store delimiters separately if exact reconstruction is required |
| Multiline data parsed incorrectly | Physical lines do not equal logical records | Use a format-specific parser instead of processing lines independently |

## 9. Quick check

1. What is `"a\r\nb".lines().count()`? **2**, because CRLF is a single line terminator.
2. What is `"\n\n".lines().count()`? **2**, each `\n` terminates an empty line; there is no third line after the final terminator.
3. Why is `String text = Files.readString(path); text.lines().limit(1)` not called lazy file reading? Because **`Files.readString` already read the entire file** before the stream was created; only producing the line elements is lazy.
4. What does `text.lines().map(String::strip).filter(String::isBlank).count()` count? It counts lines that become empty/whitespace after `strip()`, including empty lines between two terminators; it does not count an "imaginary empty line" right after a trailing terminator.
5. If every newline character must be preserved verbatim for digital signing or exact comparison, should you convert to `List<String>` via `lines()` and join back? **No**, because `lines()` removes delimiters.
6. To get the first valid line without traversing the entire pipeline, which operation should you choose? Use `filter(...).findFirst()` on a sequential pipeline; only enough of the prefix needs to be processed to find the result.

## Current official documentation

- [Oracle JDK 26: String.lines()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/String.html#lines()) — contract of `lines()`, definition of CR/LF/CRLF, empty cases, and notes on laziness.
- [Oracle JDK 11: String.lines()](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html#lines()) — confirms the API has existed since Java 11 with the same core semantics.
- [Oracle JDK 26: Stream API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html) — intermediate/terminal operations, short-circuiting, and Stream constraints.
- [Oracle JDK 26: Files.lines()](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#lines(java.nio.file.Path,java.nio.charset.Charset)) — when the source is a file requiring line-by-line reading with resource management.

**Takeaway:** `String.lines()` is the tool for processing **lines of text in an existing string**, with elements supplied lazily according to CR/LF/CRLF. Combine it with the Stream API for controlled filtering and parsing; choose a streaming file reader or specialized format parser when the problem requires different properties.