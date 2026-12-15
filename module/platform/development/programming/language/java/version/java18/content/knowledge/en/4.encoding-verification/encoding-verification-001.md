# Mapping Byte and Character Boundaries in Files, Classpath Resources, Child Processes, and HTTP Responses

## 1. Objective and Scope

In the **JAVA_VERSION_JAVA18** module, Java 18 marks an important change: under [JEP 400](https://openjdk.org/jeps/400), **UTF-8 becomes the default charset of standard Java APIs**. This change makes programs run more consistently across operating systems, but it does not mean every byte an application receives is UTF-8.

This lesson belongs to the **Encoding Verification** chapter. After studying it, you will be able to:

- Pinpoint exactly where an application **encodes** (`String → byte[]`) and **decodes** (`byte[] → String`) when working with files, classpath resources, child processes, and HTTP.
- Distinguish the JVM default charset from the charset mandated by a **data format, protocol, or external program**.
- Use APIs with explicit charsets, verify actual bytes, detect invalid UTF-8 sequences, and test consistency across boundaries.

> Guiding principle: **Whenever data crosses a boundary between bytes and characters, you must know which side determines the charset.** Once a UTF-8 contract is established, specify `StandardCharsets.UTF_8` at the conversion point; do not rely on runtime host configuration.

## 2. Draw the Map Before Writing Code

Java `String` represents text using UTF-16 code units. Bytes from disk, a JAR, a pipe, or the network are **not yet** Java characters. Two-way conversion must occur at a well-defined location:

```text
                    ENCODE (sender)                           DECODE (receiver)
Java String ── getBytes(UTF_8) ──> byte[] ── file / JAR / pipe / HTTP ──> byte[]
     ^                                                                      │
     └─────────────────────── new String(bytes, UTF_8) ─────────────────────┘
```

The diagram above holds only when the **data contract is UTF-8**. If the actual sender uses a different charset, decoding with UTF-8 on the receiving side will be wrong, even if `Charset.defaultCharset()` returns UTF-8.

| Boundary | Where do the bytes live? | Who determines the text charset? | Conversion point to express in code |
| --- | --- | --- | --- |
| File | Contents on the filesystem | File format / contract with the file producer | `Files.readString(path, UTF_8)`, `Files.writeString(path, text, UTF_8)` |
| Classpath resource | Entry in a classpath directory or JAR | Format of the resource, not the class loader | `getResourceAsStream()` then `InputStreamReader(..., UTF_8)` |
| Child process | `stdin`, `stdout`, `stderr` pipes | The child program and its configuration | `getInputStream()`/`getErrorStream()` then decode according to contract |
| HTTP | Request/response body bytes | Format standard and protocol metadata, usually `Content-Type` | `BodyHandlers.ofByteArray()` + decode, or `BodyHandlers.ofString(charset)` |

### Three Numbers You Must Not Equate

```java
import java.nio.charset.StandardCharsets;

String s = "Việt 🚀";
System.out.println(s.length());                            // 7 UTF-16 code units
System.out.println(s.codePointCount(0, s.length()));       // 6 Unicode code points
System.out.println(s.getBytes(StandardCharsets.UTF_8).length); // 11 UTF-8 bytes
```

The character `ệ` occupies **three UTF-8 bytes**, while `🚀` occupies **four UTF-8 bytes but two UTF-16 code units**. Therefore, never use `String.length()` to compute `Content-Length` or verify file sizes.

### What Java 18 Changes, and What It Does Not Change

Starting in Java 18, the default charset is standardized to UTF-8 for APIs affected by JEP 400, such as the `InputStreamReader(InputStream)` and `FileReader` constructors that do not take a charset. Even so, **code with an explicit charset still makes the contract clearer and easier to verify**.

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

System.out.println(Charset.defaultCharset()); // Typically: UTF-8 on JDK 18+
System.out.println(StandardCharsets.UTF_8);  // Charset of the data contract
```

Do not infer that this change automatically applies to every scenario: legacy file contents may use a different charset; filenames and process arguments follow operating system rules; `System.out`/`System.err` and the console have their own encoding mechanisms; external program pipes and HTTP follow the sender's contract. `-Dfile.encoding=COMPAT` exists for compatibility when running legacy applications, **not as a way to design a new data format**.

## 3. Boundary 1 — Reading and Writing Files

For text files controlled by your application, choose UTF-8 and keep that choice on **both sides**:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("note.txt");
String original = "Việt 🚀";

Files.writeString(file, original, StandardCharsets.UTF_8);
String restored = Files.readString(file, StandardCharsets.UTF_8);
if (!original.equals(restored)) {
    throw new IllegalStateException("Content after reading differs from written content");
}

byte[] actualBytes = Files.readAllBytes(file);
System.out.println(actualBytes.length); // 11 bytes, not 7
```

`Files.readString(Path)` and `Files.writeString(Path, CharSequence)` have had **fixed UTF-8 semantics** since their introduction (Java 11); the overloads accepting `Charset` allow you to state the choice explicitly. In contrast, APIs that use the default charset depend on the JDK version and compatibility settings. When working with **binary** files, keep them as `byte[]` and use `Files.readAllBytes`/`Files.write`; do not force them through `String`.

If using streams, place the decoding point directly at the conversion layer:

```java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (var input = Files.newInputStream(Path.of("note.txt"));
     var reader = new BufferedReader(
             new InputStreamReader(input, StandardCharsets.UTF_8))) {
    System.out.println(reader.readLine());
}
```

**Verification:** save a single string containing Vietnamese characters and a non-BMP character, and compare `Files.readAllBytes(file)` against `original.getBytes(UTF_8)`. If the two byte arrays differ, check for BOM insertion, line-ending conversion (`\n`/`\r\n`), charset conversion, or content processing in an intermediate layer. Comparing the string after reading is necessary but not sufficient to prove that the bytes were preserved.

## 4. Boundary 2 — Classpath Resources, Including Inside a JAR

`Class.getResourceAsStream` returns a **byte stream**; the class loader does not automatically convert resource bytes into Unicode. The same call can read an entry from a directory during development or from a JAR in deployment.

Assuming a UTF-8 resource `src/main/resources/messages/welcome.txt`, the following example uses a leading `/` path to look up from the classpath root:

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

try (InputStream in = Objects.requireNonNull(
        Example.class.getResourceAsStream("/messages/welcome.txt"),
        "Missing resource /messages/welcome.txt")) {
    byte[] raw = in.readAllBytes();
    String welcome = new String(raw, StandardCharsets.UTF_8);
    System.out.println(welcome);
}
```

In this example, `Example` is the class containing the snippet; the resource must actually be packaged on the classpath at runtime. **Do not convert a classpath URL into a `Path` and assume it is always a regular file**: a resource inside a JAR may have no corresponding filesystem path. Use `getResourceAsStream` so the code works under both packaging models.

One easily confused case is `.properties`:

| API | Relevant decoding rule |
| --- | --- |
| `Properties.load(InputStream)` | Interprets bytes as ISO-8859-1, supporting `\uXXXX` escapes; it does **not** automatically use Java 18's default UTF-8 charset. |
| `Properties.load(Reader)` | Uses characters already decoded by the `Reader`; pass `InputStreamReader(in, UTF_8)` if the `.properties` file is UTF-8. |
| `ResourceBundle` loading `.properties` via the modern standard mechanism | Tries UTF-8 by default and has its own compatibility fallback for invalid bytes; do not equate it with `Properties.load(InputStream)`. |

Example for preserving the UTF-8 contract with `Properties`:

```java
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.Properties;

Properties properties = new Properties();
try (var input = Objects.requireNonNull(
             Example.class.getResourceAsStream("/messages/app.properties"));
     var reader = new InputStreamReader(input, StandardCharsets.UTF_8)) {
    properties.load(reader);
}
System.out.println(properties.getProperty("greeting"));
```

**Verification:** read the bytes of the packaged resource and compare them against the source bytes at build time; run the same read both from a classpath directory and from a JAR. If the data is an image, certificate, ZIP, or binary format, keep the byte stream as-is; do not use a `Reader`.

## 5. Boundary 3 — Child Process `stdin`, `stdout`, and `stderr`

`ProcessBuilder` connects a Java program to a child process using **byte pipes**. Java 18's default UTF-8 does not force an external executable to emit UTF-8. That tool may use UTF-8, locale-based encoding, a binary protocol, or its own command-line options.

Here is an example with an explicit contract between **two Java programs**: `ChildPrinter` outputs UTF-8 bytes directly instead of relying on the default charset of `System.out`.

```java
// ChildPrinter.java
import java.nio.charset.StandardCharsets;

public class ChildPrinter {
    public static void main(String[] args) throws Exception {
        byte[] message = "Việt 🚀\n".getBytes(StandardCharsets.UTF_8);
        System.out.write(message);
        System.out.flush();
    }
}
```

The parent program decodes `stdout` using the exact agreed-upon charset:

```java
// ParentReader.java — compile together with ChildPrinter.java and run from a classpath containing both
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

public class ParentReader {
    public static void main(String[] args) throws Exception {
        String executable = System.getProperty("os.name").startsWith("Windows")
                ? "java.exe" : "java";
        String java = Path.of(System.getProperty("java.home"), "bin", executable).toString();

        Process child = new ProcessBuilder(
                java, "-cp", System.getProperty("java.class.path"), "ChildPrinter")
                .redirectError(ProcessBuilder.Redirect.INHERIT)
                .start();

        byte[] raw;
        try (InputStream stdout = child.getInputStream()) {
            raw = stdout.readAllBytes();
        }
        int exitCode = child.waitFor();
        if (exitCode != 0) throw new IllegalStateException("Child exit=" + exitCode);
        System.out.println(new String(raw, StandardCharsets.UTF_8));
    }
}
```

Here, the parent reads one pipe while `stderr` is forwarded directly to the runtime environment. For a program with **both `stdout` and `stderr` piped**, you must consume both streams concurrently (or configure an appropriate redirect), because a full pipe can cause the process to hang. `Process.getOutputStream()` sends bytes **to the child's `stdin`**; to send text, encode using the **input** charset accepted by the child, which is not guaranteed to match its output charset.

For external tools, first identify the actual contract (`--encoding` flag, API documentation, environment/locale variables, or protocol specification). Setting `-Dfile.encoding=UTF-8` on the **parent JVM** does not change how another executable encodes its output. If the output is binary or mixes binary with text, read the data according to that tool's byte format.

## 6. Boundary 4 — HTTP Response Bodies

HTTP transfers bodies as bytes. The text charset depends on the media type and endpoint convention, typically expressed via `Content-Type`, such as `text/plain; charset=utf-8`. The charset must not be inferred solely from the client JVM's default.

Example handler on a Java server (using `com.sun.net.httpserver.HttpServer` from the JDK module `jdk.httpserver`):

```java
// Inside HttpHandler.handle(HttpExchange exchange)
import java.nio.charset.StandardCharsets;

byte[] payload = "Việt 🚀".getBytes(StandardCharsets.UTF_8);
exchange.getResponseHeaders().set("Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(200, payload.length); // BYTE length of the body
try (var out = exchange.getResponseBody()) {
    out.write(payload);
}
```

The handler snippet illustrates the method body; when building a complete server, you need to configure the address, context, and server lifecycle. For `payload` above, the transmitted size is **11 bytes**, not `"Việt 🚀".length()`.

On the client side, an easily verifiable approach is to keep the raw bytes before decoding:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(
        URI.create("http://127.0.0.1:8080/message")).GET().build();

HttpResponse<byte[]> response = client.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
if (response.statusCode() != 200) {
    throw new IllegalStateException("HTTP " + response.statusCode());
}
byte[] body = response.body();
String text = new String(body, StandardCharsets.UTF_8); // Endpoint guarantees UTF-8
System.out.println(text);
```

The `/message` endpoint and port `8080` here are example values: the client must match the actual server. Once you are certain the response is UTF-8, you can replace this with `HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)` so the client decodes it automatically. `BodyHandlers.ofString()` without a charset argument selects a charset from `Content-Type` and uses UTF-8 when no suitable charset is present; when the contract is known in advance, the overload taking `Charset` avoids depending on peer metadata.

Two notes when verifying protocols:

- For JSON exchanged over the network, the current standard convention is **UTF-8** (see [RFC 8259, Section 8.1](https://www.rfc-editor.org/rfc/rfc8259#section-8.1)); set `Content-Type: application/json` and emit UTF-8 bytes. Do not let no-arg `String.getBytes()` decide the API's wire format.
- If `Content-Encoding: gzip` compression is present, you must decompress the content before decoding it into characters; if the response is an image or file download, keep it as bytes. `Content-Length`, when declared, represents the number of **octets in the HTTP body**, not the number of Java characters.

## 7. Verifying Bytes with a Strict Decoder

`new String(bytes, UTF_8)` is convenient for display but typically **replaces** malformed UTF-8 byte sequences with the replacement character `�` (U+FFFD), destroying evidence that the original data was invalid. When validating a boundary, use a `CharsetDecoder` in `REPORT` mode:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] bytes) throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
}
```

For example, `decodeUtf8Strict(new byte[] {(byte) 0xC3, 0x28})` throws `MalformedInputException` because `0xC3` is not followed by a valid continuation byte. This error proves only that the bytes are **not valid UTF-8**; it is not enough to conclude what the original charset was.

A round-trip check helps detect unintended data alteration:

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

byte[] raw = "Việt 🚀".getBytes(StandardCharsets.UTF_8);
String decoded = decodeUtf8Strict(raw);
byte[] encodedAgain = decoded.getBytes(StandardCharsets.UTF_8);
if (!Arrays.equals(raw, encodedAgain)) {
    throw new AssertionError("The byte/character boundary altered the data");
}
```

The round-trip check ensures that valid UTF-8 bytes are decoded and re-encoded consistently; it **does not prove** that the text has the intended meaning or the original charset of a file without a contract. For instance, ASCII bytes can be valid under many charsets. Byte order mark (BOM), Unicode normalization, and line-ending conventions are independent decisions: verify them separately if required by the data format.

## 8. Quick Verification Matrix for the Four Boundaries

| Test scenario | Evidence to collect | Pass condition |
| --- | --- | --- |
| File containing `Việt 🚀` | Actual bytes from `Files.readAllBytes` | Matches `text.getBytes(UTF_8)`; re-read data matches |
| Resource packaged in a JAR | Bytes from `getResourceAsStream` | Matches source UTF-8 resource; independent of running from a JAR |
| Child printing `stdout` and `stderr` | Bytes of each pipe, child's charset configuration | Parent decodes with the exact charset the child actually emits; no neglected pipe causes a hang |
| Server returning `text/plain` | `Content-Type`, body bytes, body length | Header matches actual encoding, decodes cleanly; `String` length is not used as byte length |
| Corrupted UTF-8 data | Result from `decodeUtf8Strict` | Fails at the receiving boundary instead of silently replacing with `�` |

### Self-Verification Exercises

1. Write `Việt 🚀` to a file using UTF-8; record `String.length()`, code point count, and byte count. Read the file with `Files.readString(path, UTF_8)` and compare against the original bytes.
2. Put the same string into `messages/welcome.txt`, then run reading the resource from a classpath directory and from a JAR. Verify that the content and byte count are identical.
3. Compile `ChildPrinter` and `ParentReader`; modify the child program to emit an invalid UTF-8 byte array and observe the difference between `new String` and `decodeUtf8Strict` in the parent.
4. Create an HTTP endpoint returning UTF-8 with the proper header; use `ofByteArray()` to inspect raw bytes, then try `ofString(UTF_8)`. Compare the transmitted byte count with `String.length()`; try sending bytes that do not match the `charset` in the header and identify which layer introduces the discrepancy.

**Completion criteria:** for any read/write point across the four boundaries, you can answer three questions: **where do the bytes come from**, **who guarantees the charset**, and **which line of code performs encode/decode**. That is how to apply Java 18's default UTF-8 change verifiably on modern JDKs.
