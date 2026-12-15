# Pattern.splitAsStream, BitSet.stream, and JarFile.stream — Three Specialized Stream Sources in Java

## 1. Lesson Objectives

In Java, a `Stream` is not created only via `Collection.stream()` or `Stream.of(...)`. Many APIs across different domains can create a stream directly from **specialized structured data**. Three notable examples are:

- **`Pattern.splitAsStream(CharSequence)`** creates a `Stream<String>` by splitting text around **regular expression** matches.
- **`BitSet.stream()`** creates an `IntStream` containing the **indices of set bits** in a `BitSet`.
- **`JarFile.stream()`** creates a `Stream<JarEntry>` to traverse **entries of a JAR file**.

All three APIs have existed since **Java 8** and remain supported in modern Java. They illustrate a shared idea: a Stream source does not have to be an existing list; it can be a string-splitting operation, a compact bit structure, or an archive's table of contents.

After this lesson, you will:

1. Pick the right API for input data instead of unnecessarily converting everything into intermediate collections.
2. Accurately read each source's **element type**, **ordering**, **termination condition**, **laziness**, and **usage contract**.
3. Understand how `Pattern.splitAsStream` drops **trailing** empty elements and treats positive-width versus zero-width delimiters differently.
4. Know that `BitSet.stream()` returns **indices** rather than a stream of booleans, along with the risk of modifying a `BitSet` while a stream runs.
5. Safely traverse a `JarFile` with `try-with-resources`, distinguish **entry metadata** from **entry content**, and know when to use `versionedStream()`.
6. Write a standalone Java 17+ program that builds a temporary JAR, runs, and verifies exact output.
7. Avoid regex pitfalls, mutating sources during traversal, resource leaks, and putting side effects inside intermediate operations.

## 2. The Big Picture: Same Pipeline, Different Sources

| Method | Class | Result | What does each element represent? |
| --- | --- | --- | --- |
| `splitAsStream(input)` | `java.util.regex.Pattern` | `Stream<String>` | A substring between regex matches |
| `stream()` | `java.util.BitSet` | `IntStream` | Index of a bit currently set to `true` |
| `stream()` | `java.util.jar.JarFile` | `Stream<JarEntry>` | An entry in the JAR's central directory |

Short examples:

~~~java
Pattern comma = Pattern.compile(",");
Stream<String> tokens = comma.splitAsStream("red,green,blue");

BitSet flags = new BitSet();
flags.set(2);
flags.set(5);
IntStream selectedPositions = flags.stream();

try (JarFile jar = new JarFile("application.jar")) {
    Stream<JarEntry> entries = jar.stream();
    // Run a terminal operation while JarFile is still open.
}
~~~

These are **three illustrative snippets**, not a standalone program: they require importing corresponding types, an actual `application.jar` file, and handling `IOException`. A complete runnable program appears later.

All three sources connect to familiar intermediate/terminal operations like `filter`, `map`, `mapToInt`, `sorted`, `count`, `toList`, and `forEach`. However, **you must not infer they share the same resource or mutation policies**. Specifically:

- A `String` source is immutable; however, `splitAsStream` also accepts a mutable `CharSequence`, and its docs enforce stability of the input.
- A `BitSet` source is mutable and its stream is **late-binding**; mutating the BitSet while a terminal operation runs leaves results undefined.
- `JarFile` holds a file/archive resource; you must close `JarFile` and consume the stream before the resource owner closes.

**The goal is to reuse the common Stream model while honoring each source's contract.**

## 3. Pattern.splitAsStream: Splitting a String by Regex into a Stream

### 3.1 Signature and Behavior

~~~java
public Stream<String> splitAsStream(CharSequence input)
~~~

`Pattern` is a **compiled regex**. `splitAsStream` returns a stream of substrings of `input`, separated by subsequences matching the regex. Substrings appear in **original text order**.

Example:

~~~java
Pattern comma = Pattern.compile(",");

List<String> names = comma
        .splitAsStream("Lan,Mai,Hoa")
        .toList();

// [Lan, Mai, Hoa]
~~~

Here `,` is a delimiter interpreted as a regex. The source data is not a `List<String>`; tokens are produced as the Stream is consumed.

Key point to remember: **`splitAsStream` splits around regex matches**, not returning the matched text itself. If you want **the matches** rather than regions between matches, consider `Matcher.results()` (Java 9+) or appropriate `Matcher` APIs.

### 3.2 Regex Is Not a Literal Delimiter by Default

`Pattern.compile(regex)` accepts a **regular expression**, not a literal delimiter string in every case.

~~~java
Pattern dotRegex = Pattern.compile(".");
Pattern literalDot = Pattern.compile(Pattern.quote("."));
~~~

- Regex `"."` matches nearly any character, **not just a period**.
- `Pattern.quote(".")` creates a regex matching a **literal dot**.
- `Pattern.compile("\\.")` can also match a dot if you keep both Java string literal escaping and regex escaping straight.

Example:

~~~java
List<String> segments = Pattern.compile(Pattern.quote("."))
        .splitAsStream("user.profile.name")
        .toList();

// [user, profile, name]
~~~

When a delimiter comes from configuration/user input and must be treated as a **literal string**, `Pattern.quote(delimiter)` is usually clearer than manually escaping regex strings.

### 3.3 Regex Preprocessing Whitespace

To split a very simple CSV containing commas with surrounding whitespace:

~~~java
Pattern delimiter = Pattern.compile("\\s*,\\s*");

List<String> colors = delimiter
        .splitAsStream("red, green,blue, ")
        .map(String::trim)
        .toList();

// [red, green, blue]
~~~

`\\s*` means zero-or-more whitespace in **regex**, while Java source code must write `"\\s*,\\s*"` to pass actual backslash characters to the regex engine.

**Limitation:** This is only an example of a **simple comma-separated string**, not a full CSV parser. Real CSV involves rules for quoted fields, commas inside quotes, newlines within fields, escaping, and encodings. If business logic uses real CSV, use a format-aware parser instead of assuming a simple regex handles every case.

## 4. Trailing Empty Strings Are Discarded

This is the easiest rule to get wrong with `Pattern.splitAsStream`:

**Trailing empty strings in the result are discarded.** Empty strings **in the middle** can still appear.

~~~java
List<String> pieces = Pattern.compile(",")
        .splitAsStream("a,,b,")
        .map(s -> "[" + s + "]")
        .toList();

System.out.println(pieces);
~~~

Result:

~~~text
[[a], [], [b]]
~~~

Explanation:

- `a` is the first token.
- Two consecutive commas create **an empty token in the middle**.
- `b` is the next token.
- The trailing comma would yield a trailing empty token, but that token **is dropped**.

Wrapping tokens in `[...]` in the example helps distinguish an empty string from whitespace when printed.

### When Business Logic Must Retain Trailing Empty Elements

`splitAsStream` has no `limit` parameter like `Pattern.split(input, limit)`. If a data format must distinguish `"a,b,"` from `"a,b"` by **column count**, a compatible approach is:

~~~java
Pattern comma = Pattern.compile(",");

String[] fields = comma.split("a,b,", -1);
System.out.println(Arrays.toString(fields));

// [a, b, ]
~~~

Here `limit = -1` in `Pattern.split` preserves trailing empty strings. That is a different API from `splitAsStream`.

**Do not substitute `splitAsStream(...).limit(n)` assuming the two `limit` parameters mean the same thing.** `Stream.limit(n)` truncates the Stream after at most `n` generated elements, whereas `Pattern.split(input, limit)` controls how many times the regex is applied and how the tail of the string is handled. The two mechanisms are not equivalent.

If a format requires keeping every empty field (such as fixed-column CSV), pick an appropriate parser/split mechanism; do not assume `splitAsStream` satisfies that need.

## 5. Leading Empty Token: A Leading Delimiter Can Create an Empty String

Java's `Pattern.splitAsStream` distinguishes a **positive-width** match from a **zero-width** match at the beginning of the input.

- If the regex has a **positive-width match at the start**, a leading empty token **is included** in the result.
- If the regex has a **zero-width match at the start**, it **does not** generate a leading empty token.

Positive-width example:

~~~java
List<String> tokens = Pattern.compile(",")
        .splitAsStream(",alpha,beta")
        .map(s -> "[" + s + "]")
        .toList();

// [[], [alpha], [beta]]
~~~

The comma matches one character at index 0. Because empty text precedes the comma, the result starts with an empty token.

Zero-width regex example:

~~~java
Pattern lookAhead = Pattern.compile("(?=a)");

List<String> tokens = lookAhead
        .splitAsStream("abc")
        .toList();

// [abc]
~~~

`(?=a)` is a **lookahead** matching with width 0 at the start of `"abc"`. No leading empty token is produced for this zero-width match.

### Why Do Zero-Width Regexes Need Caution?

Patterns such as lookaheads/lookbehinds, word boundaries, or patterns able to match the empty string have different semantics from ordinary delimiters. When analyzing exact field boundaries, test:

- Delimiter at start.
- Delimiter at end.
- Two consecutive delimiters.
- Empty input.
- Delimiter absent.
- Zero-width match at start or multiple positions.

**Do not generalize from a comma example** that every regex splits strings into the same token pattern.

## 6. No Match and Empty String Cases

If the regex **matches nothing** in the input, the stream contains a single element equal to **the entire input** as a String.

~~~java
List<String> tokens = Pattern.compile(",")
        .splitAsStream("single")
        .toList();

// [single]
~~~

This differs from `filter` logic: Pattern finding no delimiter does not mean an empty stream. It means **no split occurred**.

If you want to discard blank or whitespace-only tokens per business rules, add an explicit filter:

~~~java
List<String> nonBlank = Pattern.compile(",")
        .splitAsStream("A, ,B")
        .map(String::trim)
        .filter(s -> !s.isEmpty())
        .toList();

// [A, B]
~~~

Dropping empty tokens, however, is a **separate business rule**. With tabular data, an empty middle token may represent an important blank column; filtering it out shifts column positions.

## 7. Mutable CharSequence Input: Must Stay Stable During the Terminal Operation

The signature takes `CharSequence`, not only `String`. Objects like `StringBuilder` can be mutated.

~~~java
StringBuilder text = new StringBuilder("A,B,C");

Stream<String> tokens = Pattern.compile(",")
        .splitAsStream(text);
~~~

**Per the Pattern documentation:** if the input is mutable, it **must not be modified while the terminal stream operation executes**; otherwise, the terminal operation's result is **undefined**.

Avoid doing this:

~~~java
StringBuilder text = new StringBuilder("A,B,C");

Pattern.compile(",")
        .splitAsStream(text)
        .peek(x -> text.append(",D"))
        .forEach(System.out::println);
~~~

This snippet **illustrates misuse**. It mutates the input itself while splitting, voiding semantic guarantees. Do not use how often `peek` runs, whether it throws an exception, or an output that happens to look okay as proof the design is sound.

When a stable snapshot is needed:

~~~java
String snapshot = text.toString();

List<String> tokens = Pattern.compile(",")
        .splitAsStream(snapshot)
        .toList();
~~~

`String` is immutable, eliminating the risk of this input string mutating during splitting.

### Good Practices

- Use a precompiled `Pattern` if the regex is reused many times.
- Avoid ambiguous regexes on huge or untrusted inputs; consider backtracking performance risks.
- If you only need a simple literal delimiter and different formatting rules, consider an appropriate split API.
- Never assume `Pattern.splitAsStream` handles CSV, quoted TSV, JSON, or arbitrary grammars.

## 8. BitSet.stream(): A Stream of TRUE Bit Positions

### 8.1 What Is BitSet?

`java.util.BitSet` stores bits indexed from **0 upward**. It can represent:

- Marked non-negative numeric IDs (within a reasonable index span).
- Enabled feature flags at bit positions.
- Selected positions in a large dataset.
- A set of indices meeting a condition with suitable density.

Setting bits:

~~~java
BitSet selected = new BitSet();

selected.set(1);
selected.set(4);
selected.set(9);
~~~

Bits at indices `1`, `4`, and `9` are true. Unset indices default to false.

### 8.2 Signature

~~~java
public IntStream stream()
~~~

**Each stream element is the index of a set bit**, not a `true/false` value at every position.

~~~java
int[] indexes = selected.stream().toArray();

System.out.println(Arrays.toString(indexes));
~~~

Result:

~~~text
[1, 4, 9]
~~~

Java does not emit `[false, true, false, false, true, ...]`. `BitSet.stream()` lists only positions where the bit is true.

### 8.3 Result Order

The Javadoc specifies indices are returned **from lowest to highest**.

~~~java
BitSet bits = new BitSet();

bits.set(9);
bits.set(1);
bits.set(4);

System.out.println(Arrays.toString(bits.stream().toArray()));
~~~

The result is still:

~~~text
[1, 4, 9]
~~~

**The order of `set` calls is not the stream order.** Even though you set index 9 first, results are traversed in ascending index order.

### 8.4 cardinality(), length(), and size() Differ

With bits `1`, `4`, `9`:

- `cardinality()` returns `3`: number of true bits.
- `length()` returns `10`: highest set bit index plus one.
- `size()` refers to **the current storage capacity in bits** of the structure, not the count of true bits. It relates to internal storage words and should not be used as cardinality.

Specifically:

~~~java
long count = bits.stream().count();
int setCount = bits.cardinality();
~~~

For a `BitSet` unmodified during the terminal operation, the element count of `bits.stream()` equals `bits.cardinality()` per Javadoc.

**Do not compare `stream().count()` against `bits.length()` to measure "number of true bits"**: the two values measure different quantities.

## 9. IntStream Instead of Stream<Integer>

`BitSet.stream()` returns a **primitive `IntStream`**, not `Stream<Integer>`.

This provides terminal operations operating directly on integers:

~~~java
int[] indexes = bits.stream().toArray();

long selectedCount = bits.stream().count();

int sumOfIndexes = bits.stream().sum();

OptionalInt maxIndex = bits.stream().max();
~~~

Each `bits.stream()` call above creates **a fresh stream** from the existing BitSet. Never reuse an `IntStream` already consumed by a terminal operation.

### Converting to a Boxed Stream When `List<Integer>` Is Needed

~~~java
List<Integer> indexes = bits.stream()
        .boxed()
        .toList();
~~~

`boxed()` converts `IntStream` into `Stream<Integer>`. This boxing step incurs object/memory overhead. If you only need `sum`, `count`, or `max`, staying in a primitive stream is usually more sensible.

### Filtering or Mapping Indices

~~~java
int[] oddIndexes = bits.stream()
        .filter(index -> index % 2 != 0)
        .toArray();

// With bits 1, 4, 9: [1, 9]
~~~

You can also use indices to access data in the same coordinate space:

~~~java
List<String> names = List.of("zero", "one", "two", "three", "four");

BitSet chosen = new BitSet();
chosen.set(1);
chosen.set(4);

List<String> result = chosen.stream()
        .mapToObj(names::get)
        .toList();

// [one, four]
~~~

**Warning:** when using `index -> names.get(index)`, ensure every set bit index falls within `0 .. names.size()-1` and `names` is not mutated to invalidate bounds. `BitSet` does not know the size of the collection you map it onto.

## 10. Late-Binding and the Rule Against Mutating BitSet During Traversal

The Javadoc states the `BitSet.stream()` spliterator is **late-binding**: it binds to the BitSet when the terminal operation starts.

~~~java
BitSet bits = new BitSet();
bits.set(2);

IntStream stream = bits.stream();

// Stream has not been consumed yet.
bits.set(5);

// Observed at terminal execution per the late-binding contract.
int[] indexes = stream.toArray();
~~~

Key point: creating a stream **does not create an immutable snapshot**.

**Stronger constraint:** If the `BitSet` is modified **while the terminal stream operation is executing**, the Javadoc specifies the result is **undefined**. Do not infer from a test on one JDK that it is weakly consistent or automatically thread-safe.

### Wrong Usage: Modifying BitSet Inside a Callback

~~~java
BitSet bits = new BitSet();
bits.set(1);
bits.set(4);

bits.stream().forEach(index -> {
    bits.set(index + 1); // Wrong: mutating source during traversal.
});
~~~

This code is an **example to avoid**. You may observe unexpected results, skipped elements, or apparent correctness by chance on one run; **there is no API guarantee** on the outcome.

### When a Stable Snapshot Is Needed

~~~java
BitSet snapshot = (BitSet) bits.clone();

int[] selectedIndices = snapshot.stream().toArray();
~~~

`clone()` creates a copy of values at copy time subject to the program's thread-safety guarantees. If `bits` is being mutated concurrently without synchronization by another thread **at the exact moment of cloning**, you still lack a guaranteed consistent snapshot.

With data shared across threads, synchronize snapshot creation or use a consistent publish/copy mechanism. Then do not mutate `snapshot` until the stream finishes consuming.

## 11. BitSet.stream and Representing ID Sets

`BitSet` excels when IDs are **non-negative integers** and the index space is reasonably compact. However, do not automatically pick it for every ID set:

- If IDs are extremely sparse with huge values, `BitSet` memory usage can be unreasonable compared to `Set<Integer>`.
- `BitSet` stores no object data associated with each ID; it only stores bit state.
- `BitSet.stream()` does not return insertion order; it returns ascending indices.
- If business logic needs duplicate occurrences, BitSet only models set/unset state, not frequencies.
- `BitSet.stream()` returns `int` indices per Java's BitSet contract; it cannot take a `Long` type argument like a generic stream.

**Selection example:** Marking "processed rows" by index in a table of a few hundred thousand rows fits BitSet well. Storing sparse, negative, or unbounded user IDs usually calls for another collection/hash-based structure.

## 12. JarFile.stream(): Traversing a JAR Archive's Directory

### 12.1 JarFile and JarEntry

`java.util.jar.JarFile` reads a JAR based on the ZIP format and supports JAR features such as manifests and multi-release entries.

~~~java
public Stream<JarEntry> stream()
~~~

**Each element is a `JarEntry`** describing an archive entry, such as:

- `docs/readme.txt`
- `com/example/App.class`
- `META-INF/MANIFEST.MF`
- Directory entries such as `docs/`

`JarFile.stream()` is an **ordered Stream**. The Javadoc specifies entries appear in **the order of the archive's central directory**.

~~~java
try (JarFile jar = new JarFile(jarPath.toFile())) {
    List<String> names = jar.stream()
            .map(JarEntry::getName)
            .toList();

    System.out.println(names);
}
~~~

This is **illustrative code** with `jarPath` as `Path` and the caller handling `IOException`. The list of names depends on the opened JAR's contents; there is no universal stdout across files.

### 12.2 Central Directory Order Differs from Alphabetical Order

Although `JarFile.stream()` is ordered, the Javadoc **does not guarantee that order is alphabetical or by package depth**.

If filenames must be displayed lexicographically:

~~~java
List<String> sorted = jar.stream()
        .filter(entry -> !entry.isDirectory())
        .map(JarEntry::getName)
        .sorted()
        .toList();
~~~

`sorted()` defines a new order by String name, independent of the order entries were written into the archive.

**Do not use `parallel().forEach(System.out::println)` expecting lines in central-directory order.** Parallel `forEach` does not guarantee encounter order for side effects. If ordered output is required, process sequentially or use `forEachOrdered` with awareness of cost and terminal ordering.

### 12.3 Directory Entries vs. File Entries

`JarEntry.isDirectory()` distinguishes directory entries from files:

~~~java
long files = jar.stream()
        .filter(entry -> !entry.isDirectory())
        .count();
~~~

However, **there is no guarantee** every JAR contains directory entries for every path prefix; an archive can contain `docs/readme.txt` without a `docs/` entry. Thus `JarFile.stream()` reflects **entries actually stored in the archive**, not an implicitly synthesized filesystem tree.

A class-file inventory:

~~~java
List<String> classes = jar.stream()
        .filter(entry -> !entry.isDirectory())
        .map(JarEntry::getName)
        .filter(name -> name.endsWith(".class"))
        .sorted()
        .toList();
~~~

This filter merely lists entries ending with `.class`. It **does not load classes, inspect bytecode, verify signatures, or locate Java source files**.

## 13. JarFile.stream Does Not Read byte[] Contents of Every Entry

This is the single biggest misconception about JAR sources:

~~~java
jar.stream().map(JarEntry::getName)
~~~

only reads **entry name metadata**. It does not automatically read or decompress the contents of every file.

To read bytes, access the specific entry:

~~~java
JarEntry entry = jar.getJarEntry("docs/readme.txt");

if (entry != null && !entry.isDirectory()) {
    try (InputStream in = jar.getInputStream(entry)) {
        byte[] bytes = in.readAllBytes();
        // Decode bytes according to the file format's charset/contract.
    }
}
~~~

This snippet requires `JarFile` to still be open, plus imports and `IOException` handling. `InputStream.readAllBytes()` exists since Java 9, so the example requires Java 9+.

**Performance and safety notes:**

- Never call `readAllBytes()` unconditionally on huge or untrusted entries; it can exhaust memory.
- If you only need a name/metadata index, avoid decompressing contents.
- When extracting entries to disk, normalize and validate destination paths to prevent **path traversal / Zip Slip**.
- Enforce limits on total decompressed size, entry count, and individual file size when handling untrusted archives.
- A JAR may contain signed entries; reading `JarEntry` in a stream **does not verify content integrity or certificate chains**.

Do not treat `JarFile.stream()` as a complete security scanner; it is an entry traversal API, while verification/security policies must be implemented in a separate layer.

## 14. JarFile Lifecycle Management: try-with-resources

`JarFile` implements `Closeable/AutoCloseable`, so you can and should use:

~~~java
try (JarFile jar = new JarFile(file)) {
    long count = jar.stream()
            .filter(e -> !e.isDirectory())
            .count();

    System.out.println(count);
}
~~~

Upon leaving `try`, `jar.close()` is invoked, even if code inside the block throws an exception per try-with-resources rules.

### Do Not Close the JAR Before Consuming the Stream

~~~java
Stream<JarEntry> entries;

try (JarFile jar = new JarFile(file)) {
    entries = jar.stream();
}

// Wrong: JarFile is already closed; do not consume stream here.
// entries.forEach(System.out::println);
~~~

Creating a stream inside the block does not keep `JarFile` alive. `JarFile.stream()` can throw `IllegalStateException` if JarFile is closed; lazy operations consuming the stream after the resource closes have no safe foundation.

**Rule:** consume the stream **while JarFile remains open**. If results are needed after closing the archive, materialize them into a List/Map/DTO independent of the open handle:

~~~java
List<String> names;

try (JarFile jar = new JarFile(file)) {
    names = jar.stream()
            .map(JarEntry::getName)
            .toList();
}

// names now holds Strings independent of JarFile.
~~~

Never expose a `JarEntry` or `InputStream` outside an API where callers do not know the owner's lifetime; if unavoidable, document ownership clearly.

### Stream.close Differs from JarFile.close

`Stream` has a `close()` method, but **you must not assume** `jar.stream().close()` closes the `JarFile` that created it. `JarFile` is the owning resource that must be closed via `jar.close()` (typically via try-with-resources).

If a library returns a resource-backed Stream, the API design must make clear **who closes what**. With `JarFile` directly, keeping the handle scoped locally is the simplest and clearest pattern.

## 15. Multi-Release JARs: When stream() Differs from versionedStream()

Modern Java supports **multi-release JARs**, which can contain class/resource variants under `META-INF/versions/{N}/...` to supply versions suited to the runtime.

Two different APIs exist:

| API | Since | Semantics |
| --- | --- | --- |
| `JarFile.stream()` | Java 8 | Traverses physical entries in central-directory order |
| `JarFile.versionedStream()` | Java 10 | Traverses entries resolved for the version configured on the JarFile |

`versionedStream()` can select the latest matching versioned entry according to the multi-release configuration of `JarFile`. If the JAR is not multi-release or not configured for multi-release processing, per Javadoc it returns the same stream contents as `stream()`.

Easy points to confuse:

- `JarFile.stream()` **does not** automatically swap `com/example/A.class` for a runtime-specific version when listing physical entries.
- `JarFile.versionedStream()` behaves differently only when both the JarFile and archive are properly configured for multi-release processing.
- Never see a `META-INF/versions/17` folder and assume the runtime automatically uses that version; verify the **JAR/JDK version and JarFile configuration**.
- If your goal is auditing all physical entries in the archive, `stream()` is usually appropriate.
- If your goal is seeing a logical/versioned view for a properly configured runtime, consider `versionedStream()`.

Signature example (Java 10+):

~~~java
try (JarFile jar = new JarFile(file)) {
    List<String> names = jar.versionedStream()
            .map(JarEntry::getName)
            .toList();
}
~~~

This is illustrative code; do not claim data "automatically picks the right version for the JVM" without checking how `JarFile` was instantiated. Read the Javadoc for the constructor taking `Runtime.Version` when working seriously with multi-release archives.

## 16. Standalone Runnable Java 17+ Program: All Three Sources and a Temporary JAR

The following program **requires no external libraries or pre-built JAR**. It automatically:

1. Splits a string using a precompiled regex.
2. Demonstrates a middle empty token and a dropped trailing empty token.
3. Reads enabled bit indices.
4. Creates a test JAR file in the temporary directory.
5. Traverses entry names and reads bytes of one entry.
6. Closes `JarOutputStream`, `JarFile`, and `InputStream`; deletes the temp file in `finally`.

Create file **`StreamSourcesDemo.java`**:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.BitSet;
import java.util.List;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.jar.JarOutputStream;
import java.util.regex.Pattern;

public class StreamSourcesDemo {

    private static void add(
            JarOutputStream out, String name, String content)
            throws IOException {

        JarEntry entry = new JarEntry(name);
        out.putNextEntry(entry);

        if (!name.endsWith("/")) {
            out.write(content.getBytes(StandardCharsets.UTF_8));
        }

        out.closeEntry();
    }

    public static void main(String[] args) throws IOException {
        Pattern csv = Pattern.compile("\\s*,\\s*");

        List<String> colors = csv
                .splitAsStream("red, green,blue, ")
                .map(String::trim)
                .toList();

        System.out.println("tokens=" + colors);

        List<String> gaps = Pattern.compile(",")
                .splitAsStream("a,,b,")
                .map(s -> "[" + s + "]")
                .toList();

        System.out.println("gaps=" + gaps);

        BitSet bits = new BitSet();
        bits.set(1);
        bits.set(4);
        bits.set(9);

        System.out.println("indices=" +
                Arrays.toString(bits.stream().toArray()));

        System.out.println("cardinality=" + bits.cardinality());

        System.out.println("odd=" +
                Arrays.toString(bits.stream()
                        .filter(i -> i % 2 != 0)
                        .toArray()));

        Path jarPath = Files.createTempFile(
                "stream-sources-", ".jar");

        try {
            try (JarOutputStream out = new JarOutputStream(
                    Files.newOutputStream(jarPath))) {

                add(out, "docs/", "");
                add(out, "docs/readme.txt", "hello");
                add(out, "config/", "");
                add(out, "config/app.properties", "mode=demo");
            }

            try (JarFile jar = new JarFile(jarPath.toFile())) {
                List<String> files = jar.stream()
                        .filter(e -> !e.isDirectory())
                        .map(JarEntry::getName)
                        .sorted()
                        .toList();

                System.out.println("jar-files=" + files);
                System.out.println("jar-file-count=" +
                        files.size());

                JarEntry readme =
                        jar.getJarEntry("docs/readme.txt");

                try (InputStream in = jar.getInputStream(readme)) {
                    System.out.println("readme=" +
                            new String(in.readAllBytes(),
                                    StandardCharsets.UTF_8));
                }
            }

        } finally {
            Files.deleteIfExists(jarPath);
        }
    }
}
~~~

Run with JDK 17+:

~~~bash
javac --release 17 StreamSourcesDemo.java
java StreamSourcesDemo
~~~

**Stdout verified by actual compilation/execution:**

~~~text
tokens=[red, green, blue]
gaps=[[a], [], [b]]
indices=[1, 4, 9]
cardinality=3
odd=[1, 9]
jar-files=[config/app.properties, docs/readme.txt]
jar-file-count=2
readme=hello
~~~

### Detailed Explanation

1. Regex `"\\s*,\\s*"` matches commas along with surrounding whitespace. After splitting, trailing whitespace is consumed by the delimiter or `trim`, and the trailing empty string is dropped, leaving three colors.
2. With `"a,,b,"`, consecutive commas create an empty token **in the middle**, while the trailing comma produces no trailing empty token.
3. `bits.stream()` emits `1`, `4`, `9` in ascending order, independent of the order `set` was called.
4. `cardinality()` is `3` because there are exactly three true bits.
5. Filtering odd **indices** returns `1` and `9`. It does not check "boolean value of odd bits" — every element in the stream already represents a true bit.
6. The temp JAR has two directory entries and two file entries. `filter(!isDirectory())` keeps the two files, then `sorted()` orders names alphabetically.
7. `JarFile.stream()` only lists entries; `jar.getInputStream(readme)` is a **separate** step to read `"hello"`.
8. `main` declares `throws IOException`, cleanly handling checked exceptions from file I/O and JarFile.
9. Resource handles close via `try-with-resources`; `finally` deletes the test file even if an exception occurs. In real applications, if cleanup can also fail, establish an appropriate error-reporting policy.

The example uses `Stream.toList()` (Java 16+) and `InputStream.readAllBytes()` (Java 9+), setting **Java 17+** as the baseline. The three source methods `Pattern.splitAsStream`, `BitSet.stream`, and `JarFile.stream` have existed since Java 8 and remain active.

## 17. When to Use Which Source? Three Practical Scenarios

### 17.1 Splitting Text into Tokens

Example service parsing an options string with multiple delimiters:

~~~java
Pattern separators = Pattern.compile("[,;|]");

List<String> options = separators
        .splitAsStream("fast;safe|portable,small")
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .toList();
~~~

The result is `[fast, safe, portable, small]`. `String.strip` is available since Java 11. This fits when the delimiter has a clear regex, empty tokens carry no special meaning, and no complex quoting exists.

**Do not use it for every grammar-based language**. A dedicated parser is better when data involves escaping, nested structures, or complex tokenization rules.

### 17.2 Extracting Enabled Indices from a Bitmap

Example with positions needing processing:

~~~java
BitSet dirtyIndexes = new BitSet();
dirtyIndexes.set(3);
dirtyIndexes.set(8);

int[] pending = dirtyIndexes.stream().toArray();

// [3, 8]
~~~

Code can then map indices to a **bounds-checked** data table. The advantage is avoiding iterating over false bit positions by emitting a stream element for every slot.

**Do not equate `dirtyIndexes.length()` with pending work count**. Use `cardinality()` or `stream().count()` when counting set bits.

### 17.3 Auditing Classes/Resources Inside a JAR

~~~java
try (JarFile jar = new JarFile(path.toFile())) {
    List<String> classEntries = jar.stream()
            .map(JarEntry::getName)
            .filter(name -> name.endsWith(".class"))
            .sorted()
            .toList();
}
~~~

Results support inventorying, auditing build artifacts, or checking for a specific entry name. However, it does not prove a class is valid, loadable in the current module, or validly signed.

**Especially with multi-release JARs**, physical entry inventory and logical runtime-selected entries can differ. Clarify your goal before choosing `stream()` vs. `versionedStream()`.

## 18. Differences in Lazy Evaluation and Resource Ownership

All three APIs return Streams and obey the **single-use** pipeline rule: a Stream after a terminal operation cannot be arbitrarily consumed a second time. Yet their underlying resources differ:

| Source | Property to protect | How to protect |
| --- | --- | --- |
| `Pattern.splitAsStream` | Mutable `CharSequence` must not change during terminal | Use a `String` snapshot or keep input stable |
| `BitSet.stream` | `BitSet` must not be modified during terminal | Snapshot/synchronize when needed |
| `JarFile.stream` | `JarFile` must stay open during traversal; file handle must close | `try-with-resources` and terminal inside scope |

Wrong example:

~~~java
Stream<JarEntry> stream;

try (JarFile jar = new JarFile(file)) {
    stream = jar.stream();
}

// Jar is already closed: do not consume stream outside scope.
long count = stream.count();
~~~

This snippet is **error-illustration code**, not a program to run. Pipeline laziness makes lifecycle crucial: merely holding a `Stream` object does not mean the underlying data source remains available.

### Do Not Reuse a Consumed Stream

~~~java
IntStream indices = bits.stream();

long count = indices.count();

// Wrong: same stream already consumed.
// int sum = indices.sum();
~~~

If you need two results from the same stable BitSet, call `bits.stream()` **twice** or collect once and compute from the result; if the source is mutable, consistency across two passes also depends on whether anything mutates the source in between.

## 19. Stream Operations and Impact on Ordering

Do not confuse **source order** with **callback execution order in a parallel pipeline**.

- `Pattern.splitAsStream` emits tokens in text order.
- `BitSet.stream` emits indices from lowest to highest.
- `JarFile.stream` is ordered by central directory order.

When running:

~~~java
List<String> out = pattern
        .splitAsStream(text)
        .map(String::toUpperCase)
        .toList();
~~~

an ordered stream and compatible transformations produce results in encounter order. However, if you switch to `parallel()` and call `forEach(System.out::println)`, **print line order is not guaranteed**.

With `JarFile`, do not use parallel processing to perform entry I/O reads through **the same resource owning the file handle** without carefully evaluating thread safety, performance, memory usage, and failure semantics. In particular, never rely on `parallel()` as an automatic way to "read compressed archives faster."

### Short-Circuiting Affects How Much Data Is Read

Example:

~~~java
Optional<String> firstClass = jar.stream()
        .map(JarEntry::getName)
        .filter(name -> name.endsWith(".class"))
        .findFirst();
~~~

The stream can stop upon finding the first class entry in encounter order. If **all** class entries are needed, do not use `findFirst()`. If you only want to check whether at least one entry exists, `anyMatch(...)` expresses that intent clearly.

Never place mandatory side effects in `peek` expecting `count` or `findFirst` to always execute them. The Stream API allows optimizations and short-circuiting within contractual bounds.

## 20. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `Pattern.compile(".")` to split literal dots | Regex `.` matches any character | `Pattern.quote(".")` or proper escaping |
| Treating `splitAsStream` as a full CSV parser | Fails on quoted fields, newlines/escapes | Use a proper CSV parser |
| Expecting trailing empty strings to be kept | Drops trailing empty columns | Pick `Pattern.split(input, -1)` or dedicated parser |
| Removing all empty tokens via `filter` without checking domain | Shifts middle blank columns | Keep empty tokens if meaningful |
| Modifying `StringBuilder` during terminal split | Undefined results | Snapshot to `String` |
| Treating `BitSet.stream()` as `Stream<Boolean>` | Misinterprets elements | Remember it is an `IntStream` of set-bit indices |
| Using `length()` to count true bits | Wrong count | `cardinality()` |
| Using `size()` as set bit count | Confuses capacity | `cardinality()` |
| Mutating BitSet inside callback / during terminal | Undefined results | Keep immutable/snapshot during traversal |
| Using BitSet index to access List without bounds checks | Risk of `IndexOutOfBoundsException` | Synchronize index range with collection |
| Forgetting `isDirectory()` when counting JAR files | Counts directory entries too | Filter before counting |
| Treating `JarFile.stream()` as a stream of byte arrays | Does not read file contents as expected | Use `getInputStream(entry)` separately |
| Closing JarFile before consuming stream | Resource already closed | Consume stream inside `try` |
| Closing only Stream without closing JarFile | Leaks file handle | Close JarFile via try-with-resources |
| Treating JarFile stream order as alphabetical | Listing is in unexpected order | `sorted()` when needed |
| Treating `stream()` and `versionedStream()` as identical on all multi-release JARs | Confuses physical/logical views | Check JarFile config and JDK version |
| `readAllBytes()` on every entry of an untrusted JAR | Memory/zip-bomb risk | Cap sizes, stream bytes safely |
| Extracting entries directly by name without path checks | Path traversal | Normalize/validate destination paths |
| Reusing a stream after a terminal operation | `IllegalStateException` or stream misuse | Create a fresh stream while source is valid |

## 21. Quick Q&A

**Q:** Does `Pattern.splitAsStream("a,b")` return an array or a Stream?

**A:** `Stream<String>`. To get an array, use `toArray(String[]::new)`. For a List, use `toList()` on Java 16+.

**Q:** Why does `splitAsStream("a,b,")` have no trailing empty token?

**A:** The Javadoc specifies trailing empty strings are discarded, unlike `Pattern.split(input, -1)`.

**Q:** Can regex `,` properly split all CSV data?

**A:** No if fields are quoted and contain commas inside fields; use a CSV format parser.

**Q:** Does `BitSet.stream()` return `true` and `false`?

**A:** No. It returns **the indices of true bits** as an `IntStream`.

**Q:** Does `bits.stream().count()` equal `bits.length()`?

**A:** Not in general. `count` equals the number of set bits, i.e., `cardinality()`, when the source is stable.

**Q:** Can BitSet change between creating the Stream and running the terminal operation?

**A:** It uses late-binding; do not treat the stream as a snapshot. What must especially be avoided is **modifying BitSet while the terminal operation is running**, as results are undefined.

**Q:** Does JarFile.stream return loaded Java classes?

**A:** No. It returns `JarEntry` objects in the archive, which may include `.class` files, resources, and directory entries. It does not load classes.

**Q:** Does JarFile's Stream close the JAR automatically?

**A:** Do not assume so. Close the owning `JarFile` resource using `try-with-resources`.

**Q:** To list classes for the runtime from a multi-release JAR, should you always use `stream()`?

**A:** No. `stream()` lists physical entries; `versionedStream()` can fit a logical versioned view when JarFile is configured properly for multi-release.

## 22. Practice Exercises

**Exercise 1 — Split on the right delimiter.** Split `"api.example.com"` on a literal dot using `Pattern.quote(".")`. Expected result: `[api, example, com]`.

**Exercise 2 — Empty tokens.** Given `"x,,y,"`, use `Pattern.compile(",").splitAsStream(...)`. Predict the tokens and explain why the trailing token does not appear.

**Exercise 3 — Keeping empty columns.** Use `Pattern.split(text, -1)` to keep trailing empty fields of `"x,y,"`. Compare with `splitAsStream`.

**Exercise 4 — Zero-width regex.** With `Pattern.compile("(?=a)")` and input `"abc"`, explain why there is no leading empty token.

**Exercise 5 — Mutable input.** Write an example passing a `StringBuilder` as `CharSequence` to `splitAsStream`. Why must it not be modified during the terminal operation? Rewrite using a `toString()` snapshot.

**Exercise 6 — Bit indices.** Create a `BitSet` and set indices `0`, `3`, `8`. Print `bits.stream().toArray()` and `bits.cardinality()`. Explain the difference between element count and `length()`.

**Exercise 7 — Mapping indices to objects.** Given `List<String> students` and `BitSet selected`, write `selected.stream().mapToObj(students::get).toList()`, while ensuring all indices stay within valid bounds.

**Exercise 8 — Non-interference.** Write an intentionally broken snippet modifying `BitSet` inside `forEach`, then fix it with clone/snapshot and separate the update step after traversal.

**Exercise 9 — JAR inventory.** Use `JarFile.stream` to obtain a List of entry names ending in `.class` in lexicographical order, without reading bytes if only names are needed.

**Exercise 10 — Resource scope.** Create a temp JAR using `try-with-resources` for both `JarOutputStream` and `JarFile`. Why must `jar.stream()` be consumed while JarFile is open?

**Exercise 11 — Multi-release.** Describe a scenario where `JarFile.stream()` and `JarFile.versionedStream()` can differ. Why does configuring versioned processing matter?

**Exercise 12 — Secure design.** A service accepts user-uploaded JARs and extracts resources. Identify at least four checks beyond calling `JarFile.stream()`: size limits, entry path validation, resource closing, and format/trust policy verification.

## 23. Key Takeaways

- **`Pattern.splitAsStream`** splits a `CharSequence` by regex into a `Stream<String>`. It preserves token order, drops trailing empty strings, distinguishes leading positive-width vs. zero-width matches, and does not perform complex CSV parsing.
- **`BitSet.stream`** returns an `IntStream` of **set-bit indices in ascending order**. Element count equals `cardinality()` when the source is stable; the stream is late-binding and BitSet must not be mutated during a terminal operation.
- **`JarFile.stream`** returns an ordered `Stream<JarEntry>` in **central-directory order**, not byte contents or loaded Java classes. Filter `isDirectory` if only file entries are wanted.
- **`JarFile` owns an open resource**; use `try-with-resources` and consume the Stream while the archive is open. To read contents, call `getInputStream` separately and close that stream.
- **`JarFile.versionedStream` (Java 10+)** targets a versioned view when a multi-release JAR is appropriately configured; it is not identical to the physical stream in all cases.
- All three source methods have existed since Java 8 and **remain valid APIs in modern Java**; the main program selects Java 17+ to use `Stream.toList()` and `InputStream.readAllBytes()`.

## 24. Official Documentation

1. Java SE 26 Javadoc — `Pattern.splitAsStream(CharSequence)`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/regex/Pattern.html#splitAsStream(java.lang.CharSequence)
2. Java SE 26 Javadoc — `BitSet.stream()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/BitSet.html#stream()
3. Java SE 26 Javadoc — `JarFile.stream()`, `JarFile.versionedStream()`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/jar/JarFile.html
4. Java SE 17 Javadoc — `Pattern`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/regex/Pattern.html
5. Java SE 17 Javadoc — `BitSet`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/BitSet.html
6. Java SE 17 Javadoc — `JarFile` and `JarEntry`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarFile.html
7. Java SE 17 Javadoc — `IntStream` and `Stream`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/IntStream.html and https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/stream/Stream.html
8. Java SE 25 JAR File Specification — multi-release JAR section: https://docs.oracle.com/en/java/javase/25/docs/specs/jar/jar.html
9. Java SE 17 Javadoc — `JarOutputStream`: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/jar/JarOutputStream.html

When picking a Stream source, do not just look at the method name `stream()`. Always ask: **what does each element represent, can the source mutate, what is the encounter order, and who is responsible for closing resources?** Those questions determine how to use `Pattern.splitAsStream`, `BitSet.stream`, and `JarFile.stream` accurately, safely, and maintainably.
