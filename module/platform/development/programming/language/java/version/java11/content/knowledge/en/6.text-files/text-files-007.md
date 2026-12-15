# Choosing Whole-File Reading or Incremental Processing by Data Size (Java 11+)

## Objectives

When processing **text files**, choosing the wrong reading approach can cause a program to use excessive memory, slow down on long files, or fail to release resources on time. Java 11 provided APIs that remain supported in modern Java: `Files.readString`, `Files.readAllLines`, `Files.lines`, `Files.newBufferedReader`, and `Reader.read(...)` methods.

After this lesson, you will know **when to read the whole file**, **when to read line by line**, and **when to read in character chunks**; understand memory complexity and the role of charsets/line endings; and be able to run a program demonstrating all three strategies.

**Scope:** UTF-8 encoded **text** files read sequentially with Java 11 or later. Any APIs specific to newer Java versions will be marked with their version. Do not use obsolete reading approaches or rely on the machine's default charset.

## 1. Distinguishing File Size, Memory, and Data Units

Before choosing an API, distinguish three quantities:

- **Bytes on disk:** `Files.size(path)` gives the file size in bytes at the time of inspection.
- **Java characters:** `String.length()` and `Reader.read(char[])` count **UTF-16 code units** (`char`). A Unicode character outside the BMP can occupy two `char`s.
- **Memory in the JVM:** depends on string representation, object counts, collections, buffers, other running code, and allowed heap size. Do not deduce exact RAM usage from `Files.size(path)` alone.

For example, a UTF-8 file containing the ASCII letter `A`, the emoji `🙂`, and an LF newline has **6 UTF-8 bytes**, yet when read into a `String` it has **4 UTF-16 units** (`A` = 1, emoji = 2, LF = 1). Therefore, never treat `text.length()` as "file size in bytes."

Reading the **entire file** into a single `String` or `List<String>` retains the data in memory and may incur temporary allocations during decoding. Conversely, processing **line by line or chunk by chunk** lets you keep only the currently needed slice along with aggregated results, provided the algorithm itself does not accumulate all content.

## 2. Four Common Reading Approaches and Their Costs

| API | Output | How It Processes | Memory to Watch | When to Use |
| --- | --- | --- | --- | --- |
| `Files.readString(path, UTF_8)` | A single `String` with full content, **preserving newlines** | Reads everything before returning | Scales with total text size | Small files needing multi-line processing or exact formatting preserved |
| `Files.readAllLines(path, UTF_8)` | `List<String>` containing all lines, **stripping line terminators** | Reads everything before returning | Scales with content and line/list element count | Small files needing indexed access, edits, or repeated comparisons of lines |
| `Files.lines(path, UTF_8)` | `Stream<String>`, fetching lines **on demand** | Stream pipeline consumed by a terminal operation | Can be low if only filter/map/count; grows if collect/sort/group | Large files, line-by-line filtering and aggregation with Streams |
| `Files.newBufferedReader(path, UTF_8)` | `BufferedReader` | Reads sequentially via `readLine()` or `read(char[])` | Buffer plus active data; depends on line length or chunk size | Large files needing loops, fine-grained error/progress control, and bounded memory |

All four APIs remain useful in modern Java. The names `readAllLines` and `readString` indicate **whole-file reading**, while `lines` is Stream-based—though not every Stream operation saves memory.

### Quick selection rules

1. **File is guaranteed small and verbatim content including newlines is needed:** choose `Files.readString`.
2. **File is guaranteed small and a list of lines is needed for indexed access or multiple passes:** choose `Files.readAllLines`.
3. **File may be very large or size is unknown, and lines are processed independently:** choose `Files.lines` with a non-accumulating pipeline, or `BufferedReader.readLine()`.
4. **File has extremely long lines, no newlines, or needs character-stream processing without materializing an entire line String:** read in chunks with `Reader.read(char[])` and maintain processing state across chunks.
5. **Data is actually binary:** do not blindly decode into `String`; use byte APIs like `Files.newInputStream`/`InputStream.read(byte[])` with appropriate format rules.

**There is no fixed MB threshold applicable to every application.** A 20 MB file may be small for a process with a large heap, yet overwhelming for a service with high concurrency; a multi-GB file should not be loaded whole into RAM just to count or filter. Evaluate realistic maximum size, free heap, concurrent request count, line length, and result memory.

## 3. Runnable Program: Choosing a Reading Mode by Goal

The following program processes the same text file in three modes:

- `all`: calls `readString` and `readAllLines` to **compare** full text with a line list; suitable only for **small files**.
- `lines`: iterates sequentially with `BufferedReader.readLine()`, counting total lines, non-blank lines, and longest line length without retaining a list of all lines.
- `chunks`: reads `char[4096]` chunks and counts total UTF-16 code units, including newline characters, without creating one huge string.

**File: `TextReadDemo.java`** (Java 11+).

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

public class TextReadDemo {
    public static void main(String[] args) {
        if (args.length != 2 ||
                !("all".equals(args[0]) ||
                  "lines".equals(args[0]) ||
                  "chunks".equals(args[0]))) {
            System.err.println(
                    "Usage: java TextReadDemo.java <all|lines|chunks> <file>");
            System.exit(2);
            return;
        }

        Path path = Path.of(args[1]);
        try {
            switch (args[0]) {
                case "all":
                    String content =
                            Files.readString(path, StandardCharsets.UTF_8);
                    List<String> lines =
                            Files.readAllLines(path, StandardCharsets.UTF_8);
                    System.out.println("characters=" + content.length() +
                            ", lines=" + lines.size());
                    break;

                case "lines":
                    long lineCount = 0;
                    long nonblankCount = 0;
                    int maxLineChars = 0;

                    try (BufferedReader reader =
                            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
                        String line;
                        while ((line = reader.readLine()) != null) {
                            lineCount++;
                            if (!line.isBlank()) {
                                nonblankCount++;
                            }
                            maxLineChars = Math.max(
                                    maxLineChars, line.length());
                        }
                    }

                    System.out.println("lines=" + lineCount +
                            ", nonblank=" + nonblankCount +
                            ", maxLineChars=" + maxLineChars);
                    break;

                case "chunks":
                    long characters = 0;
                    char[] block = new char[4096];

                    try (Reader reader =
                            Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
                        int count;
                        while ((count = reader.read(block)) != -1) {
                            characters += count;
                        }
                    }

                    System.out.println("characters=" + characters);
                    break;

                default:
                    throw new AssertionError("Unreachable mode");
            }
        } catch (IOException e) {
            System.err.println("Read failed: " + e.getMessage());
            System.exit(1);
        }
    }
}
```

**Prepare `sample.txt` (UTF-8):** enter the three lines below, with an empty middle line, and save using **LF** line endings, including an LF after `beta`:

```text
alpha

beta
```

With exact content represented as `"alpha\n\nbeta\n"`, the file contains **12 ASCII/UTF-8 bytes**. If an editor converts it to `CRLF` (Windows), the *line* count stays the same, but the character count including newlines becomes **15** instead of 12.

Run directly from the source file, JDK 11+:

```bash
java TextReadDemo.java all sample.txt
java TextReadDemo.java lines sample.txt
java TextReadDemo.java chunks sample.txt
```

Or compile and run normally:

```bash
javac TextReadDemo.java
java TextReadDemo all sample.txt
java TextReadDemo lines sample.txt
java TextReadDemo chunks sample.txt
```

**Exact output with the LF sample file:**

| Command / Mode | Stdout |
| --- | --- |
| `all` | `characters=12, lines=3` |
| `lines` | `lines=3, nonblank=2, maxLineChars=5` |
| `chunks` | `characters=12` |

The program has been verified by **compiling with `javac --release 11`** and running all three modes on a modern JDK. The values in the table apply only to the sample content, not as fixed output for arbitrary files.

### Explaining results and costs

**`all` mode:**

```java
String content = Files.readString(path, StandardCharsets.UTF_8);
List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
```

- `content` preserves **all characters**, including three LFs, so `content.length() == 12`.
- `lines` holds `["alpha", "", "beta"]`, because line-based reading **strips line terminators**; the trailing LF does not create a fourth line.
- The example intentionally calls **both APIs** on the same small file to show the difference; in a real program, if you only need one representation, **choose one** to avoid reading the file and holding the data twice.
- `Files.readString` was introduced in Java 11, preserves line breaks, and closes the reading resource automatically when finished. `readAllLines` also closes the file upon completion; both can fail if the file is too large or decoding fails.

**`lines` mode:**

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process each line without storing all of them.
    }
}
```

This shortened snippet **only illustrates the reading pattern**, not a standalone program; the full program above includes all counters. `readLine()` returns the contents of one line **without CR/LF**. With the sample, the lines have lengths 5, 0, and 4; the longest line is 5, and there are two non-blank lines.

`try-with-resources` closes the reader on completion or error. The buffered reader reduces small scattered I/O operations, while the loop holds only the current line and a few summary variables.

**`chunks` mode:**

```java
char[] block = new char[4096];
try (Reader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    int count;
    while ((count = reader.read(block)) != -1) {
        // Only process block[0] ... block[count - 1].
    }
}
```

This shortened snippet requires importing `Reader`, `Files`, `StandardCharsets`, and having a declared `path` variable. Each `read(block)` returns only the number of `char` units **actually read** (which can be less than 4096), and `-1` indicates end of stream. Never assume the entire buffer always holds fresh data.

Advantage: you do not have to allocate a `String` as long as the **longest line**. In exchange, if you need to detect newlines, delimiters, or Unicode code points, you must handle cases where they span **two consecutive chunks**. In UTF-16, surrogate pairs can also cross chunk boundaries; counting `char` units as in the example remains accurate, whereas analyzing Unicode code points requires carrying state across chunks.

## 4. For Large Files: `Files.lines` or `BufferedReader`?

Both are supported and useful in modern Java.

### `Files.lines` for filter/aggregation pipelines

If you want to count non-blank lines instead of storing a `List`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class CountNonblankLines {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println("Usage: java CountNonblankLines.java <file>");
            return;
        }

        Path path = Path.of(args[0]);
        try (Stream<String> lines =
                Files.lines(path, StandardCharsets.UTF_8)) {
            long count = lines.filter(line -> !line.isBlank()).count();
            System.out.println("nonblank=" + count);
        }
    }
}
```

Save as `CountNonblankLines.java`, compile, and run:

```bash
javac CountNonblankLines.java
java CountNonblankLines sample.txt
```

Stdout with the LF sample file:

```text
nonblank=2
```

`Files.lines(path, charset)` returns a Stream that reads *lazily* upon a terminal operation such as `count()`. However, this Stream **keeps the file open**; you must use `try-with-resources`. Besides `IOException` when opening the file, I/O errors occurring **while traversing the Stream** can be thrown wrapped in `UncheckedIOException`. When writing a CLI tool that must report errors cleanly, handle both exception types at an appropriate boundary.

You can replace the lambda with `Predicate.not(String::isBlank)` (Java 11+) once `java.util.function.Predicate` is imported:

```java
long count = lines
        .filter(Predicate.not(String::isBlank))
        .count();
```

This is a **drop-in replacement** for the `count` calculation inside the `try` block above; it is not a standalone block.

A Stream can only be consumed once. If you want to both count and list lines under another condition, design a combined single pass or **open a new stream** if multiple passes over the file are required.

### `BufferedReader.readLine()` for explicit control

Choose a loop when you need to:
- Track exact original line numbers for error location reporting.
- Write out results incrementally as each line is processed.
- Stop early based on application rules, manage progress, or accumulate several counters/states.
- Handle `IOException` directly at the point of reading.

For very large files, a reader loop makes memory usage easy to follow: each step holds only one line plus small working state. However, if a single line is hundreds of MB long, creating the `String` for that line still puts pressure on memory; that is why chunked reading exists.

## 5. Stream Memory Benefits Can Be Lost at the Final Step

Stream syntax **does not automatically guarantee** low memory. Compare:

```java
// Counting: keeps only a numeric result, without storing every line.
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.filter(line -> !line.isBlank()).count();
}

// Building a List: retains all matching lines in memory.
try (Stream<String> lines = Files.lines(path, StandardCharsets.UTF_8)) {
    List<String> result = lines
            .filter(line -> !line.isBlank())
            .collect(java.util.stream.Collectors.toList());
}
```

The snippets above are **illustrations inside a method handling `IOException`**, requiring imports for `Stream`, `List`, `Files`, `Path`, and `StandardCharsets`. The second example produces a `List` holding all selected lines, so when the match rate is high, its cost can approach reading the entire file.

Operations like `sorted()`, `distinct()`, `groupingBy(...)`, or collecting every line can also retain state/buffers that grow with the data. To keep memory bounded, choose genuinely streaming algorithms: counting, aggregating a small set of statistics, filtering and writing incrementally, or aggregating over bounded windows.

Do not assume `parallel()` speeds up file reading: effectiveness depends on charset, splittability, disk speed, algorithm, and synchronization overhead. Benchmark on realistic data before changing it.

## 6. True "Chunked" Reading and Data Boundaries

When a single record can be larger than desired memory or a file is one huge block of text with no newlines, `BufferedReader.readLine()` still has to build a `String` for **an entire line**. In such cases, `Reader.read(char[])` bounds the input data size **per read**.

The simple statistics example in the main program only sums `char` counts, so it does not need to stitch chunks together. But if you want to search for `"ERROR"`, split tokens, or parse a format:

1. Retain the trailing characters from the previous chunk that could be a token prefix.
2. Read the next chunk, combine or continue stateful processing.
3. Handle Unicode characters split across `char` boundaries properly, especially surrogate pairs.
4. Never assume a single `read(...)` call always fills the entire buffer.
5. Close the reader inside `try-with-resources`.

If you must process raw bytes or a binary protocol, use `InputStream.read(byte[])`; **do not** convert each independent UTF-8 byte chunk into a `String` with stateless decoding, because a UTF-8 character can be split across two chunks. For text, `InputStreamReader`/`BufferedReader` handles charset decoding across read calls.

## 7. When Should You Decide Using File Size?

You can inspect size as a signal:

```java
long bytes = Files.size(path);
```

This is an **illustrative snippet** in a context with `Path path` and `IOException` handling. Yet file size is only one data point, not an exact RAM formula; moreover, the file can change between the size check and the read.

A practical selection workflow:

- **Known small file with a clear size limit in the contract** and verbatim text needed: `readString` keeps code concise.
- **Known small file needing repeated access to individual lines:** `readAllLines`.
- **Uncontrolled size supplied by users/external systems** or a file that may grow continuously: prefer `lines`/`BufferedReader`, and enforce a sensible input cap when needed.
- **Very long data stream with no newlines or potentially huge single records:** process with `Reader.read(char[])` and control data assembly algorithms.
- **Need to modify a few lines in a large file:** stream read/write to a **separate output file**, then replace safely if needed; avoid loading everything and immediately overwriting the source file.

Guiding example: a file of a few KB for reading a config template usually suits `readString`. A multi-GB log file for counting errors usually suits sequential reading. Do not generalize from just two examples; available heap, concurrent tasks, maximum line length, and result calculation determine the real limits.

## 8. Charsets, Line Endings, Exceptions, and Integrity

### Charset

Specify `StandardCharsets.UTF_8` explicitly whenever the data contract is UTF-8. Since Java 11, `Files.readString(path)` defaults to UTF-8, yet writing the charset explicitly helps learners recognize decoding. Do not unconsciously fall back on `Charset.defaultCharset()` when reading files from other systems.

If a file uses a different charset, use the exact `Charset` specified; do not treat garbled characters as a reason to "trial-guess" multiple charsets without an explicit contract.

### Line endings and the final line

- `readString` preserves the text's newline characters.
- `readAllLines`, `Files.lines`, and `BufferedReader.readLine` return line content without `LF`, `CR`, or `CRLF` terminators.
- For `"alpha\n\nbeta\n"`, line-based operations yield exactly **three** lines: `"alpha"`, `""`, `"beta"`.
- With `CRLF`, `readString`/chunked reading preserves both `\r` and `\n`, whereas line-based operations strip those terminators.

Line-based reading is unsuitable if you need to preserve **exact** line ending styles for a byte-for-byte copy; in that case, choose an approach that preserves raw content or binary bytes.

### Exceptions and closing resources

- `Files.readString` and `readAllLines` can throw `IOException` or `OutOfMemoryError` on huge files; avoid using them on uncontrolled data.
- `Files.lines` and `Files.newBufferedReader` must be closed after use; `try-with-resources` is the modern mechanism.
- Invalid paths, missing files, insufficient read permissions, I/O errors, or invalid UTF-8 can all cause the operation to fail.
- `Path.of(...)` can also throw `InvalidPathException` (unchecked) on invalid path strings. The main example focuses on file reading, so production tools should add handling for this input error and report appropriately.
- `Files.lines` can wrap read errors occurring after opening the file in `UncheckedIOException`; distinguish this from `IOException` occurring when opening the file.
- Files can be modified concurrently during traversal, so do not assume streaming sees a consistent snapshot. If consistency is a business requirement, establish an appropriate source-data management workflow.

**Note:** `OutOfMemoryError` signals that data or strategy exceeded the memory budget; catching this error to resume normal processing is no substitute for a streaming design.

## 9. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `readString` on arbitrary, very large files | Can cause heap spikes and out-of-memory errors | Prefer line/chunk reading and enforce data limits |
| Using `Files.lines(...).toList()` thinking it is RAM-saving streaming | The list is collected in RAM | Use aggregating terminal operations or write incrementally without holding everything |
| Calling `Files.lines` without closing the Stream | File descriptors/resources can remain open | `try-with-resources` |
| Reading line by line when exact `CRLF`/`LF` must be preserved | Loses line terminator information | `readString` for small files or chunked processing preserving terminators |
| Reading a large file with one huge line via `readLine` | Memory still grows with line length | `Reader.read(char[])` and a stateful parser |
| Using `Files.size` as an exact `char`/RAM count | Wrong for UTF-8, Unicode, and object overhead | Distinguish bytes, UTF-16 units, and object allocations |
| Processing the full buffer even when `read(char[])` returns fewer characters | Reuses stale data in the unrefreshed buffer tail | Process only indices `0` through `count - 1` |
| Decoding each byte block of a UTF-8 file independently | Can corrupt characters split across block boundaries | Use `Reader`/stateful decoder |
| Reusing a single Stream across multiple terminal operations | Error because the Stream has already been consumed | Design a single pass or open a new Stream |
| Testing with a tiny file and concluding the program is safe for GB files | Ignores line length, overhead, concurrency, heap | Benchmark on representative data and monitor RAM/GC |

## 10. Practical Exercises

**Exercise 1 — Predict.** A file has content `"A\n\nB\n"` and uses LF. Predict `readString(...).length()` and the element count of `readAllLines(...)`. Answer: **5** UTF-16 units and **3** lines.

**Exercise 2 — Choose API.** For an 8 KB note file that must be displayed verbatim, choose `readString`. For a 5 GB log file where you only need to count lines containing `"ERROR"`, prefer `Files.lines`/`BufferedReader` so you do not build a full list.

**Exercise 3 — Observe line endings.** Run the main example with `sample.txt` saved as LF and then CRLF. Compare the results of `all`, `lines`, and `chunks`. Explain why the line count remains 3 in both cases while the character count differs.

**Exercise 4 — Test a long line.** Create a file containing only one very long line; explain why `readLine()` needs memory proportional to line length, whereas `char[]` reading can process each chunk with a fixed buffer provided the algorithm does not accumulate the entire content.

**Exercise 5 — Reinforce.** Modify `lines` mode to count lines containing a keyword passed from the command line, keeping the `try-with-resources` structure. Test with an empty file, blank lines, Unicode, a path with spaces, and a non-existent file.

### Self-check questions

1. Is `Files.readAllLines` "incremental reading" because it returns `List<String>`? **No**, it reads everything and stores the list.
2. Does `Files.lines` always use constant memory? **No**, operations like collecting or sorting can still accumulate data.
3. Why is `Reader.read(char[])` useful when a single line is extremely long? Because it does not force allocating a `String` for the entire line before processing.
4. Why must `Files.lines` be closed? Because the Stream holds the file resource until it is closed.
5. Is there a rule that "under 100 MB you should always use `readString`"? **No**, you must consider heap budget, concurrency, data shape, and the actual algorithm.

## Official Documentation (APIs Still Current)

- [Oracle Java SE 11 — `Files`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `readString` (since Java 11), `readAllLines`, `lines`, and `newBufferedReader`.
- [Oracle Java SE 25 — `Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): modern documentation on choosing whole-file reading, line Streams, charsets, and resource closing requirements.
- [Oracle Java SE 25 — `Reader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html): `read(char[])`, return values, and reader lifecycle.
- [Oracle Java SE 25 — `BufferedReader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): `readLine()`, line iteration, and buffering.
- [Oracle Java SE 25 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8 and standard charsets.

**Rule of practice:** choose what to keep in RAM based on **actual memory required**, not merely the API name. Read the whole file when it is both small and needed in full; read line by line when processing by lines; read in chunks when a single line or record may be huge.