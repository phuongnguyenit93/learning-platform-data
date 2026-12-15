# Properties.load(InputStream) and store(OutputStream): The ISO-8859-1 Contract Still Needs to Be Understood Correctly

## 1. Why Does Java Properties Still Have Its Own Encoding Rules?

`java.util.Properties` is an API for storing string key–value pairs, commonly used for application configuration. The two methods `load(InputStream)` and `store(OutputStream, String)` work directly with byte streams, but **their contract specifies ISO-8859-1 (Latin-1)**.

This remains true on Java 18 and modern JDKs. JEP 400 made UTF-8 the standard default charset for many Java APIs starting in Java 18, but it did not change the specific contract of `Properties.load(InputStream)` or `Properties.store(OutputStream, ...)`.

````text
.properties file following the traditional byte contract
        |
        | bytes interpreted as ISO-8859-1
        v
Properties.load(InputStream)
        |
        | process syntax, escapes, and Unicode escapes
        v
Properties (String key -> String value)

Properties
        |
        | escape characters per .properties format
        v
Properties.store(OutputStream, comments)
        |
        | bytes in ISO-8859-1
        v
.properties file
````

The key point is to distinguish the **byte stream's charset** from the **syntax of the properties format**. ISO-8859-1 defines how bytes map to characters in these two APIs; `\uXXXX` syntax, delimiters, comments, and line continuations define how those characters are subsequently interpreted.

After this lesson, you will be able to read and write properties files properly under the ISO-8859-1 contract, choose `InputStream` or `Reader` pairs according to the actual encoding, handle Unicode escapes, manage stream lifecycles, and avoid confusion from Java 18's default UTF-8.

## 2. Exact Contract of the Two Methods

| Method | Input / Output | Charset or Handling |
| --- | --- | --- |
| `Properties.load(InputStream)` | Byte stream | Assumes ISO-8859-1; each byte maps to a Latin-1 character |
| `Properties.store(OutputStream, String)` | Byte stream | Writes in ISO-8859-1; necessary characters are represented using Unicode escapes |
| `Properties.load(Reader)` | Character stream | Does not select charset itself; the Reader has already decided how to decode |
| `Properties.store(Writer, String)` | Character stream | Does not select charset itself; the Writer has already decided how to encode |

The `InputStream`/`OutputStream` pair fits reading and writing the traditional properties format:

````java
Properties properties = new Properties();

try (InputStream input = Files.newInputStream(path)) {
    properties.load(input);
}

try (OutputStream output = Files.newOutputStream(path)) {
    properties.store(output, "Application settings");
}
````

`load(InputStream)` and `store(OutputStream, ...)` do not consult `Charset.defaultCharset()`. Do not insert `InputStreamReader` or `OutputStreamWriter` to force UTF-8 into this API pair; doing so changes the transcoding layer and can break the byte contract.

## 3. Java 18 and JEP 400 Do Not Change Properties' ISO-8859-1

JEP 400 — UTF-8 by Default — sets UTF-8 as the standard default charset of Java SE starting in Java 18. This change applies to APIs whose contract uses the default charset.

`Properties.load(InputStream)` and `Properties.store(OutputStream, ...)` have an encoding rule explicitly documented in Javadoc: ISO-8859-1. Consequently:

- `load(InputStream)` still reads bytes as Latin-1 on JDK 18+.
- `store(OutputStream, comments)` still writes the byte stream as Latin-1 on JDK 18+.
- `Charset.defaultCharset()` does not govern the encoding of these two methods.
- Non-ASCII Unicode characters in keys/values are represented with `\uXXXX` when written by `store(OutputStream, ...)`.

Example checking the default charset:

````java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
````

In a standard JDK 18+ configuration, the output is usually `UTF-8`. However, that does not cause `Properties.load(InputStream)` to switch to UTF-8.

This is an important distinction when upgrading an application: a `.properties` file previously read with `load(InputStream)` must still be read under the same contract. If the file is actually saved as UTF-8 with literal Unicode characters, use a `Reader` created with UTF-8 and call `load(Reader)`.

## 4. Why Can UTF-8 Bytes Become Wrong Characters When Calling load(InputStream)?

Suppose a UTF-8 file contains the value `café`. In UTF-8, the letter `é` is encoded as two bytes `C3 A9`. When calling `load(InputStream)`, each byte is interpreted as an ISO-8859-1 character:

| Byte | Corresponding Latin-1 Character |
| --- | --- |
| `C3` | `Ã` |
| `A9` | `©` |

The result can turn into `cafÃ©`, even though the original bytes were valid UTF-8. This is a **reading with the wrong charset contract** error, not a bug in the `Properties` parser.

````java
// Unsuitable if the file is saved as UTF-8 with literal Unicode.
Properties properties = new Properties();
try (InputStream input = Files.newInputStream(path)) {
    properties.load(input); // Always applies ISO-8859-1 to bytes.
}
````

If the file is UTF-8, decode at the Reader layer:

````java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();

try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
````

`load(Reader)` receives characters already decoded by the Reader. `Properties` still parses the same line syntax and Unicode escapes, without re-applying ISO-8859-1 onto those characters.

## 5. Unicode Escapes in the Properties Format

The properties format can represent characters outside Latin-1 using Unicode escapes of the form `\uXXXX`, where `XXXX` are four hexadecimal digits representing a UTF-16 code unit.

Example file content:

````properties
language=vi
greeting=Ti\u1EBFng Vi\u1EC7t
currency=\u20AC
````

After calling `load(InputStream)` or `load(Reader)`, the corresponding values are:

- `language` → `vi`
- `greeting` → `Tiếng Việt`
- `currency` → `€`

`store(OutputStream, ...)` automatically generates Unicode escapes for characters outside printable ASCII in keys/values, so the application does not have to manually turn every Vietnamese character into `\uXXXX`.

### 5.1. Unicode Escapes Represent UTF-16 Code Units

A Unicode escape `\uXXXX` contains exactly four hex digits representing one UTF-16 code unit. Non-BMP characters like `🌍` are represented by a surrogate pair, so a properties file can contain two consecutive Unicode escapes instead of a single escape.

Do not confuse `\uXXXX` in properties files with `\u{...}` syntax from some other languages. The properties format uses exactly four hex digits and allows only a single `u` in the escape.

### 5.2. Special Escapes and Backslashes

Common escapes:

| Escape | Character After Loading |
| --- | --- |
| `\t` | Tab |
| `\n` | Line feed |
| `\r` | Carriage return |
| `\f` | Form feed |
| `\\` | Backslash `\` |
| `\uXXXX` | Specified UTF-16 code unit |

`#`, `!`, `=`, `:`, and whitespace carry syntactic meaning in certain positions. When they must appear in a key/value as ordinary characters, they must be escaped per the format rules. `store(...)` performs the necessary escaping when writing.

One easy-to-confuse difference: `\b` does not mean backspace in the properties format; a backslash preceding an invalid escape character may simply be dropped rather than causing an error. Therefore, do not mechanically apply all Java string literal escape rules to properties files.

## 6. Line Syntax, Comments, and Delimiters

Properties files are a line-oriented text format. Important rules:

- Blank lines are ignored.
- Comment lines start with `#` or `!` as the first non-whitespace character.
- A key starts at the first non-whitespace character.
- A key ends at the first unescaped `=`, `:`, or whitespace.
- After the key, whitespace is skipped; a subsequent `=` or `:` is also skipped.
- The rest of the line is the value; if nothing remains, the value is an empty string.

All of the following lines produce the same key/value pair:

````properties
Truth = Beauty
Truth:Beauty
Truth                    :Beauty
````

Result:

````text
key   = Truth
value = Beauty
````

The first unescaped separator determines the key/value boundary. If `=`, `:`, or space must be part of a key, it must be preceded by `\` per properties syntax.

### 6.1. Line Continuation with Backslash

A logical line can span multiple natural lines. If a line ends with an odd number of consecutive backslashes, the final backslash escapes the line terminator; the next line is joined onto it. Leading whitespace on the next line is discarded.

````properties
message=Java Properties can \
        join content across multiple lines \
        within a single value
````

The loaded value is one continuous string; the continuation `\`, line separator, and leading whitespace on the next line are not retained. If there is an even number of consecutive `\` before the line terminator, they are processed in pairs and the line terminator is not escaped in this way.

Comments cannot be continued via the line-continuation mechanism; each natural comment line must have its own `#` or `!`.

## 7. Reading Properties Files in ISO-8859-1 Format

When a file was created in the traditional format of `Properties.store(OutputStream, ...)`, use `load(InputStream)`:

````java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Path configPath = Path.of("application.properties");
Properties properties = new Properties();

try (InputStream input = Files.newInputStream(configPath)) {
    properties.load(input);
}

String host = properties.getProperty("server.host", "localhost");
int port = Integer.parseInt(
        properties.getProperty("server.port", "8080"));
````

`load(InputStream)` does not close the input stream. The application owning the stream must close it, typically via try-with-resources as shown above.

Possible errors:

- `IOException`: error reading the source.
- `IllegalArgumentException`: malformed Unicode escape encountered, e.g., missing hex digits after `\u`.
- `NullPointerException`: `null` passed as input stream.

Because ISO-8859-1 maps every byte value from `00` to `FF` to a Latin-1 character, arbitrary bytes do not produce malformed-UTF-8 errors at the charset layer. Errors can occur in Unicode escape syntax or during I/O operations.

## 8. Writing Files with store(OutputStream, comments)

`store(OutputStream, comments)` writes properties in a format suitable for reading back with `load(InputStream)`. The byte stream is encoded in ISO-8859-1.

For keys and values, characters below `U+0020` and above `U+007E` are written as Unicode escapes `\uXXXX`. Thus, Vietnamese characters and many other Unicode characters are represented as ASCII escapes in the key/value portion.

````java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();
properties.setProperty("language", "vi");
properties.setProperty("greeting", "Tiếng Việt");
properties.setProperty("currency", "€");

Path path = Path.of("application.properties");

try (OutputStream output = Files.newOutputStream(path)) {
    properties.store(output, "Application settings");
}
````

The file is written in ISO-8859-1 format. The value `Tiếng Việt` is converted to Unicode escape sequences; when read back with `load(InputStream)`, the escapes are restored to the original Unicode.

`store(OutputStream, ...)` flushes the output stream after writing finishes, but **does not close the stream**. Try-with-resources in the example closes the resource opened by the application.

### 8.1. Comments Also Have Encoding Rules

If `comments` is not `null`, the comment content is written at the top of the file. Characters in comments outside Latin-1 are represented using Unicode escapes. The key/value portion has its own rule: characters below `U+0020` or above `U+007E` are escaped.

Therefore, do not assume a file produced by `store(OutputStream, ...)` is UTF-8 just because most keys/values look like ASCII. Read it back with `load(InputStream)` to match the contract.

### 8.2. Stream Remains Open After store

After `store(OutputStream, ...)` finishes, the stream has been flushed but remains open. If you need to keep writing other bytes to the same stream, you can do so per application design; ordinarily, close the stream where it is owned.

Do not call `store()` assuming the method closed the file itself. Forgetting to close can leak file handles or delay resource release.

## 9. Reader/Writer Pair for Modern UTF-8 Files

If an application's file format specifies UTF-8 with literal Unicode, use `Reader` and `Writer` with an explicit charset:

````java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Path path = Path.of("application-utf8.properties");

// Read: Files decodes UTF-8, Properties processes the decoded characters.
Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}

// Write: Properties writes characters to Writer, Writer encodes UTF-8.
try (Writer writer = Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    properties.store(writer, "UTF-8 properties");
}
````

In this pair:

- `Files.newBufferedReader(..., UTF_8)` is responsible for decoding UTF-8 bytes to characters.
- `Properties.load(Reader)` parses properties syntax from characters.
- `Properties.store(Writer, ...)` writes properties characters to the Writer.
- `Files.newBufferedWriter(..., UTF_8)` is responsible for encoding characters to UTF-8 bytes.

`store(Writer, ...)` does not force Unicode into `\uXXXX` merely because a character is non-ASCII. The Writer receives characters and encodes them according to its charset. If the Writer is UTF-8, Unicode characters can be written directly as UTF-8.

Do not use `load(InputStream)` for literal-UTF-8 files if you want to preserve Unicode correctly; choose `load(Reader)` with a Reader decoding UTF-8.

## 10. Choosing the Right API by File Format

| File Byte Format | How to Read | How to Write |
| --- | --- | --- |
| Traditional `.properties` using ISO-8859-1 and Unicode escapes | `load(InputStream)` | `store(OutputStream, comments)` |
| UTF-8 `.properties` with literal Unicode | `load(Reader)` with a UTF-8 Reader | `store(Writer, comments)` with a UTF-8 Writer |
| UTF-8 XML Properties | `loadFromXML(InputStream)` | `storeToXML(OutputStream, comments)` |
| XML Properties needing a specific charset | `loadFromXML(InputStream)` per declared encoding | `storeToXML(OutputStream, comments, charset)` |

If a file already exists and is shared across programs, adhere to the encoding agreed upon by all parties. Do not swap `InputStream`/`OutputStream` for UTF-8 `Reader`/`Writer` simply because newer JDKs default to UTF-8; changing the encoding can cause legacy applications to misread the file.

## 11. XML Properties Is a Different Format, Not a Charset Switch for .properties

`Properties` also has `storeToXML` and `loadFromXML`. This is a structured XML format, not a line-based `.properties` file.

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

// Write XML with explicit UTF-8.
try (OutputStream output = Files.newOutputStream(xml)) {
    properties.storeToXML(output, "Settings", StandardCharsets.UTF_8);
}

// Read back XML Properties.
Properties loaded = new Properties();
try (InputStream input = Files.newInputStream(xml)) {
    loaded.loadFromXML(input);
}
````

The `storeToXML(OutputStream, String)` overload defaults to UTF-8. The overload taking `Charset` has existed since Java 10 and lets you specify the encoding explicitly. `loadFromXML(InputStream)` must support UTF-8 and UTF-16 per the API contract.

A lifecycle difference: `loadFromXML(InputStream)` **closes** the input stream after reading; `load(InputStream)` leaves the stream open. Read the Javadoc of the exact method before deciding resource ownership.

## 12. Common Mistakes When Reading and Writing Properties

### Mistake 1: File is UTF-8 but load(InputStream) is used

Vietnamese output turns into `Tiáº¿ng Viá»‡t` or similar. The cause is UTF-8 bytes being interpreted as Latin-1 characters. Fix by using `Files.newBufferedReader(path, UTF_8)` then `load(Reader)` if the file format is genuinely literal UTF-8.

### Mistake 2: File is ISO-8859-1 but a UTF-8 Reader is used

This is the opposite mistake. If the file was created by `store(OutputStream, ...)`, use `load(InputStream)`. Using a UTF-8 Reader can cause wrong characters or decode errors on bytes invalid in UTF-8, especially in comments containing Latin-1 characters.

### Mistake 3: Thinking store(OutputStream) writes UTF-8 because of JDK 18+

False. `store(OutputStream, ...)` has an ISO-8859-1 contract. For a literal-UTF-8 properties file, use `store(Writer, ...)` with a Writer configured for UTF-8.

### Mistake 4: Manually Unicode-escaping before calling store

If code converts `Tiếng Việt` to `Ti\u1EBFng Vi\u1EC7t` and then `store(OutputStream, ...)` escapes the backslashes again, the file may save strings containing literal escapes instead of the intended characters. Let `store` perform escaping per its contract; only escape manually when a format or business requirement demands it.

### Mistake 5: Forgetting to close the stream

`load(InputStream)` and `store(OutputStream, ...)` do not close the stream. Use try-with-resources where the stream is opened. `store` flushes, but flushing does not replace closing.

### Mistake 6: Using put instead of setProperty

`Properties` extends `Hashtable<Object,Object>`, so via inheritance `put` can be called. However, the API recommends `setProperty(String, String)` to ensure keys/values are strings. If the object contains non-`String` keys or values, `store` may throw `ClassCastException`.

## 13. Managing Keys/Values, Defaults, and Written Content

`Properties` stores string key/value pairs. Use the appropriate API:

````java
Properties properties = new Properties();
properties.setProperty("server.host", "localhost");
properties.setProperty("server.port", "8080");

String host = properties.getProperty("server.host");
String port = properties.getProperty("server.port", "8080");
````

`getProperty(key, defaultValue)` returns the default value if the key is absent from the current properties and the defaults list.

You can construct `Properties` with a defaults table:

````java
Properties defaults = new Properties();
defaults.setProperty("server.host", "localhost");
defaults.setProperty("server.port", "8080");

Properties application = new Properties(defaults);
application.setProperty("server.port", "9090");

String host = application.getProperty("server.host"); // localhost
String port = application.getProperty("server.port"); // 9090
````

`getProperty` searches the current table first and then the defaults. However, `store(OutputStream, ...)` and `store(Writer, ...)` only write entries in the current table; values inherited from defaults are not written to the file.

`stringPropertyNames()` returns the set of keys whose key/value are `String`, including keys from defaults if not overridden. The returned set is not backed directly by `Properties`.

## 14. save() Is Deprecated: Use store() to Avoid Swallowing I/O Errors

Do not use `Properties.save(OutputStream, String)` in new code. This method is deprecated because it calls `store(...)` while **swallowing `IOException`** instead of reporting the error to the caller.

Use:

````java
try (OutputStream output = Files.newOutputStream(path)) {
    properties.store(output, "Application settings");
}
````

`store` declares `IOException`, enabling the application to detect when a file cannot be written. This is an important distinction when saving critical configurations or data that must be preserved.

## 15. Testing Round-Trip and Actual Bytes

A useful test writes properties to bytes under the ISO-8859-1 contract, then reads them back with `load(InputStream)` and compares values:

````java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties original = new Properties();
original.setProperty("language", "vi");
original.setProperty("greeting", "Tiếng Việt 🌍");
original.setProperty("currency", "€");

ByteArrayOutputStream bytes = new ByteArrayOutputStream();
original.store(bytes, "Round-trip test");

// store(OutputStream) uses ISO-8859-1; toString is only to observe bytes.
String serialized = bytes.toString(StandardCharsets.ISO_8859_1);
System.out.println(serialized);

Properties restored = new Properties();
try (ByteArrayInputStream input =
        new ByteArrayInputStream(bytes.toByteArray())) {
    restored.load(input);
}

if (!original.equals(restored)) {
    throw new AssertionError("Properties round-trip failed");
}
````

`ByteArrayOutputStream.toString(ISO_8859_1)` here simply inspects the written bytes as Latin-1. It does not change `Properties`' contract. Vietnamese values and the euro symbol are stored using Unicode escapes, then restored when `load(InputStream)` parses them.

### Testing Literal UTF-8 Files

If the application's format is UTF-8 with literal Unicode, test with the Reader/Writer pair:

````java
import java.io.Reader;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Path file = Files.createTempFile("properties-utf8-", ".properties");

try {
    Properties original = new Properties();
    original.setProperty("greeting", "Tiếng Việt 🌍");

    try (Writer writer = Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
        original.store(writer, "UTF-8");
    }

    Properties restored = new Properties();
    try (Reader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        restored.load(reader);
    }

    if (!"Tiếng Việt 🌍".equals(restored.getProperty("greeting"))) {
        throw new AssertionError("UTF-8 Reader/Writer round-trip failed");
    }
} finally {
    Files.deleteIfExists(file);
}
````

These two tests confirm two different formats. Do not mix the two API pairs on the same file without an encoding migration plan.

## 16. Common Misconceptions

- **"Java 18 changed Properties to UTF-8."** False. `load(InputStream)` and `store(OutputStream, ...)` still use ISO-8859-1 per API contract.
- **"When no charset is passed, Properties uses Charset.defaultCharset()."** False. These two byte overloads specify ISO-8859-1.
- **"To read a UTF-8 file, you must call load(InputStream)."** False. Use a Reader decoded with UTF-8 and call `load(Reader)`.
- **"store(OutputStream) writes literal Unicode in UTF-8."** False. It writes ISO-8859-1 bytes and uses Unicode escapes for characters requiring escaping in keys/values.
- **"store(OutputStream) closes the stream automatically."** False. It flushes but leaves the stream open.
- **"load(InputStream) closes the stream automatically."** False. The stream remains open after the method returns.
- **"All escapes in properties files match Java string literals."** False. Syntax differs, including `\b`, invalid escapes, and Unicode escapes.
- **"store writes values inherited from defaults too."** False. Only entries in the current table are written.
- **"save() is equivalent to store() with a shorter name."** False. `save()` is deprecated and swallows `IOException`; use `store()`.

## 17. Official References

- [Properties — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Properties.html): contracts for `load(InputStream)`, `store(OutputStream)`, Reader/Writer, properties syntax, Unicode escapes, and stream lifecycle.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset from Java 18 and scope of impact.
- [StandardCharsets — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets such as UTF-8 and ISO-8859-1.
- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader`, `newBufferedWriter`, and explicit charset selection.
