# Input Sources: String, Readable, InputStream, and File

## 1. Scanner Can Read from Many Types of Sources

**Scanner** is a utility class in the **java.util** package for reading text and parsing data into tokens or lines. This class was introduced in Java 5 and remains useful in modern Java, especially for moderately sized input data, command-line tools, simple configuration files, and data with clear delimiters.

A Scanner can read from:

- An in-memory **String**.
- An object implementing the **Readable** interface, such as **StringReader** or **BufferedReader**.
- A byte stream **InputStream** such as **System.in** or a network stream.
- A **File** or **Path** on the file system.

Each source type has different Scanner creation rules, charset selection, and resource-closing behavior. It is necessary to clearly determine who owns the data source to avoid accidentally closing a stream that another component is still using.

## 2. Reading from String

When data is already in memory as a string, pass the string directly to the constructor:

```java
import java.util.Scanner;

public class ScannerFromString {
    public static void main(String[] args) {
        String input = "Lan 28 Hanoi";
        Scanner scanner = new Scanner(input);
        try {
            String name = scanner.next();
            int age = scanner.nextInt();
            String city = scanner.next();
            System.out.println(name + " " + age + " " + city);
        } finally {
            scanner.close();
        }
    }
}
```

The **Scanner(String)** constructor treats the string's content as the input source. By default, Scanner splits tokens by whitespace, so successive next calls return Lan, 28, and Hanoi.

### 2.1. A String Is Not a File Name

```java
Scanner scanner = new Scanner("data.txt");
```

The snippet above only reads the character string data.txt; it does not open a file of that name. To read a file, you must use a constructor accepting File or Path. This is an important distinction when the input source comes from configuration.

A String source is suitable when parsing a configuration line already loaded into memory, sample data in tests, strings returned by APIs, or small text generated in the program. There is no external file or stream to close, though calling close still marks the Scanner as closed; subsequent read operations throw IllegalStateException.

## 3. Reading from Readable

**Readable** is an abstract interface representing a character source that can be read into a CharBuffer. The **Scanner(Readable)** constructor lets Scanner work with many character sources without knowing the concrete class.

Common Readable implementations:

- **StringReader**: reads characters from a String.
- **BufferedReader**: reads buffered text from a Reader.
- **CharBuffer**: reads from a character buffer.
- Custom Readers or character sources implementing Readable.

Example:

```java
import java.io.StringReader;
import java.util.Scanner;

public class ScannerFromReadable {
    public static void main(String[] args) {
        StringReader source =
                new StringReader("order-17 3 149.50");
        Scanner scanner = new Scanner(source);
        try {
            String orderId = scanner.next();
            int quantity = scanner.nextInt();
            double unitPrice = scanner.nextDouble();
            System.out.println(orderId + " " + quantity + " " + unitPrice);
        } finally {
            scanner.close();
        }
    }
}
```

Scanner reads characters through the Readable contract. It does not need to know whether the source is a StringReader or another Reader.

### 3.1. Combining BufferedReader

If you already have a Reader to reuse, you can wrap it with BufferedReader and pass it to Scanner:

```java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.Scanner;

public class ScannerFromBufferedReader {
    public static void main(String[] args) throws IOException {
        BufferedReader reader =
                new BufferedReader(new FileReader("orders.txt"));
        Scanner scanner = new Scanner(reader);
        try {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        } finally {
            scanner.close();
        }
    }
}
```

The example uses FileReader to illustrate a Reader source. In modern applications, when you need to control a file's charset, create an InputStreamReader with an explicit charset and wrap it with BufferedReader. Closing Scanner will close the source Reader if the source implements Closeable; do not continue using the reader afterward.

## 4. Reading from InputStream

**InputStream** provides bytes, whereas Scanner parses text. When given an InputStream, Scanner must decode bytes into characters using a charset.

```java
Scanner scanner = new Scanner(System.in);
```

The constructor above uses the platform's default charset. For data with a known encoding, specify the charset explicitly:

```java
import java.io.InputStream;
import java.util.Scanner;

public class ScannerFromInputStream {
    // Hợp đồng của phương thức: read nhận quyền sở hữu input và sẽ đóng nó.
    public static void read(InputStream input) {
        Scanner scanner = new Scanner(input, "UTF-8");
        try {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }
        } finally {
            scanner.close();
        }
    }

    private static void process(String line) {
        System.out.println(line);
    }
}
```

The constructor accepting a charset name avoids depending on the runtime machine's default configuration. The example above uses an overload available since Java 5. If the charset name is unsupported, the constructor can throw IllegalArgumentException.

If input is only borrowed from the caller and the caller needs to keep using it after the call, do not apply the pattern of closing Scanner inside this method. Design a clear ownership contract; Scanner has no close mode that keeps a Closeable source open.

### 4.1. InputStream Ownership

When close is called on Scanner, Scanner closes the underlying source if that source implements Closeable. With InputStream, this usually means the byte stream is also closed.

- If a method opens the InputStream itself and owns it, the method should close Scanner when finished.
- If the InputStream is passed in by the caller and the caller still needs it after the method finishes, do not close Scanner in a way that closes that stream. The method contract must state resource ownership clearly.
- For System.in, this is typically an application-wide shared stream. A data-reading function should not arbitrarily close a Scanner wrapping System.in if other parts still need to read.

Example of a console data-reading snippet:

```java
Scanner console = new Scanner(System.in);
System.out.print("Enter user name: ");
String userName = console.nextLine();
System.out.println("Hello " + userName);

// Không đóng console ở đây nếu ứng dụng còn cần System.in.
```

The decision to close System.in belongs to the component that owns standard input, and should not be hidden inside a data-reading helper.

### 4.2. Scanner and I/O Errors

When the source throws IOException while reading, Scanner saves the error and usually treats the source as having reached the end of data instead of throwing IOException directly from token-reading methods. You can inspect the last error using ioException:

```java
Scanner scanner = new Scanner(input, "UTF-8");
try {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
    if (scanner.ioException() != null) {
        throw new IllegalStateException(
                "Could not read the input source",
                scanner.ioException());
    }
} finally {
    scanner.close();
}
```

Do not treat hasNextLine returning false as always meaning a normal EOF was read. For sources that can encounter errors, check ioException after reading to distinguish normal termination from an I/O error recorded by Scanner.

## 5. Reading from File

Scanner has constructors accepting **File**. These constructors open the file for reading text:

```java
import java.io.File;
import java.io.FileNotFoundException;
import java.util.Scanner;

public class ScannerFromFile {
    public static void main(String[] args) {
        Scanner scanner = null;
        try {
            scanner = new Scanner(new File("users.txt"), "UTF-8");
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
            if (scanner.ioException() != null) {
                throw new IllegalStateException(
                        "Error while reading users.txt",
                        scanner.ioException());
            }
        } catch (FileNotFoundException ex) {
            System.err.println("Cannot open users.txt: " + ex.getMessage());
        } finally {
            if (scanner != null) {
                scanner.close();
            }
        }
    }
}
```

The Scanner(File, String) constructor opens the file and decodes it using the specified charset. The example uses UTF-8 so results do not depend on the operating system's default charset. If the file cannot be opened, the constructor throws FileNotFoundException. Scanner owns the reading stream it opens for File; closing Scanner closes the file stream.

### 5.1. Reading Files by Token or by Line

If the file contains whitespace-separated data:

```java
Scanner scanner = new Scanner(new File("scores.txt"), "UTF-8");
try {
    while (scanner.hasNext()) {
        String student = scanner.next();
        int score = scanner.nextInt();
        System.out.println(student + ": " + score);
    }
} finally {
    scanner.close();
}
```

If the file is free-form text or each line has its own structure, reading line by line is usually easier to control:

```java
Scanner scanner = new Scanner(new File("messages.txt"), "UTF-8");
try {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        parseMessage(line);
    }
} finally {
    scanner.close();
}
```

Reading by line preserves spaces within a line and allows delegating per-line parsing to a separate function. Reading by token is suitable when whitespace is genuinely the delimiter of the data format.

## 6. Reading from Path in Modern Java

Starting in Java 7, NIO.2 added **Path** to represent file paths. Scanner has constructors accepting Path, which is convenient when the application already uses the java.nio.file API:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public class ScannerFromPath {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("config", "service.txt");
        try (Scanner scanner = new Scanner(path, "UTF-8")) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        }
    }
}
```

This example uses try-with-resources, added in Java 7. This is a modern extension, not Java 5 syntax. If you need to keep code compatible with Java 5, use the try/finally pattern shown in the File example above.

Path is convenient when combined with Files, normalizing paths, or working with multiple filesystem providers. Scanner remains the text-reading tool; Path is simply a way to represent the file source.

## 7. Charset: Decoding Bytes into Characters

A charset determines how a sequence of bytes is interpreted into characters. If a writer writes UTF-8 but a reader decodes with a different charset, Vietnamese data can suffer corrupted diacritics or replacement characters.

For byte sources such as InputStream or File, specify the charset when the data format specifies a concrete charset:

```java
Scanner scanner = new Scanner(new File("customers.txt"), "UTF-8");
```

For sources that are already characters such as String or Readable, data has already been decoded before Scanner receives it. Charset is no longer a parameter of the Scanner constructor in that case.

Principles:

- State the charset explicitly in the file or protocol specification.
- Use the same charset when writing and reading.
- Avoid depending on the machine's default charset.
- Do not use Scanner to read binary data.
- For formats with complex byte rules, use appropriate byte/NIO APIs and then decode in a controlled manner.

## 8. Tokens, Lines, and Delimiters When Reading from Sources

Scanner supports two reading modes:

- next gets the next token under the current delimiter.
- nextLine gets the remainder of the current line.

By default, the delimiter is whitespace. It can be changed with useDelimiter:

```java
String csv = "alice,28,Hanoi";
Scanner scanner = new Scanner(csv);
scanner.useDelimiter(",");
try {
    String name = scanner.next();
    int age = scanner.nextInt();
    String city = scanner.next();
    System.out.println(name + " " + age + " " + city);
} finally {
    scanner.close();
}
```

Scanner uses regular expressions for delimiters. This is convenient for simple formats but does not turn Scanner into a full CSV parser. CSV with quotation marks, delimiters inside fields, escapes, and newlines inside fields requires a parser that properly understands the CSV grammar.

### 8.1. Avoid Mixing nextInt and nextLine Without Handling Newline

```java
Scanner scanner = new Scanner("25" + ((char) 10) + "Nguyen An");
int age = scanner.nextInt();
String name = scanner.nextLine();
```

After nextInt, the numeric token has been taken, but the end-of-line separator remains in the source. The nextLine call immediately afterward may return an empty string because it reads the remainder of the current line. If you want to read the next line, you must consume the remainder of the previous line:

```java
int age = scanner.nextInt();
scanner.nextLine(); // Tiêu thụ phần còn lại của dòng chứa số
String name = scanner.nextLine();
```

Or read everything with nextLine and parse each line yourself. The second approach is usually easier to control with interactive input.

## 9. Checking Data Before Reading

The hasNext... methods allow checking whether the next piece of data exists or can be converted to the desired type:

```java
Scanner scanner = new Scanner("42 forty 17");
try {
    while (scanner.hasNext()) {
        if (scanner.hasNextInt()) {
            int value = scanner.nextInt();
            System.out.println("number=" + value);
        } else {
            String token = scanner.next();
            System.out.println("text=" + token);
        }
    }
} finally {
    scanner.close();
}
```

If nextInt is called when the next token is not an integer, Scanner throws InputMismatchException. After a mismatch error, the invalid token has not been consumed; you can call next to skip or handle that token.

Scanner may wait for more data when the source is an interactive stream. hasNext or hasNextLine will not necessarily return immediately if Scanner cannot yet determine that the token/line is complete, for example when reading from a terminal or an unclosed pipe.

## 10. Lifecycle and Closing Sources

Scanner implements Closeable. When closing Scanner:

- Scanner transitions to the closed state.
- Subsequent read operations will throw IllegalStateException.
- If the underlying source implements Closeable, Scanner calls close on that source.

| Source | Example | When Scanner closes |
| --- | --- | --- |
| String | Scanner from a string | No external stream to close |
| Non-Closeable Readable | Custom character source without close | Scanner closes, but there is no close on the source |
| Closeable Readable | StringReader, BufferedReader | Closes the source Reader |
| InputStream | System.in, file/network stream | Closes the source InputStream |
| File or Path | Scanner constructor opens the file | Closes the file stream opened by Scanner |

The rule is that the component owning the resource decides when to close it. Do not close a Scanner wrapping a shared source if doing so breaks reading for other components.

## 11. Limitations to Know

- Scanner is not designed for concurrent access by multiple threads; if shared among threads, external synchronization or a dedicated ownership model is needed.
- Do not create multiple Scanners reading the same InputStream. Each Scanner may read ahead and buffer data; they will compete to consume the same source.
- Scanner is convenient for tokens and moderate data, but regex parsing can be costly for very large files or high throughput.
- For large files that only need line-by-line processing, BufferedReader is usually simpler and more efficient.
- For binary data, use InputStream, ByteBuffer, or NIO APIs, not Scanner.
- Scanner does not automatically validate business meaning of data. Values read still need domain-range checks, length limits, and security rules.

## 12. Common Mistakes

| Mistake | Cause | Remedy |
| --- | --- | --- |
| Using Scanner with the string input.txt to open a file | This constructor reads String content | Use a constructor accepting File or Path |
| Not specifying charset for byte sources | Results depend on the default charset | Use an overload accepting a charset name |
| Closing Scanner wrapping System.in in a shared helper | Standard input is closed for other parts of the application | Clearly determine who owns System.in |
| Not closing Scanner reading a File | File resources can be held longer than needed | Close in finally or try-with-resources in Java 7+ |
| Thinking I/O errors are always thrown directly from next | Scanner saves I/O errors from the source | Check ioException after reading |
| Using nextLine right after nextInt | The remainder of the previous line has not been consumed | Read and discard the remainder or read by line from the start |
| Using Scanner for complex CSV | Delimiter regex does not handle full CSV grammar | Use a dedicated CSV parser |
| Using multiple Scanners on the same InputStream | Scanners compete and read ahead of each other's data | Have only one component own the reader/stream |
| Using Scanner for large files needing high throughput | Tokenization/regex cost is unsuitable | Consider BufferedReader or NIO |

## 13. Self-Check Exercises

1. Create a Scanner from a String containing name, age, and city; read the three tokens with the appropriate types.
2. Explain why the Scanner(String) constructor does not open a file.
3. Create a StringReader, pass it to Scanner via the Readable type, and read line by line.
4. Write a method accepting an InputStream, reading UTF-8, and clearly stating whether the method closes the stream.
5. Read a UTF-8 file using the Scanner(File, charsetName) constructor and handle FileNotFoundException.
6. Explain what happens to the source Reader when Scanner is closed.
7. Why should you not close a Scanner wrapping System.in in a utility function?
8. Describe how to check I/O errors saved by Scanner via ioException.
9. Write a snippet that reads an integer and then reads the next name line without getting an empty string.
10. When should BufferedReader be chosen instead of Scanner?

## 14. Principles for Modern Java

- Choose the constructor matching the source type: String, Readable, InputStream, File, or Path.
- Remember the String constructor reads string contents, not interpreting the string as a path.
- Specify an explicit charset for byte sources and text files.
- Clearly define which component owns the InputStream/Reader and is responsible for closing it.
- Check ioException after reading sources that can encounter I/O errors.
- Use hasNext... before conversions that can fail.
- Avoid mixing token and line APIs without handling the remaining delimiter.
- Do not share one Scanner across multiple threads or create multiple Scanners on the same stream.
- Use Scanner for moderate text data; consider BufferedReader/NIO or dedicated parsers for large volumes and complex formats.

## References

- [Java SE 25 API – Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — constructors for String, Readable, InputStream, File, Path; charset, delimiter, reading tokens/lines, close, and ioException.
- [Java SE 25 API – Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html) — character source contract.
- [Java SE 25 API – InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html) — byte source and stream lifecycle.
- [Java SE 25 API – BufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html) — buffered line-by-line text reading.
- [Java SE 25 API – Path](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html) — path representation in NIO.2.
