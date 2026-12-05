# Closing Scanner and Underlying Stream Ownership

## 1. Why Can Closing Scanner Affect Other Parts of an Application?

`Scanner` is an object for reading and parsing data. It can accept a string, file, byte stream, reader, or standard input as its source. Some sources are merely in-memory data; some hold external resources such as file descriptors, sockets, or the process's input stream.

When `scanner.close()` is called, Scanner marks the instance as closed. If the underlying source also implements `Closeable`, Scanner calls that source's `close()` method. Consequently, closing Scanner can simultaneously close the resource Scanner is reading from.

This is especially important with `System.in`. If a utility method creates a Scanner from `System.in` and closes it upon finishing, other parts of the application may no longer be able to read console input.

Design rule to remember: **the component that creates or is granted ownership of a source must decide when to close the source**. Scanner is usually the resource owner when it opens a file or receives a reader/stream whose ownership is transferred to it. For shared sources like System.in, an application-level owner is needed.

## 2. What Does Scanner.close() Do?

Scanner implements `Closeable` and `AutoCloseable`. When closed:

- Scanner transitions to the closed state and can no longer continue reading.
- If the underlying source implements `Closeable`, Scanner calls `close()` on that source.
- If the source does not implement `Closeable`, Scanner still closes itself, though there is no source close method to call.
- Calling `close()` multiple times on the same Scanner does not perform an effective repeated close; calls after already closed do nothing.

After Scanner closes, read or check operations such as `next()`, `hasNext()`, and `nextLine()` throw `IllegalStateException`. Do not reuse a closed Scanner.

Example:

```java
import java.util.Scanner;

public class ClosedScannerDemo {
    public static void main(String[] args) {
        Scanner scanner = new Scanner("Java 5");

        System.out.println(scanner.next());
        scanner.close();

        // scanner.next(); // IllegalStateException
    }
}
```

Closing a Scanner from a String closes no operating system resources because String is not a Closeable source. Even so, Scanner itself is still closed and cannot read further.

## 3. Relationship Between Scanner and the Underlying Source

Distinguish the Scanner object from the object it reads from:

```text
Ứng dụng
   |
   v
Scanner
   |
   v
Nguồn underlying
   |
   +-- File / Path mở thành luồng
   +-- InputStream
   +-- Reader
   +-- ReadableByteChannel
   +-- String hoặc Readable khác
```

Scanner is the orchestration layer for tokenization and parsing. It does not give every source the same lifecycle:

| Source Scanner receives | Can source be closed? | Consequence of Scanner.close() |
|---|---|---|
| `String` | Not Closeable | Closes Scanner, frees no external resource |
| `File` or `Path` via Scanner constructor | Scanner opens the file source | Closing Scanner closes the opened file source |
| `InputStream` | Usually implements Closeable | Closing Scanner closes the InputStream |
| `Reader` | Reader implements Closeable | Closing Scanner closes the Reader |
| `ReadableByteChannel` | Channel implements Channel/Closeable | Closing Scanner closes the channel |
| Custom `Readable` not implementing Closeable | Not necessarily | Scanner closes itself, cannot close the source |

The decision to close Scanner must be based on source ownership, not merely on which method the Scanner variable is declared in.

## 4. System.in Is a Process-Wide Shared Source

`System.in` is the standard input of the Java process. Many parts of an application may need to read data from this source: console menus, login prompts, administrative commands, or interactive tools.

Dangerous example:

```java
import java.util.Scanner;

public final class ConsoleHelper {
    public static String readName() {
        try (Scanner scanner = new Scanner(System.in)) {
            System.out.print("Ho ten: ");
            return scanner.nextLine();
        }
    }
}
```

After `readName()` returns, try-with-resources closes Scanner and Scanner closes `System.in`. Subsequent console reads elsewhere in the application may fail because the source is closed.

Do not let a utility function arbitrarily close a source it does not own. If Scanner is created from shared System.in, an application-level owner must manage the lifecycle of Scanner and the source.

## 5. Using One Long-Lived Scanner for System.in

A simple way to organize is to create a single Scanner at the composition root or console coordinator, then pass Scanner to functions that need to read.

```java
import java.util.Scanner;

public final class ConsoleApplication {
    public static void main(String[] args) {
        Scanner input = new Scanner(System.in);

        runMenu(input);
        // Thành phần sở hữu ứng dụng quyết định thời điểm đóng input.
    }

    private static void runMenu(Scanner input) {
        System.out.print("Lua chon: ");
        if (input.hasNextInt()) {
            int choice = input.nextInt();
            input.nextLine(); // Tiêu thụ phần còn lại của dòng.
            System.out.println("Da chon: " + choice);
        }
    }
}
```

Methods receiving Scanner via parameters only use it; they do not close it. Ownership remains with the component that created Scanner.

Do not create a new Scanner for each user prompt. Multiple Scanners reading `System.in` can buffer data ahead and cause reads to compete with one another.

## 6. When Can a Scanner on System.in Be Closed?

You can close a Scanner on System.in if the current component genuinely owns the entire lifecycle of console input and no other part still needs to read.

Example of a standalone console program that can close at the end of its lifecycle:

```java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public final class OneShotConsoleApp {
    public static void main(String[] args) {
        try (Scanner input =
                     new Scanner(System.in, StandardCharsets.UTF_8)) {
            run(input);
        } // Đóng System.in khi ứng dụng đã hoàn tất việc nhập.
    }

    private static void run(Scanner input) {
        System.out.print("Ten: ");
        if (input.hasNextLine()) {
            System.out.println("Xin chao " + input.nextLine());
        }
    }
}
```

The constructor accepting `Charset` directly exists since Java 10. With older versions, use the constructor accepting a charset name or wrap `System.in` with an `InputStreamReader` with an explicit charset.

The key condition is not whether the program uses try-with-resources, but whether the closing moment coincides with the end of source usage rights. In a test suite or an embedded application running in the same JVM with other components, do not close System.in if other tests/components still need it.

## 7. Passing Scanner into a Function: The Using Function Does Not Close It

If a function only borrows a Scanner created by the caller, do not close Scanner inside the function:

```java
import java.util.Scanner;

public final class UserInput {
    public static String readName(Scanner scanner) {
        System.out.print("Ho ten: ");
        return scanner.nextLine();
    }

    public static void main(String[] args) {
        try (Scanner scanner = new Scanner(System.in)) {
            String name = readName(scanner);
            System.out.println(name);
        }
    }
}
```

In the example:

- `main` creates Scanner and owns it.
- `readName` only borrows Scanner to read one value.
- `main` closes Scanner when finished.

This is a common resource-ownership convention: a function receiving a borrowed reference should not close the resource itself unless the API contract states that ownership is transferred.

If a function creates a Scanner internally from a file or Path dedicated to that task, the function can close Scanner because it also owns the opened source.

## 8. File and Path: Scanner Usually Owns the Opened Handle

When creating Scanner directly from File or Path, Scanner opens the source for reading. Place Scanner in try-with-resources so the file is closed on completion, early return, or exception.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ReadFile {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("users.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        } // Scanner đóng file đã mở.
    }
}
```

The `Scanner(Path, Charset)` constructor exists since Java 10. It lets you specify the charset explicitly and Scanner takes responsibility for closing the file source opened by the constructor.

If you use a File/Path constructor that does not accept a charset, decoding can depend on the environment's default charset. For data-exchange files, choose the charset according to the file format instead of leaving it implicit.

## 9. Scanner from InputStream: Closing Scanner Closes the Stream

When passing an already-open InputStream into Scanner, Scanner uses that stream as its source. Because InputStream usually implements Closeable, closing Scanner closes the stream.

```java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

public final class ReadStream {
    public static void read(InputStream source) {
        try (Scanner scanner =
                     new Scanner(source, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }
        } // source cũng được đóng.
    }

    private static void process(String line) {
        System.out.println(line);
    }
}
```

The constructor accepting `InputStream` and `Charset` exists since Java 10. The constructor accepting a charset name as a String exists since Java 5 and remains usable:

```java
Scanner scanner = new Scanner(source, "UTF-8");
```

If the caller needs to continue using the stream after the function returns, you cannot both close Scanner normally and expect the stream to stay open. The contract must state clearly who owns the stream and when it is closed.

## 10. Scanner from Reader: Closing Scanner Closes the Reader Chain

Reader is typically Closeable. When Scanner wraps a Reader, closing Scanner calls close on the Reader; the Reader typically proceeds to close the source it wraps.

```text
Scanner
  |
  v
BufferedReader
  |
  v
InputStreamReader
  |
  v
InputStream
  |
  v
File hoặc socket
```

Example:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class ScanReader {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("users.txt");
        BufferedReader reader =
                Files.newBufferedReader(path, StandardCharsets.UTF_8);

        try (Scanner scanner = new Scanner(reader)) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        } // Đóng Scanner đồng thời đóng reader và file.
    }
}
```

In this example, Scanner is the owner of the opened Reader. The caller does not use the Reader after Scanner closes.

You can use try-with-resources for both Reader and Scanner if you want to show two separate resources, though Reader will be closed through Scanner first and then try-with-resources calls close on Reader once more. With standard Readers, repeated closing is safe; for clear ownership, usually only one place takes responsibility for closing the source chain.

## 11. Scanner from String: Closing to End the Scanner Lifecycle

String resides in memory and does not implement Closeable. Closing a Scanner from a String closes no files or streams.

```java
import java.util.Scanner;

public final class ParseText {
    public static void main(String[] args) {
        String text = "An 25";

        try (Scanner scanner = new Scanner(text)) {
            String name = scanner.next();
            int age = scanner.nextInt();

            System.out.println(name + " - " + age);
        }
    }
}
```

Try-with-resources can still be used to standardize Scanner management style. However, there is no String to close or OS handle to release because the source is only in-memory data.

After closing, Scanner can no longer be used even though the original String remains intact and a new Scanner can be created from that String.

## 12. Custom Readables Are Not Necessarily Closeable

The `Scanner(Readable)` constructor accepts the Readable interface. This interface only describes character reading operations; it does not require implementing Closeable.

If the Readable source does not implement Closeable, Scanner has no method to close the source. Scanner still transitions to the closed state, while the source lifecycle is managed by another component.

```java
import java.nio.CharBuffer;
import java.util.Scanner;

public final class ReadableSource {
    public static void main(String[] args) {
        Readable readable =
                CharBuffer.wrap("Java Scanner");

        try (Scanner scanner = new Scanner(readable)) {
            System.out.println(scanner.next());
            System.out.println(scanner.next());
        }
    }
}
```

`CharBuffer` here holds no file descriptors or external streams. The example shows Scanner can read from a non-Closeable Readable.

If using a custom Readable that holds external resources, explicitly define a separate close/ownership interface or keep a reference to the resource owner. Do not assume Scanner.close() will release every kind of source it receives.

## 13. ReadableByteChannel and Closeable Sources

A ReadableByteChannel is a byte source with a lifecycle and implements Channel/Closeable. A Scanner receiving a channel can close the channel when Scanner closes.

General example:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.Files;
import java.util.Scanner;

public final class ScanChannel {
    public static void main(String[] args) throws Exception {
        Path path = Paths.get("input.txt");

        try (Scanner scanner = new Scanner(
                Files.newByteChannel(path),
                StandardCharsets.UTF_8.name())) {
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }
        }
    }
}
```

Scanner is created directly from ReadableByteChannel and owns the channel opened in the initializer expression. When Scanner closes, the channel is also closed.

In ordinary code, pick one class as the owner and avoid opening multiple wrappers just to read text. If using Scanner directly on a channel via the appropriate constructor, let Scanner manage closing the channel.

## 14. Try-with-resources and When Closing Happens

Try-with-resources automatically calls close when exiting the block, whether the block completes normally, returns, or throws an exception.

Try-with-resources was added in Java 7 and remains the standard way to manage resources in modern Java. `Scanner` itself dates from Java 5; examples using try-with-resources demonstrate current lifecycle management.

```java
try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
    process(scanner);
}
// scanner.close() được gọi tự động tại đây.
```

This is the recommended approach when a method owns the source and wants the lifecycle to end within the method scope.

Benefits:

- Not forgetting to close when exceptions occur.
- No need to write manual finally blocks for every resource.
- Usage scope and ownership scope are easy to see.
- Multiple resources are closed in the reverse order of declaration.

For shared sources, try-with-resources should only be placed at the final owner's scope. Do not wrap a Scanner borrowed from a caller inside try-with-resources, because doing so will close the caller's Scanner.

## 15. Do Not Close Resources Borrowed from a Caller

A method receiving Scanner as a parameter usually does not know whether the caller still needs to read further. Therefore, treat that Scanner as a borrowed resource by default.

Avoid:

```java
public static int readAge(Scanner scanner) {
    try (Scanner owned = scanner) { // Đóng Scanner do caller truyền vào.
        return owned.nextInt();
    }
}
```

Proper approach:

```java
public static int readAge(Scanner scanner) {
    if (!scanner.hasNextInt()) {
        throw new IllegalArgumentException("Age is not an integer");
    }

    return scanner.nextInt();
}
```

Caller manages lifecycle:

```java
try (Scanner scanner = new Scanner(System.in)) {
    int age = readAge(scanner);
    // Caller có thể tiếp tục dùng scanner cho các trường khác.
}
```

This convention also applies to Reader, InputStream, channels, and other resources: a function accepting a resource does not close it unless the API explicitly states ownership is transferred.

## 16. Multiple Scanners on the Same Source Can Cause Data Loss

Do not create independent Scanners on the same InputStream or Reader to split reading work:

```java
Scanner first = new Scanner(System.in);
Scanner second = new Scanner(System.in);

String one = first.nextLine();
String two = second.nextLine();
```

Each Scanner has its own state and buffer. The first Scanner may read ahead part of the data from the source into its buffer; the second Scanner cannot recover data already consumed by the first Scanner from the underlying source.

If one Scanner is closed, the source may be closed and the remaining Scanner can no longer read either.

Use one Scanner per source and distribute read data to other components. If parallel parsing is needed, read into independent records and put records into a queue for workers to process.

## 17. Closing Scanner Is Not a Flush Operation

Scanner is a reading object, not a writer. It has no output data to flush.

Concepts to distinguish:

- `close()` ends usage of Scanner and closes the underlying source if the source is Closeable.
- `flush()` applies to certain output streams/writers to push buffered write data to the destination.
- Closing a Reader/InputStream is not equivalent to flushing output.
- If an application both reads and writes through two separate resources, each resource has its own lifecycle.

Do not look for a flush method on Scanner. If data is written to a file or console, manage the corresponding writer/stream.

## 18. Scanner.close() and Source Read Errors

Scanner has an `ioException()` method to retrieve the last IOException thrown while reading the underlying source. Scanner can treat an IOException during scanning as end of input; if you need to distinguish normal EOF from an I/O error, check this method after the read loop.

Example:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Scanner;

public final class CheckedFileScan {
    public static void main(String[] args) throws IOException {
        Path path = Paths.get("input.txt");

        try (Scanner scanner =
                     new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                process(scanner.nextLine());
            }

            IOException failure = scanner.ioException();
            if (failure != null) {
                throw new IOException("Reading input failed", failure);
            }
        }
    }

    private static void process(String line) {
        System.out.println(line);
    }
}
```

`ioException()` reflects I/O errors recorded while Scanner reads the source. Do not treat loop completion as always meaning a successful read if the source can encounter I/O errors.

With String sources, I/O errors are not a normal scenario. With files, sockets, or custom Readables, maintain an appropriate error-handling policy.

## 19. When a Temporary Scanner Is Needed While Keeping the Source Open

Usually, the best approach is a long-lived Scanner managed by the owner. If an API forces creating a temporary Scanner while the underlying source must stay open after Scanner closes, you can pass a wrapper whose close does not close the delegate.

Example of an intentional adapter:

```java
import java.io.FilterInputStream;
import java.io.InputStream;

final class NonClosingInputStream extends FilterInputStream {
    NonClosingInputStream(InputStream input) {
        super(input);
    }

    @Override
    public void close() {
        // Không đóng input do thành phần khác sở hữu.
    }
}
```

Usage:

```java
Scanner scanner =
        new Scanner(new NonClosingInputStream(sharedInput), "UTF-8");

try {
    process(scanner);
} finally {
    scanner.close(); // Chỉ đóng wrapper; sharedInput vẫn mở.
}
```

This wrapper is only appropriate when the ownership contract is clearly defined. It does not solve the problem of multiple Scanners reading the same source and should not be used as a default way to evade lifecycle management.

If the source is System.in and the application has multiple input steps, it is usually simpler to keep one shared Scanner for the entire console lifecycle.

## 20. Resource Ownership Across Application Layers

An easy rule to apply is identifying the owner where the resource is opened:

| Situation | Owner should be | Who closes? |
|---|---|---|
| Scanner opens a file via Path | File-reading method or component | Scanner inside try-with-resources |
| Scanner wraps a newly created BufferedReader for its own use | File-reading component | Scanner or the owner managing the whole chain |
| Scanner receives shared System.in | Application / console coordinator | Application-level owner when input finishes |
| Scanner wraps Reader/InputStream passed by caller | Caller if the source is only borrowed | Caller closes |
| Scanner reads String | Scanner instance; String has no close lifecycle | Can close Scanner when done |
| Scanner receives a dedicated channel | Channel-opening component or Scanner per contract | Close exactly once per chosen ownership |
| Scanner reads non-Closeable Readable | Owner of the custom source | Owner of the Readable |

Ownership must be clear at API boundaries. Variable names or lexical variable scope do not by themselves prove ownership.

## 21. Checklist When Designing Data-Reading Functions

Before adding `scanner.close()`, answer:

1. Who created the underlying source?
2. Does the source implement Closeable?
3. Did Scanner open the source or merely wrap a source the caller already opened?
4. Does any other component still need the source after the current method finishes?
5. Does the current function own Scanner or merely borrow Scanner from the caller?
6. If Scanner is closed, will it close shared System.in, Reader, stream, or channel?
7. At which layer should try-with-resources be placed so closing scope matches resource lifetime?
8. Should ioException() be checked to distinguish read errors from EOF?
9. Are multiple Scanners reading the same source?
10. Have early-return, exception, and EOF paths been tested?

If the owner has not been determined, do not close the resource arbitrarily. Clarify the ownership contract in the API or restructure so a single component is responsible for opening/closing.

## 22. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Closing Scanner wrapping System.in inside a helper | Console input for other parts is closed | Caller/application owns shared Scanner |
| Each method creates a Scanner on System.in | Competing buffers and unpredictable input | Use one Scanner and pass it through methods |
| Function receives Scanner from caller and closes it itself | Caller cannot continue reading | Treat Scanner as a borrowed resource |
| Scanner opens a file without closing | Holds file handle longer than needed | Use try-with-resources |
| Thinking closing Scanner from String closes external resources | Misunderstands lifecycle | String is not Closeable; only Scanner closes |
| Thinking every Readable gets closed | May forget custom resources | Scanner only closes underlying source if it implements Closeable |
| Closing Scanner and continuing to call next | IllegalStateException | Do not reuse a closed Scanner |
| Declaring many wrappers and unclear multiple owners | Hard to tell who is responsible for closing | Pick one owner for the resource chain |
| Reading to end without checking I/O errors | May mistake read error for EOF | Check ioException() when source can fail |
| Using non-closing wrapper instead of clear ownership | Hides lifecycle and easily leaks sources | Only use adapter with an explicit contract |
| Thinking Scanner.close() is flush | Confuses reading and writing APIs | Manage writers/output streams separately |

## 23. Practice Exercises

**Scenario:** A console application has a menu, reads configuration from a UTF-8 file, and receives a Reader managed by another component. Design the Scanner lifecycle so each source is closed at the right time.

### Exercise A — Observing System.in Closure

1. Create a Scanner from System.in.
2. Close Scanner.
3. Try continuing to read from the same source with another Scanner.
4. Observe the error or behavior of the closed source.
5. Explain why helpers should not close shared Scanners.

### Exercise B — One Owner for Console Input

1. Create a single Scanner in main or the console coordinator.
2. Pass Scanner into multiple input functions.
3. Do not close Scanner inside functions receiving the parameter.
4. Close exactly once when the application finishes reading.
5. Test multiple input screens in the same process.

### Exercise C — Reading Files with try-with-resources

1. Create a UTF-8 file.
2. Create Scanner with Path and Charset.
3. Read until EOF.
4. Try returning early or throwing an exception during processing.
5. Verify Scanner is still closed when leaving the block.

### Exercise D — Borrowed Reader and Transferred-Ownership Reader

1. Create a BufferedReader from a file.
2. Pass Reader into Scanner.
3. Determine whether the caller or Scanner is the owner.
4. Close Scanner and observe the Reader.
5. Rewrite the API so the ownership contract is clearly expressed.

### Exercise E — Distinguishing Closeable and Readable Sources

1. Create Scanner from a String.
2. Create Scanner from a CharBuffer.
3. Create Scanner from a Reader.
4. Close each Scanner and determine which sources have a close lifecycle.
5. Explain the condition under which Scanner closes its underlying source.

**Completion criteria:** accurately explain the effect of Scanner.close(), identify the owner by source type, use try-with-resources at the right layer, avoid closing shared System.in, and avoid multiple Scanners on the same stream.

## 24. Key Takeaways

- Scanner implements Closeable/AutoCloseable; close terminates Scanner and closes the underlying source if the source implements Closeable.
- Closing a Scanner from an InputStream, Reader, channel, or file can close the source resource.
- A Scanner from String can still be closed, but there is no file descriptor or external stream to release.
- Readable is not necessarily Closeable; Scanner cannot close a source that does not provide a close operation.
- After closing, do not keep calling next/hasNext/nextLine on that Scanner.
- The component that creates or receives ownership of the source is responsible for closing it; functions merely borrowing Scanner from a caller do not close it themselves.
- System.in is a process-wide shared source; only close it when the application-level owner has finished all input operations.
- Use one Scanner for System.in and pass it through functions instead of creating multiple independent Scanners.
- For dedicated files/Paths, use try-with-resources to close the source as soon as finished.
- A Scanner wrapping a Reader typically closes the entire Reader chain and underlying source.
- Check ioException() if you need to distinguish I/O errors from EOF.
- Scanner is a reading API and has no flush; output writers/streams have their own lifecycle.
- A non-closing wrapper is only a special-purpose adapter; it does not replace a clear ownership contract.

### Standard References

- [Java SE API — Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html)
- [Java SE API — Closeable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Closeable.html)
- [Java SE API — AutoCloseable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/AutoCloseable.html)
- [Java SE API — InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html)
- [Java SE API — Reader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/Reader.html)
- [Java SE API — Readable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Readable.html)
- [Java SE API — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#newBufferedReader(java.nio.file.Path,java.nio.charset.Charset))
- [Java Language Specification — try-with-resources](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3)
