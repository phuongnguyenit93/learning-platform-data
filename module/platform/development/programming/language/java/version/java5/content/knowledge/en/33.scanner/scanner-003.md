# Specifying Character Encodings When Reading Input

`Scanner` reads data from a file, `InputStream`, or channel in two stages: decoding bytes into characters, then splitting characters into tokens according to a delimiter. The charset determines which bytes correspond to which characters; it does not determine whether tokens are split by spaces, commas, or another expression.

When the input source is byte data, choose the charset according to the file or protocol contract. For UTF-8 text, use an explicit UTF-8 charset so results do not depend on the host machine's configuration. When the source is already a `Reader` or another `Readable`, the data has already been decoded beforehand; `Scanner` does not accept an additional charset for character-based sources.

## 1. Charset Sits at the Byte-and-Character Boundary

Text files and network streams typically provide bytes. Java needs a charset to decode those bytes into Unicode characters:

```text
File / InputStream / byte channel
              |
              v
        Charset decoder
              |
              v
       Reader / characters
              |
              v
           Scanner
              |
              v
       Tokens / values
```

The last two steps have distinct responsibilities:

- **Decoding:** converting bytes into characters according to a charset, such as UTF-8.
- **Tokenization:** splitting the character sequence into tokens according to a delimiter, defaulting to whitespace.

For example, a UTF-8 string containing `Hồ Chí Minh` must be decoded properly before `Scanner` extracts tokens. If the wrong charset is used, tokens may contain corrupted or replacement characters; changing the delimiter will not fix a decoding error.

## 2. Scanner Constructors Accepting a Charset

`Scanner` has constructors for byte sources and for character sources. For byte sources, you can specify the charset directly:

| Source | Constructor with charset | Version |
| --- | --- | --- |
| `File` | `Scanner(File, String charsetName)` | Java 5 |
| `InputStream` | `Scanner(InputStream, String charsetName)` | Java 5 |
| `ReadableByteChannel` | `Scanner(ReadableByteChannel, String charsetName)` | Java 5 |
| `Path` | `Scanner(Path, String charsetName)` | Java 7 |
| `File`, `InputStream`, `Path`, `ReadableByteChannel` | Overloads accepting `Charset` | Java 10 |

The overloads accepting `String charsetName` remain valid APIs. In modern code, the overloads accepting `Charset` have the advantage of clear typing and avoiding misspelled charset names.

Example using `File` and a charset name:

```java
File inputFile = new File("customers.txt");
Scanner scanner = new Scanner(inputFile, "UTF-8");
try {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        process(line);
    }
} finally {
    scanner.close();
}
```

This constructor has existed since Java 5 and can still be used when a project must maintain an older baseline. For new projects, prefer the overload accepting `Charset` if the target runtime supports it.

## 3. Using Charset and StandardCharsets in Modern Java

`Charset` represents a character encoding. `StandardCharsets` provides constants for standard charsets such as UTF-8, UTF-16, UTF-16BE, and UTF-16LE; this class has been available since Java 7. For new text files and modern protocols, UTF-8 is usually the appropriate default choice when the specification does not mandate another encoding.

On Java 10 and above, you can pass `Charset` directly to `Scanner`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

Path path = Paths.get("customers.txt");

try (Scanner scanner =
        new Scanner(path, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        process(line);
    }
}
```

The code snippet uses:

- `Path` and `Paths` from Java 7.
- `StandardCharsets.UTF_8` from Java 7.
- try-with-resources from Java 7.
- The `Scanner(Path, Charset)` constructor from Java 10.

If the runtime is Java 7 through Java 9, use `Scanner(Path, StandardCharsets.UTF_8.name())`. If the baseline is Java 5 or Java 6, use the constructor accepting a charset name with `File` or `InputStream`, such as `"UTF-8"`.

### 3.1. Reading from InputStream

For non-file byte sources, specify the charset similarly:

```java
InputStream input = openRemoteData();

try (Scanner scanner =
        new Scanner(input, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
}
```

The constructor accepting `Charset` in this example requires Java 10+. On Java 5 through Java 9, use `new Scanner(input, "UTF-8")`.

If the stream is managed by another component, agree on resource ownership. `Scanner.close()` closes the underlying source if it is closeable; do not close a scanner wrapping `System.in` or a shared stream when the application still needs to keep reading.

## 4. Sources Already in Characters Do Not Choose a Charset in Scanner

The `Scanner(Readable)` and `Scanner(String)` constructors accept data that is already in character form. The charset must be selected at the step that creates the `Reader` or the earlier decoding step:

```java
Reader reader = new InputStreamReader(
        inputStream, StandardCharsets.UTF_8);

Scanner scanner = new Scanner(reader);
```

Here `InputStreamReader` is responsible for decoding bytes as UTF-8; `Scanner` only reads characters and extracts tokens. There is no `Scanner(Reader, Charset)` constructor because `Reader` already provides characters.

Similarly:

```java
String text = "Hồ Chí Minh, Việt Nam";
Scanner scanner = new Scanner(text);
```

A `String` in Java is already a sequence of UTF-16 code units in memory. You cannot change Scanner's charset to alter how this string is interpreted; charset only matters when converting between bytes and characters.

## 5. Do Not Rely on the Default Charset When the Data Format Is Specified

Constructors that do not accept a charset, such as `Scanner(File)` or `Scanner(InputStream)`, use the JVM's default charset. The default charset can differ across environments or runtime versions:

- Before Java 18, the default charset typically depended on the operating system environment and JVM configuration.
- Since Java 18, UTF-8 is the default charset in standard configurations following the JDK's standardization change; compatibility modes or runtime configuration can still affect behavior.
- File/protocol data with a specified charset should be read using an explicit charset, not relying on the machine's default.

Example prone to environment dependence:

```java
Scanner scanner = new Scanner(new File("customers.txt"));
```

If the file is always created in UTF-8, specify it explicitly:

```java
Scanner scanner = new Scanner(
        new File("customers.txt"),
        StandardCharsets.UTF_8);
```

The second example uses the `File, Charset` overload from Java 10. With a lower baseline, use `"UTF-8"` with the overload accepting a charset name.

`Charset.defaultCharset()` is useful when an application genuinely intends to follow the environment's default charset, such as reading interactive input defined by the deployment environment. Do not use it for data formats that need to be exchanged reliably across multiple machines.

## 6. Choosing the Charset According to the Data Contract

The charset must match how the data was encoded on the producing side:

| Data type | How to choose charset |
| --- | --- |
| UTF-8 file created by the application | Use explicit UTF-8 |
| Protocol text payload | Follow the charset specified by the protocol or header |
| File exported by another system | Determine encoding from the file specification or metadata |
| InputStream from an API that already returns a `Reader` | Charset was already chosen at the Reader-creation layer |
| Existing `String` content inside the JVM | No need to choose a charset in Scanner |
| Environment-dependent interactive input | Only use the default charset if the input contract specifies it |

Do not guess a charset solely from the text language or file extension. Two files with the `.txt` extension can use different encodings. If the data source does not declare a charset, coordinate with the producer or add metadata; guessing encodings can cause hard-to-detect bugs.

## 7. Charset and Delimiter Are Independent Configurations

After bytes are decoded into characters, `Scanner` applies the delimiter to split tokens. By default, the delimiter is whitespace:

```java
String data = "An 25\nBinh 31";
Scanner scanner = new Scanner(data);

while (scanner.hasNext()) {
    String token = scanner.next();
    System.out.println(token);
}
```

Charset does not change the delimiter. Conversely, `useDelimiter()` cannot fix characters that were decoded incorrectly:

```java
Scanner scanner = new Scanner(input, StandardCharsets.UTF_8);
scanner.useDelimiter(",");
```

In the example, UTF-8 determines how bytes are read; the comma determines token boundaries. `useLocale()` in turn affects how numbers and locale-sensitive values are parsed, without changing the charset.

## 8. When Should You Create a Reader Before Scanner?

Create a `Reader` first and pass it to `Scanner` when you need finer-grained decoding control than Scanner's constructors offer, or when another layer is already responsible for opening and configuring the stream:

```java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

Reader reader = new InputStreamReader(inputStream, decoder);
Scanner scanner = new Scanner(reader);
```

The example configures the decoder to report errors when encountering invalid byte sequences or unmappable characters. This is the right choice when data must be strictly validated rather than accepting replacement characters.

Using a Scanner constructor directly with a charset is more convenient, but it provides no parameters to separately configure malformed/unmappable input behavior. When strict decoding is required, create a `CharsetDecoder` and `Reader` first.

One important detail: `Scanner` records an `IOException` from the underlying source rather than always throwing that exception directly out of token-reading methods. After reading finishes, check `ioException()` to detect decoding or I/O errors:

```java
try (Scanner scanner = new Scanner(reader)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    IOException readFailure = scanner.ioException();
    if (readFailure != null) {
        throw readFailure;
    }
}
```

This snippet requires importing `java.io.IOException`. If you ignore `ioException()`, the application may misinterpret reading stopping early due to a decoding error as the file ending normally.

### 8.1. Handling Invalid Bytes

An invalid byte sequence under the chosen charset can lead to replacement characters in a read path using a decoder with the replacement action. This can allow the program to still read tokens while their content has been altered.

For critical data such as identifiers, signatures, financial data, or schema-bound exchange files:

- Choose the exact charset per the contract.
- Consider a decoder with `CodingErrorAction.REPORT`.
- Detect and report decoding errors instead of silently accepting replacement characters.
- Do not try multiple charsets one after another and pick the result that "looks right" if data integrity is required.

## 9. BOM and Leading Characters in Files

Some files have a byte order mark (BOM) at the beginning. With UTF-8, a BOM is a leading byte sequence that can be decoded into the character U+FEFF. Do not assume that `Scanner` automatically strips a BOM from the first token.

If the file format permits a UTF-8 BOM, handle it explicitly at the reading boundary:

```java
String firstToken = scanner.next();
if (!firstToken.isEmpty() && firstToken.charAt(0) == '\uFEFF') {
    firstToken = firstToken.substring(1);
}
```

This illustration only handles the first token when the BOM is decoded as the first character of the token. For line-structured or header-based files, you can read the first line and strip a leading BOM before parsing. If the format specifies no BOM, reject or record the contract violation rather than silently fixing it.

## 10. Managing Read Source Lifecycle

`Scanner` can close the underlying source when `close()` is called. Distinguish between method-owned sources and shared sources:

```java
Path path = Paths.get("input.txt");
try (Scanner scanner =
        new Scanner(path, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
}
```

This is a case where the scanner opens the file and owns the resource, so try-with-resources is appropriate.

For `System.in`, the scanner typically lives for the application's lifecycle:

```java
Scanner console = new Scanner(System.in, StandardCharsets.UTF_8);
String command = console.nextLine();
dispatch(command);
// Không đóng console ở đây nếu ứng dụng còn cần System.in.
```

Do not create multiple independent `Scanner` instances reading the same `InputStream`. Scanner may read ahead for tokenization; multiple readers consuming one source will cause data to be stolen from one another or make read ordering unpredictable.

## 11. Scanner or BufferedReader?

`Scanner` is convenient when you need tokens, numbers, delimiters, and `hasNext...()` checks. If you only read large text line by line, `BufferedReader` is usually simpler and more suitable:

| Need | Choice |
| --- | --- |
| Split tokens by whitespace or delimiter | `Scanner` |
| Parse int, long, double directly from tokens | `Scanner` |
| Read line by line for custom parsing | `BufferedReader` |
| Read a UTF-8 file into lines with explicit charset | `Files.newBufferedReader(path, UTF_8)` |
| Control malformed-input decoder behavior | `InputStreamReader` with `CharsetDecoder` |

Example reading lines with `Files.newBufferedReader()`:

```java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

Do not pick `Scanner` merely because it can read any source. Choose based on how the application needs to consume data; both approaches require an appropriate charset when the source is bytes.

## 12. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using `Scanner(File)` for a file with a known encoding | Result depends on the default charset | Pass an explicit charset |
| Thinking `useDelimiter()` fixes Vietnamese character errors | Delimiter only splits characters after decoding | Fix the charset at the byte source |
| Passing a charset to `Scanner(Reader)` | No such overload exists; Reader already decodes | Choose the charset when creating the Reader |
| Using an incorrect charset name | Constructor may throw an error when creating Scanner | Use `StandardCharsets` or a verified standard name |
| Thinking Java 18 defaulting to UTF-8 removes the need to specify it | Files with their own contract can still differ from the default charset | Read according to the specified encoding |
| Ignoring BOM | First token/header may start with U+FEFF | Handle BOM according to file format |
| Accepting invalid bytes without checking | Replacement characters can silently corrupt data | Use a `REPORT` decoder and check `ioException()` when strict validation is needed |
| Closing Scanner wrapping `System.in` too early | Closes standard input as well | Manage ownership and only close when no longer used |
| Multiple Scanners reading the same stream | Scanners may read ahead and steal data from each other | A single reader owns the stream |
| Using Scanner on large files just to read lines | Unnecessary tokenization overhead | Consider `BufferedReader` |
| Confusing charset with locale | Decimal numbers may fail to parse even though text decoding is right | Choose charset and locale independently |

## 13. Practice Exercises

### Exercise 1 — UTF-8 File

A file is specified as UTF-8. Should you use `new Scanner(file)` or a constructor with a charset?

**Answer:** use a constructor with a charset, such as `new Scanner(file, "UTF-8")` on Java 5+ or the overload accepting `StandardCharsets.UTF_8` from Java 10. This keeps reading consistent with the file contract.

### Exercise 2 — Already-Decoded Reader

An `InputStreamReader` was created with UTF-8. Do you need to pass the charset again to `new Scanner(reader)`?

**Answer:** no. The Reader already provides characters; Scanner only tokenizes that content.

### Exercise 3 — Vietnamese Character Errors

A file displays `Hồ Chí Minh` as corrupted characters. Does changing the delimiter from whitespace to a comma fix it?

**Answer:** no. That is a decoding error; you must determine the actual charset and select the right charset when opening the byte source.

### Exercise 4 — Java 5 and Modern Java

A project compiling on Java 5 needs to specify UTF-8 for a file. Can `StandardCharsets.UTF_8` be used?

**Answer:** no, `StandardCharsets` was only added in Java 7. Use an overload accepting a charset name such as `new Scanner(file, "UTF-8")`. On Java 10+, you can use an overload accepting `Charset`.

### Exercise 5 — Invalid Byte Sequence

An application needs to reject files containing invalid UTF-8 byte sequences. Is a Scanner constructor accepting a charset enough to configure `CodingErrorAction.REPORT`?

**Answer:** there is no decoder parameter in that constructor. Create a `CharsetDecoder` with `REPORT`, wrap the byte source with `InputStreamReader`, and pass the Reader into Scanner.

### Exercise 6 — BOM

The first token of a UTF-8 file has the U+FEFF character before the column name. Why must it be handled?

**Answer:** the BOM can be decoded as the first character of the token; Scanner should not be assumed to strip it automatically. Handle it at the start of the file per the format specification.

### Exercise 7 — Scanner or BufferedReader

A very large file only needs to be read line by line and have each whole line passed to another parser. Which choice is usually more suitable?

**Answer:** `BufferedReader` is usually simpler because tokenization is not needed. Still specify the charset when opening the reader, such as `Files.newBufferedReader(path, StandardCharsets.UTF_8)`.

## Key Takeaways

- Charset decodes bytes into characters; Scanner's delimiter splits characters into tokens. These are two independent configurations.
- For `File`, `InputStream`, or byte channels, select the charset per the data contract; avoid relying on the default charset.
- Constructors accepting a charset name exist since Java 5; `StandardCharsets` exists since Java 7; Scanner overloads accepting `Charset` exist since Java 10.
- `Scanner(Readable)` and `Scanner(String)` receive existing characters, so the charset must be chosen at the Reader-creation layer or earlier.
- Since Java 18, UTF-8 is the default charset in standard configurations; you should still specify the encoding explicitly for files and protocols.
- If invalid byte sequences must be rejected, create a `CharsetDecoder` with `CodingErrorAction.REPORT` and wrap it in a Reader.
- Handle BOMs according to the file format; do not assume Scanner removes BOMs automatically.
- `Scanner.close()` can close the underlying source; manage ownership, especially for `System.in` and shared streams.
- Use Scanner for tokenization; consider BufferedReader when only line reading or large-file processing is needed.
