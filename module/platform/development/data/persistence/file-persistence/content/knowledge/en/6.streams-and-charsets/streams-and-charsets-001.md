# Distinguishing Byte Streams and Character Streams

When persisting data using files in Java, a foundational decision is choosing how to read and write data: by bytes or by characters. These two approaches are related but handle two different kinds of data. Byte streams transfer raw byte values without interpreting the content; character streams convert text between byte sequences in a file and Java characters through a character encoding (charset).

If you use a character stream for a binary file, the data can be altered or corrupted. If you read text using a byte stream and manually cast each byte to **char**, the program can corrupt characters encoded with multiple bytes. Understanding the exact boundary between bytes, characters, and charsets helps an application persist data reliably across machines and operating systems.

## 1. Files store bytes, while text requires interpretation

At the filesystem level, a file's contents are a sequence of bytes. A PNG image file, a ZIP archive, a PDF document, or a JSON file are all stored as bytes. The difference lies in the rules used to interpret those bytes:

- For binary data, bytes are interpreted according to the format's structure: file signatures, numeric fields, color tables, compressed sections, checksums, and so on.
- For text data, bytes are decoded according to a charset such as UTF-8 to produce a human-readable sequence of characters.

You can visualize the text processing flow as follows:

~~~mermaid
flowchart LR
    A["Bytes in file"] --> B["Decoder using charset"]
    B --> C["Java characters / String"]
    C --> D["Application text processing"]
    D --> E["Writer / Encoder"]
    E --> F["Bytes written to file"]
~~~

Byte streams operate at both ends of the stored data layer. Character streams add a decoding step on read and an encoding step on write. This conversion step is precisely why you need to choose a charset explicitly.

## 2. What is a byte stream?

A byte stream is a sequence of data read or written as bytes. In Java, the two root abstract classes are:

- **InputStream:** reads bytes from a data source.
- **OutputStream:** writes bytes to a data destination.

These classes do not inherently understand whether the content is text, an image, audio, or structured data. They simply deliver bytes to the application.

Some common classes:

| Class | Role |
|---|---|
| **FileInputStream** | Reads bytes from a file |
| **FileOutputStream** | Writes bytes to a file |
| **BufferedInputStream** | Reads bytes through a buffer |
| **BufferedOutputStream** | Writes bytes through a buffer |
| **ByteArrayInputStream** | Reads bytes from an in-memory array |
| **ByteArrayOutputStream** | Collects bytes into an in-memory array |
| **DataInputStream** | Reads primitive data types from a byte stream in binary format |
| **DataOutputStream** | Writes primitive data types to a byte stream in binary format |

### Reading a single byte

The **InputStream.read()** method returns an **int** value:

- From **0** to **255** if a byte was read. The value is widened to an unsigned integer so that the byte **0xFF** is not confused with the end-of-stream marker.
- **-1** if the end of the stream (EOF) has been reached.

Example:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "sample.bin");

try (InputStream input = Files.newInputStream(file)) {
    int value;
    while ((value = input.read()) != -1) {
        System.out.printf("%02X ", value);
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to read binary file", e);
}
~~~

The variable receiving the result must be **int**, not **byte**, because **-1** is reserved for EOF. If you cast the result to **byte** before checking, a byte with value **0xFF** can be mistaken for EOF.

### Reading into a byte array

Reading one byte at a time is usually inefficient. The **read(byte[])** method lets you read a group of bytes into a buffer:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "sample.bin");
byte[] buffer = new byte[8192];

try (InputStream input = Files.newInputStream(file)) {
    int count;
    while ((count = input.read(buffer)) != -1) {
        // Process only buffer[0] through buffer[count - 1].
        processBytes(buffer, 0, count);
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to read data", e);
}
~~~

**read(buffer)** may return fewer bytes than the array size. Therefore, process only the exact **count** returned by the method. Do not assume that every read fills the entire buffer.

In the example, **processBytes** represents the application's processing function. In production code, pass only the slice of the array that was read; the remaining positions may still contain data from a previous read.

### Writing bytes

**OutputStream.write(byte[], offset, length)** writes the exact specified slice of bytes:

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "sample.bin");
byte[] content = {0x50, 0x4B, 0x03, 0x04};

try (OutputStream output = Files.newOutputStream(
        file,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {
    output.write(content);
} catch (IOException e) {
    throw new IllegalStateException("Unable to write binary file", e);
}
~~~

The four bytes in the example are the common header of a ZIP file. The byte stream writes those exact byte values without converting them into characters.

## 3. What is a character stream?

Character streams work with text instead of raw bytes. In Java, the two root abstract classes are:

- **Reader:** reads characters from a text source.
- **Writer:** writes characters to a text destination.

These classes are typically used when an application processes JSON, CSV, XML, configuration files, logs, or other textual content.

Some common classes:

| Class | Role |
|---|---|
| **FileReader** | Reads text from a file |
| **FileWriter** | Writes text to a file |
| **BufferedReader** | Reads characters through a buffer, with **readLine()** |
| **BufferedWriter** | Writes characters through a buffer, with **newLine()** |
| **StringReader** | Reads characters from a **String** |
| **StringWriter** | Collects characters into a **String**-backed buffer |
| **InputStreamReader** | Converts bytes from an **InputStream** into characters using a charset |
| **OutputStreamWriter** | Encodes characters into bytes and writes them to an **OutputStream** |

**Reader.read()** also returns an **int**: a value from **0** to **65535** representing a UTF-16 code unit, or **-1** at the end of the stream. This does not mean every read returns a complete Unicode character. A character outside the Basic Multilingual Plane, such as an emoji, may be represented by a surrogate pair consisting of two **char** units.

Example:

~~~java
String text = "Aé😀";

System.out.println(text.length()); // 4 UTF-16 char units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
~~~

Therefore, a Java **char** is not always equivalent to a single user-visible character. When processing Unicode text, distinguish among a **char** unit, a Unicode code point, and a grapheme cluster (user-perceived character).

## 4. Charset is the bridge between bytes and text

A charset defines the mapping between byte sequences and characters. The same sequence of bytes can produce different text if decoded using a different charset.

Common charsets:

| Charset | Characteristics |
|---|---|
| **UTF-8** | Variable-length Unicode encoding using 1 to 4 bytes per code point; standard for text files and data exchange |
| **UTF-16** | Unicode encoding using 16-bit units; some code points use a pair of units |
| **ISO-8859-1** | Single-byte encoding for a range of Western European characters |
| **US-ASCII** | 7-bit encoding for the basic ASCII character set |

There is no universal rule that one character always occupies one byte. Take the string **Aé😀** for example:

- **A** uses 1 byte in UTF-8.
- **é** uses 2 bytes in UTF-8.
- **😀** uses 4 bytes in UTF-8.

In total, the string has 3 Unicode code points, 4 UTF-16 **char** units, and 7 UTF-8 bytes.

~~~java
import java.nio.charset.StandardCharsets;

String value = "Aé😀";

byte[] encoded = value.getBytes(StandardCharsets.UTF_8);

System.out.println(value.length()); // 4
System.out.println(value.codePointCount(0, value.length())); // 3
System.out.println(encoded.length); // 7
~~~

### Why must you specify a charset?

If an application writes text using one charset but reads it using another, the content can suffer display corruption (mojibake), lose characters, or contain replacement characters. Results can also differ between a developer's machine and a production server if the program relies on the environment's default charset.

For data that needs to be exchanged or persisted long-term, choose an explicit charset, usually UTF-8:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = "Xin chào".getBytes(StandardCharsets.UTF_8);
String restored = new String(bytes, StandardCharsets.UTF_8);
~~~

Both operations use UTF-8, so they restore the original string accurately. Do not convert individual bytes to **char** by casting; doing so bypasses charset decoding rules and corrupts multi-byte characters.

## 5. Reading and writing text with Reader and Writer

For text files, Java NIO provides **Files.newBufferedReader** and **Files.newBufferedWriter**. These two methods let you specify the charset right when opening the file and return buffered streams.

### Reading text line by line

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "settings.txt");

try (BufferedReader reader =
         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to read text file", e);
}
~~~

**readLine()** returns the content of a single line and strips the line terminator. It returns **null** when no more lines remain. If the application needs to preserve line endings or process text character by character, use **read(char[])** instead of **readLine()**.

### Writing text

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "settings.txt");

try (BufferedWriter writer = Files.newBufferedWriter(
        file,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE)) {
    writer.write("theme=dark");
    writer.newLine();
    writer.write("language=vi");
    writer.newLine();
} catch (IOException e) {
    throw new IllegalStateException("Unable to write text file", e);
}
~~~

Meaning of the file open options:

- **CREATE:** creates the file if it does not exist.
- **TRUNCATE_EXISTING:** clears existing content before writing.
- **APPEND:** appends to the end of the file.
- **WRITE:** opens the file for writing.

**newLine()** writes the line terminator appropriate for the runtime environment. If a format requires a fixed line ending, such as a protocol requiring LF, write the exact string **"\n"** instead of relying on **newLine()**.

## 6. Bridging between byte streams and character streams

Data from files or sockets typically arrives as bytes, whereas business logic needs to process text. Java provides two bridge classes:

- **InputStreamReader:** receives bytes from an **InputStream**, decodes them according to a charset, and exposes characters as a **Reader**.
- **OutputStreamWriter:** receives characters through a **Writer**, encodes them according to a charset, and writes bytes to an **OutputStream**.

Example of reading text using an explicit bridge:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "message.txt");

try (Reader reader = new BufferedReader(
        new InputStreamReader(
            Files.newInputStream(file),
            StandardCharsets.UTF_8))) {
    char[] buffer = new char[2048];
    int count;

    while ((count = reader.read(buffer)) != -1) {
        processText(buffer, 0, count);
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to decode text", e);
}
~~~

**processText** represents the application's character-array processing logic. For most standard file-reading cases, **Files.newBufferedReader(path, charset)** is more concise. The bridge is useful when the byte source comes from another API or when you need to compose multiple stream layers.

Example of writing text through the bridge:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "message.txt");

try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(
            Files.newOutputStream(
                file,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE),
            StandardCharsets.UTF_8))) {
    writer.write("Data encoded with UTF-8");
    writer.newLine();
} catch (IOException e) {
    throw new IllegalStateException("Unable to encode and write text", e);
}
~~~

**OutputStreamWriter** performs the character-to-byte conversion. **BufferedWriter** reduces the number of small writes to the underlying stream. When closing the writer, the buffer is flushed down to the underlying stream before the resource is closed.

Do not create a new **InputStreamReader** for every byte or every small chunk of the same file. The decoder must maintain state across reads to properly handle multi-byte sequences and characters spanning buffer boundaries.

## 7. Buffering does not change the stream kind

Classes with the **Buffered** prefix add a buffer to reduce the number of accesses to the source or destination. They do not turn a byte stream into a character stream or vice versa:

- **BufferedInputStream** still reads bytes.
- **BufferedOutputStream** still writes bytes.
- **BufferedReader** still reads characters.
- **BufferedWriter** still writes characters.

Buffering typically improves performance when reading or writing many small pieces. However, data may still remain in the application buffer after a **write** call returns. Call **flush()** if you need to push buffered data down to the underlying stream before continuing; closing the stream also flushes according to the writer/buffer class contracts.

**flush()** does not mean the data has been durably synchronized to the storage device. If the application needs durability guarantees against failures, you must design appropriate synchronization mechanisms, such as using **FileChannel.force(...)** at the byte layer after flushing the writer. That is a separate requirement from choosing between a byte stream and a character stream.

## 8. Which stream type should you choose?

| Need | Recommended choice | Reason |
|---|---|---|
| Copying images, PDF, ZIP, audio | **InputStream** / **OutputStream** | Preserves the format's exact bytes |
| Reading JSON, CSV, XML, config files | **Reader** / **Writer** | Requires text decoding and encoding |
| Reading text from a socket or byte source | **InputStreamReader** with **Reader** | Selects the charset at the byte-text boundary |
| Writing text to a socket or byte sink | **OutputStreamWriter** with **Writer** | Encodes text according to the charset |
| Reading or writing binary formats with numeric fields | **DataInputStream** / **DataOutputStream** | Reads and writes primitive types following binary rules |
| Processing large files in chunks | Buffered streams | Avoids loading the entire file into RAM |

A practical rule of thumb:

- If the content is a binary format, use byte streams end to end.
- If the content is text, transition to a character stream at the decoding boundary and specify an explicit charset.
- If the application needs to verify signatures, checksums, or the byte layout of a text format, consider keeping a separate byte-processing path rather than assuming character strings preserve every original byte detail.

### Copying a binary file without altering content

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path source = Path.of("data", "photo.png");
Path target = Path.of("backup", "photo.png");

Files.createDirectories(target.getParent());

try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(
         target,
         StandardOpenOption.CREATE,
         StandardOpenOption.TRUNCATE_EXISTING,
         StandardOpenOption.WRITE)) {

    byte[] buffer = new byte[8192];
    int count;

    while ((count = input.read(buffer)) != -1) {
        output.write(buffer, 0, count);
    }
} catch (IOException e) {
    throw new IllegalStateException("Unable to copy file", e);
}
~~~

This snippet does not decode the data. Each read slice of bytes is written back unchanged. For simple file copy operations, **Files.copy(source, target, ...)** is also a high-level option; explicit streams are useful when you need to track progress, compute checksums, or transform data chunk by chunk.

## 9. Common mistakes

### Using Reader to read a binary file

A character stream must decode bytes according to a charset. Bytes of an image, ZIP, or compressed payload are not valid text in that charset. Decoding can alter the data and make it impossible to recover the exact original byte sequence.

### Casting individual bytes to char

Doing the following is wrong for general Unicode text:

~~~java
int value;
while ((value = input.read()) != -1) {
    char c = (char) value;
    // Treating c as a text character.
}
~~~

A single UTF-8 character can span multiple bytes. Casting each byte to **char** produces fragmented characters instead of performing UTF-8 decoding. Use **InputStreamReader** or the text-reading APIs on **Files**.

### Implicitly relying on the default charset

**FileReader** or **FileWriter** without an explicit charset can depend on the environment's default charset depending on the API and JDK version. When the same file is read across multiple machines, results can vary. Use **StandardCharsets.UTF_8** or the charset defined by the format.

### Assuming byte count equals character count

String length, code point count, and encoded byte count are three different quantities. Do not use **String.length()** to deduce text file size. If you need the UTF-8 byte size of a string, compute it on the result of **getBytes(StandardCharsets.UTF_8)**.

### Ignoring the actual number of bytes read

**InputStream.read(buffer)** and **Reader.read(buffer)** can return fewer elements than the buffer length. Process only the returned count. If you process the whole array, the unoverwritten tail may contain stale data.

### Forgetting to close streams or flush data

Unclosed streams can hold onto system resources and leave data stranded in buffers. Use **try-with-resources** to close streams automatically, even when exceptions occur. If you need to push data before continuing, call **flush()** at the appropriate writer or output stream layer.

### Using readLine when original formatting must be preserved

**BufferedReader.readLine()** strips line terminators. If you need to preserve exact CRLF, LF, or line break characters from the original file, read into a character array or keep the data as bytes depending on requirements.

## 10. Testing byte streams and character streams

Tests should verify both content and conversion behavior. With a JUnit temporary directory, you can write a UTF-8 text file and read it back using the same charset:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class TextFileTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void writesAndReadsUtf8Text() throws IOException {
        String expected = "Xin chào, Việt Nam — 😀";
        Path file = temporaryDirectory.resolve("message.txt");

        Files.writeString(file, expected, StandardCharsets.UTF_8);
        String actual = Files.readString(file, StandardCharsets.UTF_8);

        assertEquals(expected, actual);
    }
}
~~~

To test byte streams, you can write an array containing every value from **0x00** to **0xFF**, read it back, and compare using **assertArrayEquals**:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class BinaryFileTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void preservesAllByteValues() throws IOException {
        byte[] expected = new byte[256];
        for (int i = 0; i < expected.length; i++) {
            expected[i] = (byte) i;
        }

        Path file = temporaryDirectory.resolve("bytes.bin");
        Files.write(file, expected);

        byte[] actual = Files.readAllBytes(file);

        assertArrayEquals(expected, actual);
    }
}
~~~

In addition to the tests above, you should test:

- Text containing Vietnamese diacritics, emoji, and non-ASCII characters.
- Empty files and files larger than the buffer size.
- Text with LF and CRLF if the application must handle both forms.
- Binary data containing **0x00**, **0x80**, and **0xFF** bytes.
- Truncated or malformed files according to the format expected by the application.
- Reading and writing with the exact specified charset.

## 11. Principles to remember

- Files are stored as bytes; character streams add a decoding or encoding step for text.
- **InputStream** and **OutputStream** are for bytes; **Reader** and **Writer** are for characters.
- **InputStreamReader** and **OutputStreamWriter** are the bridges between the two models.
- A charset defines how bytes are converted to text; specify it explicitly, typically UTF-8.
- **char** is a UTF-16 code unit in Java, not always a complete Unicode code point.
- Buffers improve performance without changing the kind of data a stream processes.
- Use **try-with-resources**, check the actual number of elements read, and handle **IOException**.
- Do not decode binary data as text; do not manually cast individual bytes to **char**.
- Distinguish **flush()** from durable synchronization to the storage device.

## Self-check exercises

1. Why should a PNG file be copied using **InputStream** and **OutputStream** instead of **Reader** and **Writer**?
2. What values does **InputStream.read()** return? Why is its return type **int**?
3. At which processing step does **Reader** differ from **InputStream**?
4. Why should you specify **StandardCharsets.UTF_8** when reading and writing text?
5. For the string **Aé😀**, why do **String.length()**, the number of Unicode code points, and the number of UTF-8 bytes differ?
6. What are the roles of **InputStreamReader** and **OutputStreamWriter**?
7. Why must you not assume a single call to **read(buffer)** will fill the buffer?
8. Does **BufferedWriter.flush()** mean the data is durable across a power loss?
9. When you need to preserve exact line endings in a file, why might **readLine()** be unsuitable?

When choosing an I/O API, first determine whether the data is binary or text, then choose the corresponding stream and enforce the charset at the byte-text boundary. Making this decision clear from the start prevents data from being misinterpreted when the application runs in a different environment.
