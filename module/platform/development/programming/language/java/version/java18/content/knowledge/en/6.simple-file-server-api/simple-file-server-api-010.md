# `createOutputFilter()`: Writing UTF-8 Logs to an OutputStream and Managing Target Stream Lifecycle

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — SimpleFileServer was added in Java 18 and remains in modern JDKs.  
> **Goal:** Create an output filter, understand that log data is written in UTF-8 to an OutputStream, choose a valid log level, and manage the stream in the right order relative to the HttpServer lifecycle.

## 1. What does createOutputFilter() return?

`SimpleFileServer.createOutputFilter(OutputStream out, OutputLevel outputLevel)` is a static factory method that returns a **post-processing Filter**. The filter logs information about HTTP exchanges processed through the context's handler chain.

API signature:

~~~java
public static Filter createOutputFilter(
        OutputStream out,
        SimpleFileServer.OutputLevel outputLevel)
~~~

Two parameters:

| Parameter | Role |
| --- | --- |
| `out` | Byte stream receiving log data. Can be `System.out`, a file stream, `ByteArrayOutputStream`, or an application-managed OutputStream. |
| `outputLevel` | Log detail level: `INFO` or `VERBOSE`. `NONE` is invalid for this factory. |

The result is a `Filter` that can be attached to `HttpContext.getFilters()`. The filter does not create a server, create a context, or determine the address/port. The application must create the server, attach the filter to the right context, and call `start()`.

## 2. The UTF-8 contract: OutputStream accepts bytes, not characters

The Javadoc specifies that logs are written to the supplied OutputStream using **UTF-8**. This matters because `OutputStream` works with bytes; the stream itself carries no charset metadata like a Reader/Writer does.

Data flow:

~~~text
HTTP exchange
     |
     v
SimpleFileServer post-processing Filter
     |
     v
Encode log content as UTF-8
     |
     v
OutputStream out
     |
     +----> terminal (System.out)
     |
     +----> file
     |
     +----> memory (ByteArrayOutputStream)
     |
     +----> application-supplied destination
~~~

When reading the log back, decode the bytes as UTF-8 to recover text accurately:

~~~java
String text = Files.readString(logPath, StandardCharsets.UTF_8);
~~~

For bytes currently in memory:

~~~java
String text = new String(
        byteArrayOutputStream.toByteArray(),
        StandardCharsets.UTF_8);
~~~

Do not rely on the machine's default charset when reading log files if you want consistent results across Windows, Linux, and macOS. Even though modern JDKs have shifted the default charset of many APIs to UTF-8, specifying UTF-8 at the read site keeps the data contract explicit and avoids environment dependencies.

### Do not wrap the stream in a Writer to re-encode manually

The factory accepts an OutputStream and writes UTF-8 logs itself. There is no need to wrap the OutputStream in `OutputStreamWriter` or create a `PrintWriter` to convert charsets before passing it in. Pass the byte stream directly:

~~~java
OutputStream out = Files.newOutputStream(logPath);
Filter filter = SimpleFileServer.createOutputFilter(
        out, SimpleFileServer.OutputLevel.INFO);
~~~

When reading the file, specify `StandardCharsets.UTF-8`. Do not decode UTF-8 bytes into a string using another charset and write it back, as that can corrupt characters.

With `System.out`, the output filter still writes UTF-8 bytes. If the terminal displays garbled characters, check the encoding the terminal uses to decode bytes; it does not mean the filter wrote in a different default charset.

## 3. Choosing a valid OutputLevel

The `createOutputFilter` factory accepts:

| Value | Valid? | Content |
| --- | --- | --- |
| `OutputLevel.INFO` | Yes | Basic information logs following Common Logfile Format. |
| `OutputLevel.VERBOSE` | Yes | More detailed logs, including request/response headers and absolute path of the resource. |
| `OutputLevel.NONE` | **No** | Factory throws `IllegalArgumentException`. |

If you do not want logging, **do not attach an output filter** to the context. This is the recommendation stated in the Javadoc's API Note. Do not pass `NONE` expecting the filter to skip every exchange.

Exception cases:

- `out == null`: throws `NullPointerException`.
- `outputLevel == null`: throws `NullPointerException`.
- `outputLevel == OutputLevel.NONE`: throws `IllegalArgumentException`.

The more verbose the log level, the more data can be exposed. In particular, `VERBOSE` can log headers such as `Authorization`, `Cookie`, `Set-Cookie`, or custom headers containing tokens. Enable it only for diagnostics and with non-sensitive test data.

## 4. Attaching the output filter to an HttpContext

An output filter is attached **per context**, and does not automatically apply to every route on an HttpServer:

~~~java
HttpServer server = HttpServer.create(address, 0);
HttpContext files = server.createContext(
        "/files/", SimpleFileServer.createFileHandler(root));

Filter logFilter = SimpleFileServer.createOutputFilter(
        System.out, OutputLevel.INFO);
files.getFilters().add(logFilter);

server.start();
~~~

In the example:

1. The application creates an HttpServer.
2. The file handler is attached to the `/files/` context.
3. The output filter is added to the `files` context's filter list.
4. When a request is routed to this context, the filter logs after the handler finishes the exchange.

If the server also has a `/health/` context, that filter will not automatically log requests for `/health/`. To log the health endpoint, attach a filter to that context as well or use a shared application-managed logging mechanism.

## 5. Who owns and closes the OutputStream?

This is an important detail when using `createOutputFilter` in a long-running server.

The Javadoc states that the factory writes logs to the passed OutputStream, but does not transfer stream ownership to the Filter, nor does it promise that the Filter closes the stream when the server stops. Therefore, the safe design is that **the application providing the stream manages the stream's lifecycle**:

1. Open the OutputStream before the server accepts requests.
2. Create the filter with that stream and attach it to the context.
3. Keep the stream open for the entire time the server might process exchanges.
4. Stop the server first to stop accepting requests and allow in-flight exchanges to finish within the chosen timeout.
5. Only then flush/close the application-owned stream.

Do not close the stream while the server is still running. The filter is a post-processing filter, so logging occurs after the handler processes the exchange. If the application closes the stream too early, a completing request may try to write to an already-closed stream.

### Rules by stream type

| Passed stream | Who manages it? | How to finish |
| --- | --- | --- |
| `System.out` | Managed by JVM/process | Do not close. Do not wrap `System.out` in try-with-resources to close it. |
| `Files.newOutputStream(...)` | Application | Stop server, then close stream via try-with-resources or finally. |
| `FileOutputStream` opened by application | Application | Stop server, flush if needed, then close. |
| `ByteArrayOutputStream` used for testing | Application | Read `toByteArray()` after exchanges complete; close does not release OS resources, though keeping a clear lifecycle is still good practice. |
| Custom or network stream | Application/stream creator | Follow the stream's own contract; stop server before closing the target stream. |

### Why stop the server before closing the stream?

Suppose a request is being processed:

~~~text
Client request
     |
     v
HttpHandler processes file
     |
     v
Handler completes
     |
     v
Output filter writes log to out
~~~

If the application closes `out` before the processing chain finishes, the logging step can hit an IOException. The proper sequence is:

~~~text
server.stop(delay)
        |
        v
Stops accepting new requests / waits for exchanges within delay limit
        |
        v
Close application-owned OutputStream
~~~

`stop(delay)` has a wait timeout. If the delay expires before an exchange completes, do not assume every request finished successfully. For applications needing controlled shutdown, choose an appropriate delay and design in-flight request handling per system requirements.

The `createOutputFilter` Javadoc does not guarantee stream flush/close policies. If you need to read the log right after the server stops, the application should flush or close the stream under its own ownership before reading the file back.

## 6. Complete example: writing UTF-8 logs to a file

The following example:

- Creates a temporary directory holding served files.
- Creates a separate log file outside the root directory.
- Opens an OutputStream in append mode.
- Attaches `createOutputFilter(..., INFO)` to the file context.
- Sends a request with HttpClient.
- Stops the server before closing the log stream.
- Reads the log using UTF-8.

Save as `OutputFilterFileDemo.java`:

~~~java
import com.sun.net.httpserver.Filter;
import com.sun.net.httpserver.HttpContext;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;
import com.sun.net.httpserver.SimpleFileServer.OutputLevel;

import java.io.OutputStream;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;

public class OutputFilterFileDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("file-server-root-");
        Path logFile = Files.createTempFile("file-server-log-", ".txt");

        try {
            Files.writeString(
                    root.resolve("hello.txt"),
                    "Hello from SimpleFileServer",
                    StandardCharsets.UTF_8);

            // Application opens and owns the stream; log file is outside served root.
            try (OutputStream logOut = Files.newOutputStream(
                    logFile,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.APPEND)) {

                HttpServer server = HttpServer.create(
                        new InetSocketAddress(
                                InetAddress.getLoopbackAddress(), 0),
                        0);

                HttpContext files = server.createContext(
                        "/",
                        SimpleFileServer.createFileHandler(root));

                Filter output = SimpleFileServer.createOutputFilter(
                        logOut, OutputLevel.INFO);
                files.getFilters().add(output);

                server.start();
                try {
                    InetSocketAddress bound = server.getAddress();
                    InetAddress boundIp = bound.getAddress();
                    String host = boundIp.getHostAddress();
                    if (boundIp instanceof Inet6Address) {
                        host = "[" + host + "]";
                    }
                    URI uri = URI.create(
                            "http://" + host + ":" + bound.getPort()
                                    + "/hello.txt");
                    HttpRequest request = HttpRequest.newBuilder(uri)
                            .GET()
                            .build();
                    HttpResponse<String> response =
                            HttpClient.newHttpClient().send(
                                    request,
                                    HttpResponse.BodyHandlers.ofString(
                                            StandardCharsets.UTF_8));

                    if (response.statusCode() != 200) {
                        throw new AssertionError(
                                "Unexpected HTTP status: "
                                        + response.statusCode());
                    }
                    System.out.println("HTTP " + response.statusCode());
                    System.out.println("Body: " + response.body());
                } finally {
                    // Must stop server before try-with-resources closes logOut.
                    server.stop(1);
                }
            }

            // Read log after stream has been closed and flushed.
            String logText = Files.readString(
                    logFile, StandardCharsets.UTF_8);
            System.out.println("UTF-8 Log:");
            System.out.println(logText);
        } finally {
            try (var paths = Files.walk(root)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
            Files.deleteIfExists(logFile);
        }
    }
}
~~~

Compile and run with JDK 18 or later:

~~~bash
javac OutputFilterFileDemo.java
java OutputFilterFileDemo
~~~

The example uses a loopback address and port `0`, so there is no need to assume a fixed port. The URL is constructed from the actual address the server bound to; if the JDK picks IPv6 loopback, the host is enclosed in square brackets per URL syntax.

The log file is created outside `root`, so the file handler does not expose that log. After the response completes, the server stops; try-with-resources closes the stream and flushes data before the program reads the log.

## 7. In-memory testing example with ByteArrayOutputStream

In unit tests or learning examples, creating a log file on disk is unnecessary. `ByteArrayOutputStream` lets you capture log bytes in memory:

~~~java
ByteArrayOutputStream captured = new ByteArrayOutputStream();
Filter filter = SimpleFileServer.createOutputFilter(
        captured, SimpleFileServer.OutputLevel.INFO);

context.getFilters().add(filter);
~~~

After sending requests and ensuring the exchanges have finished:

~~~java
String logText = new String(
        captured.toByteArray(), StandardCharsets.UTF_8);
~~~

Advantages:

- Tests do not need to create and delete log files.
- You can verify the log contains the expected request path or status.
- Does not depend on the machine's default charset.

Do not assert the entire log line with timestamps, client addresses, or runtime-dependent formatting unless the test specifically targets those fields. Check only the stable parts the test actually cares about, such as the request method/path or status code.

## 8. System.out vs. file OutputStream: ownership differences

### Using System.out

~~~java
Filter filter = SimpleFileServer.createOutputFilter(
        System.out, OutputLevel.INFO);
context.getFilters().add(filter);
~~~

`System.out` is a shared process-wide stream. The application should not close it after stopping the server; simply stopping the server is enough. If `System.out` is used by multiple components, logs may interleave with other application output.

### Using a file stream

~~~java
try (OutputStream out = Files.newOutputStream(
        logFile,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND)) {
    Filter filter = SimpleFileServer.createOutputFilter(out, OutputLevel.INFO);
    context.getFilters().add(filter);
    // Keep out open for the entire time the server might write logs.
}
~~~

The snippet above only demonstrates opening the stream and creating the filter; in a real running program, you must call `server.stop(delay)` **before exiting the try-with-resources block**. Exiting the block while the server is still running closes the stream while the filter may still be invoked.

For long-term log files, design additional policies yourself:

- Place logs in a dedicated directory outside the served root.
- Control read/write permissions on log files.
- Rotate files and bound size if needed.
- Define retention periods and log deletion rules.
- Mask sensitive data before writing if business requirements dictate.

`createOutputFilter` accepts only an OutputStream; it provides no parameters for configuring rotation, retention, or redaction.

## 9. Common errors when managing streams

| Symptom | Cause | How to fix |
| --- | --- | --- |
| `IllegalArgumentException` when creating filter | Passed `OutputLevel.NONE`. | Omit the filter if no logging is needed. |
| `NullPointerException` | `out` or `outputLevel` is null. | Pass a valid stream and log level. |
| Log has garbled characters when read on another machine | Read with a charset other than UTF-8. | Use `Files.readString(path, UTF_8)` or `new String(bytes, UTF_8)`. |
| Log content not visible immediately on read | Stream is still open or data is buffered. | Stop server, then flush/close stream before reading. |
| IOException while writing logs | Stream closed, target errored, or destination unavailable. | Keep stream open while server runs; check target permissions and disk space. |
| Server still serves requests but logs are not written | Filter not attached to the handling context, or added too late. | Attach filter before `start()` to the right context. |
| Closing System.out causes other logs to vanish | Closed the shared process stream. | Do not close `System.out`. |
| Log file can be downloaded over HTTP | Log lies inside the served root directory. | Place logs outside root and restrict file permissions. |
| Concurrent requests writing to a custom stream fail | Custom stream does not support thread-safe concurrent writes. | Use a suitable stream or synchronize writes per the stream's contract. |

## 10. Recommended lifecycle workflow

For application-owned streams, keep the following order:

~~~text
1. Open OutputStream
       |
       v
2. Create createOutputFilter(out, INFO/VERBOSE)
       |
       v
3. Attach Filter to HttpContext
       |
       v
4. server.start()
       |
       v
5. Handle HTTP exchanges and write logs
       |
       v
6. server.stop(delay)
       |
       v
7. flush/close OutputStream
       |
       v
8. Read, archive, or rotate logs
~~~

If the stream is `System.out`, skip the close step. If the stream is a file or application-opened resource, use try-with-resources to close automatically after the server has stopped. If multiple servers/contexts share one stream, close it only after **all** servers that might write to it have stopped.

## 11. Self-check questions

1. What type does `createOutputFilter(out, level)` return, and at which stage of the exchange does the filter run?
2. Why are logs written to OutputStream in UTF-8 even though OutputStream handles only bytes?
3. Which OutputLevel values are valid for this factory? Why is NONE invalid?
4. Who should own and close a file OutputStream passed to the filter?
5. Why must the server be stopped before closing the log stream?
6. What is the lifecycle difference between `System.out` and an application-opened `FileOutputStream`?
7. When reading a log file, why should `StandardCharsets.UTF_8` be specified?
8. Why should the log file not be placed inside SimpleFileServer's `rootDirectory`?
9. If multiple contexts share the same filter/stream, when is it safe to close the stream?
10. Does `createOutputFilter` provide rotation, retention, or redaction out of the box?

**Hands-on exercise:** run `OutputFilterFileDemo`, inspect the generated log, and read it as UTF-8. Change `INFO` to `VERBOSE` on mock data to compare detail levels. Then intentionally close the log stream before sending a request to see why the wrong lifecycle breaks logging; restore the order of stopping the server before closing the stream.

## Official references

- [Oracle JDK 27 — `SimpleFileServer.createOutputFilter`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): OutputStream contract, UTF-8, post-processing filter, `OutputLevel.NONE`, and exceptions.
- [Oracle JDK 27 — `Filter`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/Filter.html): how filters participate in the HTTP exchange processing chain.
- [Oracle JDK 27 — `HttpContext`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpContext.html): per-context filter list.
- [Oracle JDK 27 — `HttpServer.stop(int)`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): stopping the server and wait delay for active exchanges.
- [Oracle JDK 27 — `OutputStream`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/OutputStream.html): write, flush, and close contract for byte streams.
- [Oracle JDK 18 — `SimpleFileServer`](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/SimpleFileServer.html): API introduced in Java 18.
