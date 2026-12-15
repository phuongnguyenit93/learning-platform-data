# Properties.load(Reader) and store(Writer): Controlling Charset via Reader and Writer

## 1. Reading and Writing Properties Through Character Streams

`java.util.Properties` stores key–value pairs as `String`s. When working with files, an application must convert between bytes on disk and characters in Java. The `load(Reader)` and `store(Writer, String)` API pair lets you control this conversion step through the `Reader` and `Writer` passed by the application.

- `Reader` has already decoded bytes into characters using the charset chosen when the reader was created.
- `Properties.load(Reader)` parses those characters according to properties file syntax.
- `Properties.store(Writer, String)` writes properties syntax to a character stream.
- `Writer` encodes characters into bytes using the charset chosen when the writer was created.

````text
Reading a UTF-8 file
  File bytes
      |
      | Reader / UTF-8 decoder
      v
  Unicode characters
      |
      | Properties.load(Reader)
      v
  Properties (String -> String)

Writing a UTF-8 file
  Properties
      |
      | Properties.store(Writer, comments)
      v
  Properties characters
      |
      | Writer / UTF-8 encoder
      v
  UTF-8 file bytes
````

Key point: `Properties` does not auto-detect charsets and does not call `Charset.defaultCharset()` when given a `Reader` or `Writer`. The charset is already decided at the layer that creates the Reader/Writer. Consequently, an application can read and write `.properties` files directly in UTF-8, even when the JVM's default charset setting differs.

## 2. The Two Character-Based Overloads

Main methods:

````java
void load(Reader reader) throws IOException
void store(Writer writer, String comments) throws IOException
````

| Method | Input / Output | Charset Responsibility |
| --- | --- | --- |
| `load(Reader)` | Characters from `Reader` | Reader has already decoded; Properties only parses characters |
| `store(Writer, comments)` | Characters written to `Writer` | Writer will encode using its configured charset |

The Reader/Writer overloads have existed since Java 6 and remain current APIs on modern JDKs. They fit scenarios where an application needs to work with UTF-8 files or another charset under an explicit contract.

There is no `Charset` parameter on these two methods because they accept character objects. To select UTF-8, specify it where the Reader/Writer is created:

````java
Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8);
````

Or with an arbitrary byte stream:

````java
Reader reader = new InputStreamReader(input, StandardCharsets.UTF_8);
Writer writer = new OutputStreamWriter(output, StandardCharsets.UTF_8);
````

## 3. Distinguishing from load(InputStream) and store(OutputStream)

The byte API pair is still supported, but carries its own encoding contract: `load(InputStream)` and `store(OutputStream, String)` use ISO-8859-1. The Reader/Writer pair operates on characters and lets the Reader/Writer decide the encoding.

| API | Unit Received / Sent | Encoding |
| --- | --- | --- |
| `load(InputStream)` | Bytes | ISO-8859-1 per API contract |
| `store(OutputStream, comments)` | Bytes | ISO-8859-1; characters outside the specified range are written with Unicode escapes |
| `load(Reader)` | Characters | According to the charset the Reader used to decode |
| `store(Writer, comments)` | Characters | According to the charset the Writer uses to encode |

JEP 400 sets UTF-8 as the standard default charset of Java SE starting in Java 18. That change neither switches `load(InputStream)` to UTF-8 nor makes `load(Reader)` automatically pick UTF-8. For Reader/Writer, the charset is decided when constructing those objects; for Properties' InputStream/OutputStream pair, ISO-8859-1 remains the contract.

For example, if a `.properties` file contains literal Unicode and was saved in UTF-8, reading it with `load(InputStream)` interprets each byte as Latin-1 and can produce mojibake. Create a UTF-8 Reader and call `load(Reader)`.

## 4. Reading a UTF-8 File with Files.newBufferedReader

This is the common approach when the file has a path:

````java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Path configPath = Path.of("application.properties");
Properties properties = new Properties();

try (Reader reader =
        Files.newBufferedReader(configPath, StandardCharsets.UTF_8)) {
    properties.load(reader);
}

String greeting = properties.getProperty("greeting", "Hello");
System.out.println(greeting);
````

`Files.newBufferedReader(path, charset)` creates a Reader that decodes with the specified charset. `Properties.load(reader)` receives Unicode characters and parses the properties content. This example does not depend on the JVM's default charset.

`Files.newBufferedReader(path)` without a charset also has the Files API's own UTF-8 contract. Even so, passing `StandardCharsets.UTF_8` explicitly helps code readers identify the file format right at the open site.

### 4.1. Reading from an InputStream with InputStreamReader

If the source is not a file—such as data received from a socket or resource—create the Reader directly:

````java
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties properties = new Properties();

try (InputStreamReader reader =
        new InputStreamReader(obtainInputStream(), StandardCharsets.UTF_8)) {
    properties.load(reader);
}
````

`InputStreamReader` is responsible for decoding UTF-8 bytes. `Properties` does not know whether the underlying source is a file, socket, or resource; it simply reads characters from the Reader.

If a Reader is already passed in from another layer, do not wrap it in another `InputStreamReader`. Pick a single place responsible for decoding and agree on who owns and closes the reader.

## 5. Writing a UTF-8 File with Files.newBufferedWriter

To write literal Unicode into a UTF-8 file, create a Writer with the corresponding charset:

````java
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();
properties.setProperty("language", "vi");
properties.setProperty("greeting", "Tiếng Việt 🌍");
properties.setProperty("currency", "€");

Path configPath = Path.of("application.properties");

try (Writer writer =
        Files.newBufferedWriter(configPath, StandardCharsets.UTF_8)) {
    properties.store(writer, "Application settings");
}
````

`Properties.store(Writer, comments)` writes the properties characters to the Writer. The UTF-8 Writer converts those characters into UTF-8 bytes. Vietnamese values and emojis can be written directly without converting everything into `\uXXXX`.

`Files.newBufferedWriter(path, charset)` without an `OpenOption` creates the file if absent and truncates an existing file before writing. If old content must be preserved or appended to, specify appropriate options when opening the Writer.

### 5.1. Writing Through OutputStreamWriter

When the application already has an `OutputStream`, create a Writer as follows:

````java
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties properties = new Properties();
properties.setProperty("message", "Đã sẵn sàng");

try (OutputStreamWriter writer =
        new OutputStreamWriter(obtainOutputStream(), StandardCharsets.UTF_8)) {
    properties.store(writer, "UTF-8 properties");
}
````

The charset belongs to `OutputStreamWriter`. `store(Writer, ...)` only writes characters and does not add another encoding layer.

## 6. Literal Unicode vs. Unicode Escapes in Properties Files

The properties format supports escapes to represent special characters. When using a UTF-8 Reader/Writer, Unicode characters can be stored directly:

````properties
language=vi
greeting=Tiếng Việt
currency=€
planet=🌍
````

After reading with a UTF-8 Reader and calling `load(Reader)`, the values are restored to their corresponding Unicode characters.

The format also supports Unicode escapes of the form `\uXXXX`:

````properties
language=vi
greeting=Ti\u1EBFng Vi\u1EC7t
currency=\u20AC
````

`load(Reader)` still processes Unicode escapes after the Reader decodes bytes. Therefore, the following two forms can yield the same value:

- Literal Unicode characters decoded by the UTF-8 Reader.
- `\uXXXX` escape sequences interpreted by the Properties parser.

Do not confuse Unicode escapes in properties files with escapes in Java source code. Properties syntax allows only one `u` and exactly four hex digits per code unit.

### 6.1. Non-BMP Characters

Characters such as `🌍` have a code point above `U+FFFF`, represented in UTF-16 as a surrogate pair. When using a UTF-8 Reader/Writer, the character can be passed directly. If represented via Unicode escapes, two escapes corresponding to the two surrogate code units are required.

Do not write custom escaping algorithms per `char` without handling surrogate pairs properly. To store literal Unicode, a UTF-8 Reader/Writer is usually more readable and less error-prone.

## 7. Reader/Writer Does Not Bypass Properties Syntax

Switching to Reader/Writer only changes the charset layer; properties syntax still applies. Key rules:

- Blank lines are ignored.
- Comment lines begin with `#` or `!` as the first non-whitespace character.
- A key ends at the first unescaped `=`, `:`, or whitespace.
- After the key, whitespace is skipped; a subsequent `=` or `:` is also skipped.
- The remainder of the line is the value; if nothing remains, the value is an empty string.
- A logical line can span multiple natural lines using a `\` at the end of the line with an odd number of consecutive backslashes.

For example, the following three lines all describe the same key/value pair:

````properties
Truth = Beauty
Truth:Beauty
Truth                    :Beauty
````

The result is key `Truth`, value `Beauty`.

### 7.1. Line Continuation

````properties
message=Java Properties can \
        join content across multiple lines \
        within a single value
````

The trailing `\`, line terminator, and leading whitespace on the next line are stripped when joining. If a space is needed in the value, place a space before `\`:

````properties
message=Java Properties can \
        join content
````

The loaded value has one space between `can` and `join`.

### 7.2. Escaping Special Characters

Common escapes:

| Escape | Value After Loading |
| --- | --- |
| `\t` | Tab |
| `\n` | Line feed |
| `\r` | Carriage return |
| `\f` | Form feed |
| `\\` | Backslash |
| `\uXXXX` | UTF-16 code unit |

`=`, `:`, `#`, `!`, and spaces in keys/values follow specific rules. `store(Writer, ...)` automatically escapes required characters so data can be read back reliably.

Note that Properties syntax is not identical to Java string literals: `\b` does not represent backspace; octal escapes are not recognized; a backslash before an invalid escape may be dropped rather than causing an error.

## 8. What store(Writer) Writes and How It Escapes

`store(Writer, comments)` writes a format suitable for reading back with `load(Reader)`. It writes one entry per line, consisting of the key, `=`, and then the value.

Some escaping rules to remember:

- All spaces in keys are written preceded by `\`.
- Leading spaces in values are escaped; spaces in the middle or at the end of a value do not need escaping under this rule.
- `#`, `!`, `=`, and `:` in keys/values are escaped with `\`.
- Unicode characters are not forced into `\uXXXX` merely for being non-ASCII; the underlying Writer receives characters and decides how to encode them.
- Comments are not entries; comments are written as lines starting with `#`.

Example with a UTF-8 Writer:

````java
Properties properties = new Properties();
properties.setProperty("tên hiển thị", "  Nguyễn An");
properties.setProperty("endpoint", "https://example.test/a=b");
properties.setProperty("greeting", "Xin chào");

try (Writer writer =
        Files.newBufferedWriter(Path.of("settings.properties"),
                StandardCharsets.UTF_8)) {
    properties.store(writer, "Cấu hình tiếng Việt");
}
````

The output file is UTF-8 text. Spaces in keys, leading spaces in values, and `=` in values are escaped per properties syntax; Vietnamese text is written directly according to the Writer's encoding.

`store(Writer, ...)` also writes a default timestamp comment at the top of the file. Consequently, files generated at two different times may differ in the comment line even when the entries are identical. When testing, compare `Properties` after loading or ignore comments rather than assuming all file bytes are always identical.

## 9. Reader and Writer Lifecycle

`Properties.load(Reader)` and `Properties.store(Writer, comments)` **do not close** the passed-in Reader/Writer.

- `load(Reader)` reads data but leaves the Reader open.
- `store(Writer, comments)` flushes the Writer after writing finishes but leaves the Writer open.
- The caller is responsible for closing resources it opened.

Typical pattern:

````java
try (Reader reader =
        Files.newBufferedReader(inputPath, StandardCharsets.UTF_8)) {
    properties.load(reader);
}

try (Writer writer =
        Files.newBufferedWriter(outputPath, StandardCharsets.UTF_8)) {
    properties.store(writer, "Application settings");
}
````

There is no need to call `reader.close()` or `writer.close()` again inside the block. Try-with-resources ensures resources are closed upon exiting the block, even if an exception occurs.

If a Reader/Writer was passed in from another layer, agree on ownership before closing. Closing wrappers like `BufferedReader` or `BufferedWriter` also closes the underlying resource.

### 9.1. Flush Does Not Replace Close

`store(Writer, ...)` flushes after writing entries. Flushing pushes buffered data down to the underlying Writer layer, but does not release file handles and does not guarantee data has been physically synced to storage media.

`close()` completes the Writer's lifecycle and releases resources. When using try-with-resources, there is no need to call flush right before close in ordinary cases.

## 10. Handling Errors When Reading

`load(Reader)` can throw:

| Exception | Cause |
| --- | --- |
| `IOException` | Reader encountered an error reading data |
| `IllegalArgumentException` | Malformed Unicode escape present |
| `NullPointerException` | Passed-in Reader is `null` |

Example of a malformed escape:

````properties
greeting=Ti\u12G4ng
````

The `\u` sequence must be followed by exactly four hex digits. Otherwise, `load(Reader)` throws `IllegalArgumentException`.

Charset errors can occur before the Properties parser processes characters, at the Reader layer. For example, a UTF-8 Reader with a strict decoder throws `MalformedInputException` on invalid UTF-8 bytes. This is a byte-decoding error, distinct from `IllegalArgumentException` caused by Unicode escapes in properties content.

### 10.1. Strict UTF-8 Decoding

If data must be valid UTF-8, configure a `CharsetDecoder` to report errors:

````java
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

Properties properties = new Properties();

try (Reader reader = new InputStreamReader(
        Files.newInputStream(Path.of("incoming.properties")), decoder)) {
    properties.load(reader);
}
````

With `REPORT` configured, malformed or unmappable bytes raise an I/O exception when the Reader reaches the invalid region. The application can reject the file and report an error to the data source. Do not arbitrarily change the charset just to make the content readable.

## 11. Handling Errors When Writing

`store(Writer, comments)` can throw `IOException` if writing to the Writer fails. It can also throw `ClassCastException` if the `Properties` object contains a non-`String` key or value, and `NullPointerException` if the Writer is `null`.

`Properties` extends `Hashtable<Object,Object>`, so via inheritance `put(Object,Object)` can still be called. However, use `setProperty(String, String)` to preserve the proper data types:

````java
Properties properties = new Properties();
properties.setProperty("server.port", "8080");
properties.setProperty("server.host", "localhost");
````

Avoid:

````java
properties.put("server.port", 8080);
````

An `Integer` value is not a `String`; `store` can fail with `ClassCastException`.

### 11.1. The Writer Might Not Be Able to Represent a Character

`Properties.store(Writer, ...)` does not choose the charset itself. If the underlying Writer uses a limited charset such as US-ASCII, the Writer's encoder decides how to handle unrepresentable characters. With standard Writers, the encoder may replace characters per default policy; if data loss must be rejected, configure a `CharsetEncoder` with `CodingErrorAction.REPORT`.

````java
import java.io.OutputStreamWriter;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

var encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var writer = new OutputStreamWriter(
        Files.newOutputStream(Path.of("strict.properties")), encoder)) {
    properties.store(writer, "Strict UTF-8");
}
````

UTF-8 can represent valid Unicode characters, yet a `REPORT` policy may still be needed if the application wants to detect input UTF-16 strings containing invalid surrogates rather than replacing them.

## 12. Defaults and What Gets Saved to the File

A `Properties` instance can reference a defaults table:

````java
Properties defaults = new Properties();
defaults.setProperty("server.host", "localhost");
defaults.setProperty("server.port", "8080");

Properties application = new Properties(defaults);
application.setProperty("server.port", "9090");

String host = application.getProperty("server.host"); // localhost
String port = application.getProperty("server.port"); // 9090
````

`getProperty` looks in the current table first and then checks defaults if the key is absent. However, `store(Writer, ...)` only writes entries residing directly in the current table; values inherited from defaults are not written.

If you want to generate a standalone configuration file containing default values as well, merge the required values into the Properties object to be saved before calling `store`.

## 13. XML Properties Is a Different Format

If the system needs XML format, `storeToXML` and `loadFromXML` are a separate API pair. They do not use the line syntax of `load(Reader)`/`store(Writer)`.

````java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Path xml = Path.of("settings.xml");

Properties properties = new Properties();
properties.setProperty("greeting", "Tiếng Việt 🌍");

try (OutputStream output = Files.newOutputStream(xml)) {
    properties.storeToXML(output, "Settings", StandardCharsets.UTF_8);
}

Properties loaded = new Properties();
try (InputStream input = Files.newInputStream(xml)) {
    loaded.loadFromXML(input);
}
````

XML Properties is an option when XML format is required by an integrating system. For line-oriented `.properties` files, continue using the Reader/Writer pair when you want to control the text charset yourself.

## 14. Complete Example: Write UTF-8 and Read Back

The following example creates a temporary file, saves literal Unicode via a UTF-8 Writer, reads it back via a UTF-8 Reader, and verifies the values:

````java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public class PropertiesReaderWriterDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("properties-utf8-", ".properties");

        try {
            Properties original = new Properties();
            original.setProperty("language", "vi");
            original.setProperty("greeting", "Tiếng Việt 🌍");
            original.setProperty("currency", "€");
            original.setProperty("server.url", "https://example.test/a=b");

            // The Writer determines that output bytes are UTF-8.
            try (Writer writer =
                    Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
                original.store(writer, "Cấu hình UTF-8");
            }

            // The Reader decodes UTF-8 bytes into characters.
            Properties restored = new Properties();
            try (Reader reader =
                    Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                restored.load(reader);
            }

            if (!original.equals(restored)) {
                throw new AssertionError("Properties round-trip failed");
            }

            System.out.println(restored.getProperty("greeting"));
            System.out.println("Round-trip OK");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
````

In this example, `store(Writer, ...)` writes Unicode through the UTF-8 Writer; `load(Reader)` receives decoded characters. The `=` inside the value is escaped so it is not mistaken for the key/value separator. After loading, the original values are restored.

## 15. Testing Charset and Syntax Separately

To test the right class of causes, include separate test cases:

| Test Case | What to Verify |
| --- | --- |
| UTF-8 with Vietnamese and emoji | Reader decodes properly, Properties gets the exact strings |
| Valid Unicode escape `\uXXXX` | Parser converts escapes to characters |
| Incomplete or invalid hex Unicode escape | `IllegalArgumentException` |
| Malformed UTF-8 bytes with `REPORT` decoder | Reader reports decode error as I/O error |
| UTF-8 Writer | Output bytes match UTF-8 |
| Writer with limited charset | Encoder policy on unrepresentable characters |
| Keys/values containing `=`, `:`, `#`, `!` | `store` escapes them so they load back accurately |
| Properties with defaults | `store` writes only current entries |
| Passed-in Reader/Writer | API does not close the caller's resource |

A single round-trip test is not enough to prove byte encoding if both writing and reading use the same wrong charset. Inspect the output bytes or open the file using a Reader with an independent charset defined by the contract.

## 16. Common Misconceptions

- **"`Properties.load(Reader)` automatically chooses UTF-8."** False. The Reader has already decided how to decode bytes; `load(Reader)` only accepts characters.
- **"JEP 400 changed the charset of all Properties APIs."** False. JEP 400 changed the standard default charset; Reader/Writer use their configured charset, while Properties' InputStream/OutputStream pair has its own ISO-8859-1 contract.
- **"`store(Writer)` converts Unicode into `\uXXXX` like `store(OutputStream)`."** False. The Writer receives characters; Unicode characters are passed to the Writer according to its charset. Required syntax characters and spaces are still escaped.
- **"You can pass a Charset directly to `load(Reader)`."** False. Choose the charset when creating the Reader.
- **"`store(Writer)` closes the Writer after writing."** False. It flushes but leaves the Writer open; the caller is responsible for closing.
- **"`load(Reader)` closes the Reader upon reaching the end."** False. The Reader remains open after the method returns.
- **"`store` writes defaults as well."** False. Only entries in the current table are written.
- **"Every read error is a charset error."** False. It could be an `IOException` from the source, `IllegalArgumentException` from a Unicode escape, or a logic error at the application layer.
- **"Using `put` instead of `setProperty` makes no difference."** False. `put` can insert non-String keys/values into the table and cause `store` to fail.

## 17. Official References

- [Properties — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Properties.html): contracts for `load(Reader)`, `store(Writer, String)`, properties syntax, escapes, defaults, and Reader/Writer lifecycle.
- [Reader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Reader.html): character input stream abstraction.
- [Writer — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/Writer.html): character output stream abstraction, flush, and close.
- [InputStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStreamReader.html): converting bytes to characters via charset or decoder.
- [OutputStreamWriter — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/OutputStreamWriter.html): converting characters to bytes via charset or encoder.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of the default charset change from Java 18.
