# Verifying a Properties Snippet Can Be Loaded Using the Documented API and Charset

## 1. Why Must Both the Loading API and Charset Be Verified?

A `.properties` file can appear fine in documentation yet produce garbled strings when an application reads it. The bug is rarely in the `key=value` syntax; it lies in **a mismatch between how the file is encoded and the API used to decode it**.

Java 18 introduced an important change to the default encoding via **JEP 400**: UTF-8 became Java's default charset in standard JDK configurations. However, this change **does not make every byte-reading API automatically use UTF-8**. Specifically:

- `Properties.load(InputStream)` has its own contract: it reads bytes as **ISO-8859-1**.
- `Properties.load(Reader)` reads already-decoded characters; the charset depends on the `Reader` created by the application.
- To load a UTF-8 `.properties` file explicitly, use `Files.newBufferedReader(path, StandardCharsets.UTF_8)` and then call `Properties.load(reader)`.

The contract of `load(InputStream)` remains unchanged in modern JDKs. This method is not deprecated; it suits files conforming to ISO-8859-1 or using Unicode escapes. For files storing UTF-8 characters directly, pick the `Reader` overload and specify the charset explicitly.

This lesson belongs to the **Documentation Verification** section of the **JAVA_VERSION_JAVA18** module. We will place a `.properties` file as an external snippet in Javadoc, write a Java class that loads that exact file, and run checks to verify the actual Unicode values. All APIs used in this lesson remain supported on modern JDKs.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `Properties.load(InputStream)` from `Properties.load(Reader)`.
2. Explain why JEP 400 does not change the ISO-8859-1 contract of the `InputStream` overload.
3. Load a UTF-8 `.properties` file using an explicitly specified charset.
4. Write automated checks that catch misdecoded Unicode strings.
5. Synchronize charsets across snippet files, example programs, and Javadoc generation.

## 2. Encoding Contracts of the `Properties` APIs

### 2.1. Two `load` Overloads Have Different Contracts

| API | Input data | Decoding rule |
| --- | --- | --- |
| `Properties.load(InputStream)` | Byte stream | **ISO-8859-1**; out-of-range characters can be represented using `\uXXXX` escapes. |
| `Properties.load(Reader)` | Character stream | The `Reader` determines how bytes are decoded; `Properties` reads characters from it. |

For example, if a file directly contains:

```properties
app.name=Ví dụ Java 18
welcome=Chào bạn
```

and is saved as UTF-8, the appropriate way to read it is:

```java
Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

Here, `Files.newBufferedReader` decodes UTF-8 bytes into Unicode characters. `Properties.load(Reader)` parses those characters according to properties-file syntax.

Conversely, if you pass `Files.newInputStream(path)` directly to `load(InputStream)`, each UTF-8 byte is interpreted as ISO-8859-1. The string `Chào bạn` can turn into corrupted characters such as `ChÃ o báº¡n`; the method normally does not throw an error just because Vietnamese text was misdecoded. Thus, **you must verify the values**, rather than relying on the API running without throwing an exception.

### 2.2. JEP 400 Changes the Default Charset, Not the `Properties` Contract

JEP 400 makes UTF-8 the default charset starting in JDK 18 under standard configurations. That helps APIs that consult the environment's default charset. However, `Properties.load(InputStream)` does not query the default charset: the API specification explicitly mandates ISO-8859-1.

Therefore, these two statements are not equivalent:

- "JDK 18 defaults to UTF-8."
- "Every API reading an `InputStream` decodes UTF-8."

The second statement is false. Each API's specific contract still applies. To keep code readable and consistent across developer machines, CI, and deployment environments, pass `StandardCharsets.UTF_8` whenever your file is specified as UTF-8.

### 2.3. When to Use Each Overload?

- Use **`load(Reader)`** when your application's file format is stored in UTF-8 or another specific charset. Construct the `Reader` with the agreed charset.
- Use **`load(InputStream)`** when the file follows the traditional ISO-8859-1 properties format, or when content uses ASCII Unicode escapes like `\u00E0`.
- For XML properties files, use the dedicated **`loadFromXML(InputStream)`** API and follow XML encoding rules. Do not pass an XML document into `load(Reader)` as if it were a standard `.properties` file.

`load(InputStream)` is not a deprecated API; what to avoid is using it on a UTF-8 file without converting bytes to characters as UTF-8.

## 3. Creating a UTF-8 `.properties` File as the Documentation Source

Use the following project structure relative to `demo/`:

```text
demo/
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── config/
                        ├── MessageCatalog.java
                        └── snippet-files/
                            ├── messages.properties
                            └── PropertiesExample.java
```

The `snippet-files` directory is where the Standard Doclet looks for external snippets of the package. It is not part of the Java package; both `.java` files declare `package com.example.config;`.

Create **`src/main/java/com/example/config/snippet-files/messages.properties`** and save it directly as **UTF-8 without BOM**:

```properties
app.name=Ví dụ Java 18
welcome=Chào bạn
description=Đọc cấu hình bằng UTF-8
```

The file contains actual Vietnamese characters rather than escaping them as `\uXXXX`. This allows the verification to test the exact scenario to handle: UTF-8 bytes must be decoded into the right characters before `Properties` parses the key-value pairs.

**Note on BOM:** `Files.newBufferedReader(..., UTF_8)` decodes UTF-8 but does not strip a BOM character if the file begins with one. A BOM can become part of the first key, causing `getProperty("app.name")` to miss the expected key. Hence this example standardizes on UTF-8 without BOM; if an upstream system may produce a BOM, handle it as an explicit requirement and test it clearly.

## 4. Writing the API to Load UTF-8 Properties

Create **`src/main/java/com/example/config/MessageCatalog.java`**:

```java
package com.example.config;

import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;
import java.util.Properties;

/**
 * Reads properties configuration stored in UTF-8.
 */
public final class MessageCatalog {
    private MessageCatalog() {
    }

    /**
     * Loads a UTF-8 properties file.
     *
     * <p>Sample file content:</p>
     * {@snippet file="messages.properties" lang="properties"}
     *
     * <p>How to call and verify values:</p>
     * {@snippet class=PropertiesExample region=loadUtf8}
     *
     * @param path path to the UTF-8 properties file
     * @return loaded key-value properties
     * @throws IOException if the file cannot be read
     * @throws NullPointerException if path is null
     */
    public static Properties loadUtf8(Path path) throws IOException {
        Objects.requireNonNull(path, "path");
        Properties properties = new Properties();
        try (Reader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }
        return properties;
    }
}
```

The key part is:

```java
try (Reader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

- `StandardCharsets.UTF_8` fixes the file's charset right at the point of opening.
- `Properties.load(reader)` invokes the character overload rather than the byte overload.
- `try-with-resources` closes the `Reader` after loading succeeds or if an error occurs.
- `Properties.load(Reader)` does not close a caller-supplied stream on its own; resource ownership is made clear in the `try` block.

This is a clean contract: the method accepts a path to a UTF-8 file, opens and closes the reader itself, and returns `Properties`. Callers do not need to construct an `InputStream` or guess the charset.

## 5. Writing an Example Class to Verify Real Content

Create **`src/main/java/com/example/config/snippet-files/PropertiesExample.java`**:

```java
package com.example.config;

import java.io.IOException;
import java.nio.file.Path;
import java.util.Properties;

/**
 * Example loading and verifying a UTF-8 properties file.
 */
public final class PropertiesExample {
    private PropertiesExample() {
    }

    public static void main(String[] args) throws IOException {
        // @start region=loadUtf8
        Path path = Path.of(
                "src/main/java/com/example/config/snippet-files/messages.properties");
        Properties properties = MessageCatalog.loadUtf8(path);

        String welcome = properties.getProperty("welcome");
        if (!"Chào bạn".equals(welcome)) {
            throw new AssertionError("Unexpected welcome value: " + welcome);
        }
        if (!"Ví dụ Java 18".equals(properties.getProperty("app.name"))) {
            throw new AssertionError("Property app.name was not decoded correctly");
        }
        System.out.println(welcome);
        // @end region=loadUtf8
    }
}
```

The example class reads the exact file referenced in Javadoc and compares against the expected Unicode strings. If decoding fails, a key is missing, or the file content changes, the program throws `AssertionError` and exits with a non-zero code.

The two snippet tags in Javadoc serve distinct purposes:

| Tag | Extracted source | Purpose |
| --- | --- | --- |
| `{@snippet file="messages.properties" lang="properties"}` | UTF-8 `.properties` file | Shows the reader actual configuration data. |
| `{@snippet class=PropertiesExample region=loadUtf8}` | Java code region | Shows the reader the API and charset used to load the file. |

`lang="properties"` is language metadata for snippet presentation/highlighting. It **does not select a charset**, does not replace `StandardCharsets.UTF_8` in Java code, and does not prove the file was decoded properly.

## 6. Verifying the Difference Between `load(InputStream)` and `load(Reader)`

### 6.1. Creating a Check for the Byte Overload

Using the same UTF-8 file from Section 3, you can reproduce the wrong decoding:

```java
Properties decodedAsLatin1 = new Properties();
try (InputStream input = Files.newInputStream(path)) {
    decodedAsLatin1.load(input);
}

String actual = decodedAsLatin1.getProperty("welcome");
if (!"Chào bạn".equals(actual)) {
    throw new AssertionError("UTF-8 was decoded incorrectly: " + actual);
}
```

This code **still compiles**, yet the check fails at runtime: `load(InputStream)` reads bytes as ISO-8859-1, so `actual` does not equal the expected Vietnamese string. The bug is an **encoding contract mismatch**, not a Java syntax error or properties parser failure.

This is a crucial documentation verification case: merely seeing `Properties.load(...)` in a snippet is not enough. You must inspect the exact argument type (`InputStream` vs. `Reader`) and verify the charset where the stream is created.

### 6.2. When Is `load(InputStream)` Still the Right Choice?

If the file is specified as ISO-8859-1, or represents characters outside Latin-1 with Unicode escapes, this overload remains appropriate. Example ASCII file:

```properties
app.name=Java
welcome=Ch\u00E0o b\u1EA1n
```

It can be loaded with:

```java
Properties properties = new Properties();
try (InputStream input = Files.newInputStream(path)) {
    properties.load(input);
}
```

The escapes `\u00E0` and `\u1EA1` are ASCII text in the file; the properties parser converts them into Unicode characters. There is no need to assume the byte stream is UTF-8.

### 6.3. Comparing API Selection

| Actual file | Appropriate reading approach | Notes |
| --- | --- | --- |
| `.properties` containing raw UTF-8 characters | `Files.newBufferedReader(path, UTF_8)` + `load(Reader)` | Choice of the main example. |
| `.properties` conforming to ISO-8859-1 | `Files.newInputStream(path)` + `load(InputStream)` | Matches `Properties` byte-stream contract. |
| `.properties` using `\uXXXX` escapes in ASCII data | `load(InputStream)` or `load(Reader)` with matching charset | Escapes are converted to Unicode characters by the parser. |
| XML properties | `loadFromXML(InputStream)` | Separate XML format with XML encoding rules. |

Do not choose an overload merely because the filename ends in `.properties`; choose according to the **encoding specified for the file content**.

## 7. Checking the Write Path If the Application Needs Round-Trip Support

If the application writes the file back out and requires it to remain UTF-8, select `store(Writer, comments)` with a `Writer` configured for UTF-8:

```java
Properties properties = new Properties();
properties.setProperty("welcome", "Chào bạn");

try (Writer writer =
         Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    properties.store(writer, "UTF-8 properties");
}
```

`Properties.store(Writer, ...)` writes characters to the writer; the actual charset is decided by the writer. Conversely, `Properties.store(OutputStream, ...)` writes bytes as ISO-8859-1; in keys and values, characters below U+0020 or above U+007E are written as Unicode escapes `\uXXXX`. Thus that overload does not produce a UTF-8 file containing literal Unicode characters. Both write overloads must also be chosen according to the file format the application promises.

To verify round-trip behavior, you can:

1. Write a `Properties` instance containing `welcome=Chào bạn` using `store(Writer)` with UTF-8.
2. Close the writer, then reopen the file with `Files.newBufferedReader(path, UTF_8)`.
3. Load via `load(Reader)` and assert `getProperty("welcome")` matches verbatim.
4. Inspect the file at the byte level if output encoding must be verified, rather than relying only on how an IDE displays it.

Do not conclude a file is UTF-8 simply because its text looks right on screen: editors can auto-detect charsets. The charset must be established by the read/write contract and corresponding verification checks.

## 8. Synchronizing Charsets in Compilation and Javadoc Generation

From `demo/`, compile both the API and the example class:

```bash
mkdir -p build/classes

javac --release 18 -encoding UTF-8 -d build/classes \
  src/main/java/com/example/config/MessageCatalog.java \
  src/main/java/com/example/config/snippet-files/PropertiesExample.java
```

`-encoding UTF-8` here controls how `javac` reads **Java source files**. It does not replace `StandardCharsets.UTF_8` in the `Files.newBufferedReader` call, and it does not change the encoding of `.properties` files at runtime.

Run the example from the project root directory:

```bash
java -cp build/classes com.example.config.PropertiesExample
```

Expected output:

```text
Chào bạn
```

Next, generate Javadoc:

```bash
javadoc -d build/docs \
  -encoding UTF-8 -docencoding UTF-8 \
  -Xdoclint:all -Werror \
  src/main/java/com/example/config/MessageCatalog.java
```

When source files and external snippets are saved as UTF-8, configure Javadoc's input encoding accordingly and inspect the generated HTML. `-docencoding UTF-8` sets the encoding for the output HTML documentation. The `lang="properties"` attribute identifies the snippet language for presentation; it does not replace tool encoding settings or runtime APIs.

Open `build/docs/com/example/config/MessageCatalog.html` and verify:

- `messages.properties` displays Vietnamese diacritics properly.
- The Java snippet clearly shows `Files.newBufferedReader(..., StandardCharsets.UTF_8)`.
- The description does not mislead readers into thinking `load(InputStream)` reads UTF-8 automatically.
- Expected values in the example match the configuration file contents.

## 9. Common Verification Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Vietnamese values are garbled without any exception | Used `load(InputStream)` directly on a UTF-8 file. | Use `load(Reader)` with a UTF-8 reader. |
| `getProperty("app.name")` returns `null` even though the key is visible in an editor | File has a BOM before the first key, or wrong key name/encoding. | Use UTF-8 without BOM or handle BOM per input contract; inspect actual keys. |
| Program compiles, yet string checks fail | Wrong charset, wrong file content, or wrong key. | Assert exact Unicode values and inspect source files. |
| Javadoc displays one file, while Java loads a different file | Runtime path and snippet path do not point to the same data source. | Use the same file in the example, or configure a unified resource path. |
| IDE displays cleanly, yet CI renders wrong characters | Different Javadoc input encoding or file encoding settings. | Save files as UTF-8, configure `-encoding UTF-8`, inspect HTML in CI. |
| Assuming `javac -encoding UTF-8` makes properties load as UTF-8 | Confusing source-compilation charset with runtime charset. | Specify the charset in `Files.newBufferedReader` when opening the file. |
| Using `store(OutputStream)` expecting raw UTF-8 bytes | The output-stream overload uses ISO-8859-1 and Unicode escapes. | Use `store(Writer)` with a UTF-8 writer if the file contract is UTF-8. |

### Practice Exercises

1. Change `MessageCatalog.loadUtf8` to use `Files.newInputStream` and `properties.load(input)`. Does compilation succeed? Does the `welcome` check pass?
2. Save the file as ISO-8859-1 and replace Vietnamese characters with `\uXXXX`. Which overload can load the content properly?
3. Prepend a BOM to the UTF-8 file. Observe looking up the first key and explain why.
4. Change `javac -encoding UTF-8` to another configuration. Does that alter how `Files.newBufferedReader(..., UTF_8)` decodes the file at runtime?
5. Write a round-trip test with `store(Writer)` and `load(Reader)`. What condition proves the content is preserved intact?
6. In the API documentation, clearly explain what `lang="properties"` does and what it does not control.

## 10. Official References

- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change in JDK 18 and its scope.
- [Properties (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Properties.html): contracts of `load(InputStream)`, `load(Reader)`, `store(OutputStream)`, and `store(Writer)`.
- [Files (JDK 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader` and `newBufferedWriter` with explicit charsets.
- [JEP 413 — Code Snippets in Java API Documentation](https://openjdk.org/jeps/413): external snippets in API documentation from Java 18.
- [Oracle Javadoc Guide — Snippets (JDK 25)](https://docs.oracle.com/en/java/javase/25/javadoc/snippets.html): referencing snippet files and language attributes.

**Key Takeaway:** File charset is part of the data contract. For UTF-8 `.properties`, open the file with a `Reader` configured for `StandardCharsets.UTF_8`, then call `Properties.load(Reader)` and assert real Unicode values. JEP 400 does not change the ISO-8859-1 rule of `Properties.load(InputStream)`; reflect the exact API and charset right in your Javadoc examples.
