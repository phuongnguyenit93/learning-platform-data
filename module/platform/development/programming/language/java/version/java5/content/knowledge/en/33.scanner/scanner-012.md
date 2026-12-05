# Blocking Behavior While Waiting for Input

## 1. Scanner Can Wait for the Source to Supply More Data

`Scanner` is a tool for reading text by token or by line. When the source is an in-memory string, reading operations usually complete immediately. However, when the source is `System.in`, a pipe, a socket, an `InputStream`, or a `Readable` capable of waiting for data, a reading operation can **block** until Scanner has enough information to return a result.

An important point is that Scanner does not merely wait for bytes or characters to appear. It must also determine the token or line boundary according to the current delimiter. For example, if the source has sent characters `42` without yet sending a space, newline, or EOF, Scanner may keep waiting because the numeric token could still be extended.

This blocking behavior must be understood when reading from a console, pipe, or live stream. It is not a Scanner bug. However, Scanner does not provide non-blocking reading APIs or per-call timeouts for `next()`/`hasNext()`. The application must design framing, timeouts, and cancellation policies at the data-source layer.

After this lesson, you will be able to:

- Distinguish a finished source from a source that temporarily has not supplied enough data.
- Explain why `hasNext()` can also block.
- Recognize how delimiters and line boundaries affect when a token/line completes.
- Distinguish waiting for data from EOF.
- Understand Scanner's timeout and interrupt limitations.
- Choose an appropriate reading approach for console, file, pipe, and socket.

## 2. What Does Blocking Mean?

An operation blocks when the calling thread must wait for an external condition before continuing. With Scanner, that condition is usually the source providing more characters, a token becoming complete, a line ending, or the source signaling EOF.

Simple example:

```java
Scanner scanner = new Scanner(System.in);

System.out.print("Enter command: ");
String command = scanner.nextLine(); // Có thể chờ người dùng nhập và nhấn Enter

System.out.println("Command: " + command);
```

On a typical terminal, `nextLine()` usually waits for the user to finish typing a line and press Enter. Actual input behavior also depends on the terminal and how the operating system feeds data to `System.in`.

A blocked thread does not execute statements following the read call until the operation returns or throws an error. If that thread is the sole worker of a processing pipeline, work depending on that worker must also wait.

## 3. Why Can hasNext() Also Block?

The name `hasNext()` easily leads readers to think it is an instant check. In reality, to answer whether a next token exists, Scanner may need to read more data from the source.

Scanner's contract states that both checking methods like `hasNext()` and data-retrieving methods like `next()` can block. Whether `hasNext()` blocks does not determine whether `next()` blocks; each call may need to read more depending on buffer and source state.

Methods that can wait for more data include:

- `hasNext()` and `next()`.
- `hasNextInt()`, `nextInt()`, and other typed check/read pairs.
- `hasNextLine()` and `nextLine()`.
- Methods checking or searching for tokens by `Pattern`.

Therefore, the snippet:

```java
while (scanner.hasNext()) {
    process(scanner.next());
}
```

is not a non-blocking polling loop. On a live source, `hasNext()` can wait until the next token is complete or the source terminates.

## 4. Token Boundaries Determine When Scanner Returns

Scanner must determine where a token ends. That boundary is decided by the active delimiter. With the default delimiter, whitespace usually ends a token.

For example, suppose a source is delivering data in pieces:

| Data arrived so far | Possible state |
| --- | --- |
| No characters yet | Scanner must wait for data |
| `42` while source remains open, no delimiter yet | Scanner may keep waiting because the token might grow longer |
| `42 ` | Whitespace completes token `42` |
| `42` then source signals EOF | EOF completes the final token |
| `4x ` | Token is complete but cannot be converted to an integer |

If the delimiter is changed to a comma, token `42` may remain incomplete until Scanner receives a comma or EOF. With delimiter `\\s+`, Scanner waits for matching whitespace or EOF.

### 4.1. hasNextInt() Can Wait for a Delimiter

Illustrative example with a character pipe. The producer writes `42`, flushes, waits briefly, and then writes a newline. The consumer calls `hasNextInt()` on Scanner:

```java
import java.io.IOException;
import java.io.PipedReader;
import java.io.PipedWriter;
import java.util.Scanner;

public class ScannerBlockingDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        final PipedReader reader = new PipedReader();
        final PipedWriter writer = new PipedWriter(reader);
        final Scanner scanner = new Scanner(reader);

        Thread producer = new Thread(new Runnable() {
            public void run() {
                try {
                    writer.write("42");
                    writer.flush();

                    // Minh họa khoảng thời gian token chưa có delimiter.
                    Thread.sleep(500L);

                    writer.write(10); // newline
                    writer.flush();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                } catch (IOException ex) {
                    throw new RuntimeException(ex);
                } finally {
                    try {
                        writer.close();
                    } catch (IOException ignored) {
                    }
                }
            }
        }, "input-producer");

        producer.start();

        try {
            System.out.println("Waiting for integer token...");
            if (scanner.hasNextInt()) {
                System.out.println("Value: " + scanner.nextInt());
            }
            producer.join();
        } finally {
            scanner.close();
        }
    }
}
```

The producer wrote the two characters `42`, but has not sent a delimiter. The consumer can stay blocked in `hasNextInt()` until the newline is written. When the newline arrives, the token is complete and Scanner can determine it is an integer.

The 500 ms wait is only to make the phenomenon clear in the example. Real applications should not rely on `sleep()` to synchronize data; producers and consumers need an explicit data-transfer protocol.

### 4.2. The Final Token Can Be Completed by EOF

If the source ends immediately after `42`, Scanner can treat EOF as the boundary ending the final token. Therefore, a finished file source usually does not need a trailing space at the end of the file to read the last token.

Conversely, a pipe or socket that remains open does not signal EOF merely because no new bytes are currently available. If the writer keeps the source open and does not send a delimiter, Scanner can keep waiting.

## 5. Line Boundaries and nextLine()

`nextLine()` reads the remainder of the current line. When the source has neither sent a line separator nor signaled EOF, the call can block.

Example:

```java
Scanner scanner = new Scanner(System.in);
System.out.print("Enter a message: ");
String message = scanner.nextLine();
```

The application typically only receives a result after the user finishes the line with Enter or the source ends. `hasNextLine()` can also wait; it is not an instant check of whether characters are currently in the buffer.

With data coming from a socket or pipe, determine whether the protocol uses newlines as message boundaries or another framing scheme. If the producer never sends a newline and never closes the source, `nextLine()` can wait indefinitely.

## 6. Data Sources and Blocking Behavior

| Source | Common waiting behavior | Points to note |
| --- | --- | --- |
| `String` | Does not wait on external I/O | Content is already available and has an endpoint |
| `StringReader` | Normally does not wait on external sources | Character data is in memory |
| `File` / `Path` | Can wait on filesystem read operations | Speed and latency depend on device, filesystem, and cache |
| `System.in` | Can wait for user or pipe to supply data | Do not close arbitrarily if other components still use it |
| `PipedReader` / `PipedInputStream` | Waits for producer to write more data | If producer does not write a delimiter or close, consumer may wait |
| Socket input stream | Waits for network data | Needs timeout and framing at the socket/protocol layer |
| Custom `Readable` | Depends on implementation | Scanner constructor does not turn a blocking source into non-blocking |

A source that already has partial data can still cause Scanner to wait. Having bytes/characters in the buffer is not necessarily enough to complete a token or line.

## 7. Distinguishing No Data Yet from EOF

With a blocking source, Scanner usually waits until enough data arrives or it knows the source has terminated. It does not provide a separate result meaning "no data right now, try again later."

Distinguish three situations:

1. **Token/line is complete:** Scanner can return a result.
2. **Source is still open but lacks enough data:** Scanner may continue blocking.
3. **Source has ended (EOF):** Scanner knows no new data remains; the final token may be completed or checking operations return false.

Example checking EOF:

```java
while (scanner.hasNext()) {
    String token = scanner.next();
    process(token);
}

// Khi vòng lặp kết thúc bình thường, Scanner đã xác định không còn token.
```

On a finite file, this loop normally runs until EOF. On an open socket or pipe, the loop may wait a long time at `hasNext()` after the last current token because the source has not signaled termination.

Do not use `InputStream.available()` to infer Scanner will definitely not block. This value only estimates bytes readable without blocking from certain stream types; it does not determine token completeness, does not replace delimiters, and is not a general readiness mechanism for all sources.

## 8. Scanner Has No Built-In Timeout for Read Operations

Scanner constructors and read methods do not accept a timeout for individual `next()` or `hasNext()` calls. If the source neither sends enough data nor terminates, the thread can wait indefinitely.

Timeouts must be configured at the source or protocol layer. For example, a socket can configure `setSoTimeout()` to limit how long a single read waits:

```java
import java.io.IOException;
import java.net.Socket;
import java.util.Scanner;

public class SocketScannerExample {
    public static void readLines(String host, int port)
            throws IOException {
        Socket socket = new Socket(host, port);
        Scanner scanner = null;
        try {
            socket.setSoTimeout(3000);
            scanner = new Scanner(socket.getInputStream(), "UTF-8");
            while (scanner.hasNextLine()) {
                System.out.println(scanner.nextLine());
            }

            IOException failure = scanner.ioException();
            if (failure != null) {
                // Có thể là SocketTimeoutException hoặc lỗi I/O khác.
                throw failure;
            }
        } finally {
            if (scanner != null) {
                scanner.close(); // Đóng nguồn đọc gắn với socket.
            } else {
                socket.close();
            }
        }
    }
}
```

This is an example of where to place a timeout, not a read loop that can continue endlessly after each timeout expiration. `setSoTimeout()` bounds the time of one blocked socket read, not the total deadline for an entire message. When an IOException occurs from the source, Scanner saves the latest exception and treats input as ended; the exception can be retrieved with `ioException()`. Consequently, if a timeout must be treated as a temporary state to resume reading the socket afterward, do not use Scanner as the primary reading layer. Read directly from the socket and manage timeouts, framing, and retries yourself.

Closing Scanner in the example also closes the read source attached to the socket. If Scanner creation fails, the finally block closes the socket directly. This keeps a single place responsible for closing resources in each branch.

## 9. Interrupts and Canceling Waiting Operations

Do not assume `Thread.interrupt()` always makes a blocked Scanner call return immediately. Interrupt responsiveness depends on the source type and underlying I/O operation. Many traditional InputStreams have no contract for canceling reads on interrupt.

`Future.cancel(true)` also mainly requests interrupting the thread executing the task. It does not guarantee a read operation from a source that does not support interrupts will stop. If cancellation is needed, the application must have a source-control mechanism, such as:

- Closing the socket or stream owned by the task.
- Using timeouts at the socket or I/O API layer.
- Using channels with an appropriate interruptible contract.
- Explicitly managing resource ownership and closed state.

Closing the source from another thread may terminate some waiting read operations, though the outcome depends on the source's implementation. Do not rely on this behavior if the source API does not promise it. Also do not let multiple threads concurrently call methods on the same Scanner because Scanner is not safe for concurrent access without external synchronization.

## 10. Blocking Is Not Non-Blocking Polling

Some common misconceptions:

| Misconception | Actual behavior |
| --- | --- |
| `hasNext()` only inspects the current buffer | It may read more and block to determine the token |
| `hasNextLine()` returns false if no line is ready right now | It may wait for a line separator or EOF |
| `nextInt()` fails immediately upon receiving a few characters | It may wait for a complete token before converting |
| `while (scanner.hasNext())` is polling | This is usually a blocking read loop |
| No data currently available means EOF | An open source may just have sent no more data temporarily |
| `Thread.interrupt()` always cancels Scanner | The I/O source may not respond to interrupts |
| Using virtual threads turns Scanner into non-blocking | Virtual threads change waiting cost, not data-waiting semantics |

If you need to check readiness without blocking, you need source APIs with non-blocking semantics such as NIO `Selector` with appropriate channels. Scanner is not designed for that model.

## 11. Choosing a Reading Approach by Application Requirements

| Requirement | Suitable approach |
| --- | --- |
| Reading console line by line | Scanner or BufferedReader; accept waiting for user |
| Reading finite text files | Scanner when tokens/regex are needed; BufferedReader when processing line by line |
| Reading a pipe with a clear producer | Scanner if token/line framing is stable and producer will send delimiter/EOF |
| Reading a socket with timeouts and retries | Manage socket/InputStream directly; parse framing at protocol layer |
| Reading non-blocking channels | NIO channels and Selector; do not use Scanner for polling |
| Handling many concurrent blocking tasks | Consider virtual threads from Java 21, but still design timeouts and I/O cancellation |

BufferedReader can also block on `read()` or `readLine()`; replacing Scanner with BufferedReader does not by itself make reading non-blocking. The choice depends on tokenization needs, performance, and how the source is controlled.

### 11.1. Virtual Threads Do Not Eliminate the Need for Timeouts

Java 21 added virtual threads so the blocking thread-per-task model can serve many concurrent tasks at lower thread cost in suitable cases. A virtual thread waiting on Scanner is still waiting for data; it merely makes that waiting occupy fewer platform-thread resources in blocking operations supported by the runtime.

Virtual threads do not automatically:

- Create delimiters or framing for a protocol.
- Turn a socket without a timeout into one with a timeout.
- Bound business wait times.
- Guarantee `Future.cancel(true)` closes every source.

Timeouts, cancellation policies, and I/O source ownership are still required.

## 12. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Thinking `hasNext()` does not block | Thread may pause at the token-checking step | Treat Scanner as a blocking read API on blocking sources |
| Producer sends token without sending delimiter/EOF | Consumer may wait for a complete token | Define framing and send explicit separators |
| Using `nextLine()` with a source that never sends newlines | Call may wait infinitely | Specify a line terminator or use another framing |
| Mistaking an idle source for EOF | Ends processing prematurely or waits wrongly | Distinguish an open source from a terminated source |
| Using `available()` to decide Scanner can be called safely | Does not prove token/line is complete | Use readiness APIs suited to the source type |
| Expecting Scanner to provide its own timeout | No timeout exists on individual Scanner operations | Set timeout on socket/channel or protocol layer |
| Expecting interrupt to always cancel I/O | Source may not respond to interrupts | Close source or use I/O API with proper cancellation |
| Using `Future.cancel(true)` as a guarantee to close sockets | Interrupt does not necessarily cancel read | Manage socket and close it per cancellation policy |
| Using Scanner in a non-blocking NIO model | Scanner can wait and provides no readiness API | Use Selector and appropriate channels |
| Multiple threads reading one Scanner | Contention over read position and internal state | One reading owner; pass data via queue if needed |

## 13. Self-Check Exercises

1. Why can `hasNext()` block even though the method name sounds like just a check?
2. A source has written `42` without sending a delimiter and stays open. Why might `hasNextInt()` not return yet?
3. What changes if the producer sends a newline or closes the source after `42`?
4. Compare the token completion condition with the line completion condition of `nextLine()`.
5. Why is a `while (scanner.hasNext())` loop on a socket not a non-blocking polling loop?
6. Distinguish EOF from the state of a socket remaining open while not yet receiving more data.
7. Does Scanner have its own timeout for `nextLine()`? If a socket timeout is needed, where should it be placed?
8. When a socket timeout raises IOException, how does Scanner handle the source error and through which API is the error retrieved?
9. Why does `Future.cancel(true)` not guarantee every waiting Scanner operation stops?
10. When should NIO Selector be used instead of Scanner?
11. What do virtual threads help with when there are many blocking tasks, and what problems still must be solved?
12. Design framing for a pipe sending multiple messages: choose newline or a custom delimiter, and how should EOF be signaled?

## 14. Principles for Modern Java

- Treat Scanner as a reading API that can block when the source needs to supply more data.
- Do not treat `hasNext()` or `hasNextLine()` as non-blocking checks.
- Design delimiter or line framing so tokens/messages have explicit endpoints.
- Distinguish incomplete tokens, a source temporarily having no data, and EOF.
- Do not use `InputStream.available()` to infer Scanner will not block.
- Scanner has no built-in timeout; place timeouts at the source or protocol layer.
- Check `ioException()` when the source can raise I/O errors or timeouts.
- Design cancellation based on actual source capabilities; interrupts do not guarantee canceling all I/O.
- Only one component should own Scanner and its read source; avoid concurrent access without synchronization.
- Use NIO Selector for non-blocking needs; Java 21+ virtual threads support blocking models at large scale but do not replace timeouts and framing.

## References

- [Java SE 25 API – Scanner](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Scanner.html) — blocking behavior of token/line operations, delimiters, `ioException()`, and source management.
- [Java SE 25 API – InputStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStream.html) — byte-reading contract and EOF state.
- [Java SE 25 API – Socket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/Socket.html) — `setSoTimeout()` and timeouts when reading sockets.
- [Java SE 25 API – Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — task cancellation requests and limits of cancellation.
- [Java SE 25 API – Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html) — multiplexing for non-blocking channels.
- [Java SE 25 API – Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html) — platform threads, virtual threads, and interrupts.
