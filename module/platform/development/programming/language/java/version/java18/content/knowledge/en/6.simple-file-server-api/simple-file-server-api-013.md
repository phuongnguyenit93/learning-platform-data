# Managing Request Body, Response Body, and Closing HttpExchange in Custom Handlers

> **Chapter:** SimpleFileServer API  
> **Learning module:** JAVA_VERSION_JAVA18 — SimpleFileServer was added in Java 18; this lesson uses HttpExchange and HttpHandler to write custom endpoints alongside the file handler on modern JDKs.  
> **Goal:** Read and close the request body, send and close the response body, choose the right response length, finish the exchange safely, and avoid connection errors caused by improper stream management.

## 1. HttpExchange represents a single request/response exchange

When HttpServer receives an HTTP request and dispatches it to an HttpHandler, the handler receives an **HttpExchange** object. This object encapsulates both the incoming client request and the outgoing response the application must send back.

Commonly used APIs:

| API | Role |
| --- | --- |
| `getRequestMethod()` | Retrieves the HTTP method such as `GET`, `POST`, `HEAD`. |
| `getRequestURI()` | Retrieves the request URI. |
| `getRequestHeaders()` | Reads request headers; this header collection is immutable. |
| `getRequestBody()` | Gets an `InputStream` to read the request body bytes. |
| `getResponseHeaders()` | Gets a mutable `Headers` instance to prepare response headers. |
| `sendResponseHeaders(status, responseLength)` | Sends status and response headers while declaring how the body will be sent. |
| `getResponseBody()` | Gets an `OutputStream` to write the response body. |
| `close()` | Closes the request input stream and response output stream to finish the exchange. |

HttpExchange implements `AutoCloseable`, so it can be managed with `try-with-resources`. The request/response body contract and exchange closing rules existed in JDKs prior to Java 18 and continue to apply on modern JDKs.

## 2. Standard lifecycle of an exchange

The Javadoc describes the typical processing sequence:

~~~text
1. Read request method and request headers
                 |
                 v
2. Read request body via InputStream (if present)
                 |
                 v
3. Close request InputStream after reading
                 |
                 v
4. Set response headers
                 |
                 v
5. sendResponseHeaders(status, responseLength)
                 |
                 v
6. Get response OutputStream and write body
                 |
                 v
7. Close response OutputStream
                 |
                 v
8. Exchange ends
~~~

Two rules to remember:

- You must call `sendResponseHeaders(...)` **before** calling `getResponseBody()`.
- You must close the response output stream to end the exchange, even when the response sends no body. You can call `exchange.close()` to close both streams.

If the exchange is not finished, behavior is unspecified; typically resources may fail to be released or reused properly. Closing only the request stream without sending/closing a response leaves the exchange incomplete.

## 3. Reading the request body properly

`getRequestBody()` returns an `InputStream`. Calling the method multiple times on the same exchange returns the same stream, not a fresh copy of the request body.

Example reading the entire request body:

~~~java
byte[] requestBytes;
try (InputStream input = exchange.getRequestBody()) {
    requestBytes = input.readAllBytes();
}
~~~

`readAllBytes()` reads until EOF; this is a simple approach for small requests in learning examples. When reading text data, decode the bytes with the charset specified by your application protocol:

~~~java
String text = new String(requestBytes, StandardCharsets.UTF_8);
~~~

Avoid using `new String(requestBytes)` when consistent results are required, as that overload uses the default charset. A request body can also be binary data; in that case keep it as `byte[]` or process it as a stream rather than forcing it into a String.

### 3.1. Read the entire request body before closing

The Javadoc recommends that applications **read all data** from the request InputStream before closing it. If the stream is closed while unread bytes remain, the implementation tries to read and discard the remainder, up to an implementation-dependent byte limit.

Closing a partially read request stream is not always an error, but it can prevent the underlying TCP connection from being reused for the next exchange. Therefore:

- If the handler needs the request body, read to EOF and then close the stream.
- If the handler rejects the request before reading the entire body, understand that the connection might not be reused.
- Do not assume every request has a `Content-Length`; the body may arrive via streaming/chunked transfer.
- Do not use `readAllBytes()` for unbounded payloads in real systems; enforce size limits and/or streaming processing.

### 3.2. Limiting body size

Small examples can use `readAllBytes()`, whereas endpoints receiving client data must cap payload size. You can check `Content-Length` when present, while also enforcing a limit during actual reading since not every request supplies that header.

Example helper reading up to a maximum number of bytes into memory:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;

static byte[] readAtMost(InputStream input, int maxBytes)
        throws IOException {
    ByteArrayOutputStream buffer = new ByteArrayOutputStream();
    byte[] chunk = new byte[8192];
    int total = 0;
    int count;

    while ((count = input.read(chunk)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Request body exceeds limit");
        }
        buffer.write(chunk, 0, count);
        total += count;
    }
    return buffer.toByteArray();
}
~~~

This helper reads until EOF if the body is within the limit; if it exceeds the limit, it stops early and the caller must close the stream/exchange. Closing without draining the full body can prevent connection reuse. In real applications, clearly define the policy for oversized payloads, read timeouts, and proxy/server limits before accepting data.

## 4. Sending the response body and response length

Sequence for sending a response:

1. Prepare headers via `getResponseHeaders()`.
2. Call `sendResponseHeaders(status, responseLength)`.
3. Call `getResponseBody()` and write the exact number of bytes matching the response length.
4. Close the output stream.

The `responseLength` parameter has special meanings:

| `responseLength` | Meaning | Usage |
| --- | --- | --- |
| Positive number | Fixed body length in **bytes**. | Must write the exact number of bytes declared. |
| `0` | Uses chunked transfer encoding; body length unknown in advance. | Write any number of bytes, close output stream to terminate body. |
| `-1` | No response body sent. | Use for empty responses, e.g. HEAD or 204. |

Example sending a body with known length:

~~~java
byte[] body = "Hello".getBytes(StandardCharsets.UTF_8);
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(200, body.length);

try (OutputStream output = exchange.getResponseBody()) {
    output.write(body);
}
~~~

The length must be `body.length`, not `String.length()`. For strings with Vietnamese diacritics or emoji, the number of Java characters and UTF-8 bytes can differ.

If you write more bytes than the fixed length, the write operation can throw `IOException`. If you write fewer, `close()` on the output stream can throw `IOException`. In both cases the exchange is aborted and the TCP connection is closed.

### 4.1. Empty body and chunked are not the same

A common bug is passing `body.length` without handling an empty array:

~~~java
byte[] body = new byte[0];
exchange.sendResponseHeaders(200, body.length); // responseLength = 0
~~~

The value `0` means **chunked**, not "no body". This is still a valid response with an empty chunked body, but if you want to explicitly state no body is sent, use `-1`:

~~~java
exchange.sendResponseHeaders(204, -1);
exchange.close();
~~~

Starting in JDK 26, `HttpExchange` provides two constants expressing these two meanings clearly:

- `HttpExchange.RSPBODY_EMPTY`: do not send a response body.
- `HttpExchange.RSPBODY_CHUNKED`: response body uses chunked transfer encoding.

These two constants were added in JDK 26. For code that must run on Java 18+, continue using `-1` for no-body and `0` for chunked to preserve compatibility.

### 4.2. Streaming responses with chunked encoding

When the total byte count is not known upfront, you can use `responseLength = 0`:

~~~java
exchange.getResponseHeaders().set(
        "Content-Type", "text/plain; charset=utf-8");
exchange.sendResponseHeaders(200, 0);

try (OutputStream output = exchange.getResponseBody()) {
    output.write("Part 1\n".getBytes(StandardCharsets.UTF_8));
    output.flush();
    output.write("Part 2\n".getBytes(StandardCharsets.UTF_8));
}
~~~

Closing the output stream terminates the chunked response. Without closing the stream, the client may keep waiting for the rest of the response.

## 5. Do not set an incorrect Content-Length manually

The Javadoc recommends setting response headers before sending, except `Content-Length`. If the application has not set `Content-Length`, `sendResponseHeaders(...)` sets the value corresponding to `responseLength`.

Therefore, for a fixed-length response body, the standard approach is:

~~~java
byte[] body = createBody();
exchange.getResponseHeaders().set("Content-Type", "application/octet-stream");
exchange.sendResponseHeaders(200, body.length);
~~~

There is no need to write manually:

~~~java
exchange.getResponseHeaders().set(
        "Content-Length", String.valueOf(body.length));
~~~

If you manually set a Content-Length that disagrees with the actual byte count, the client may hang waiting, receive a truncated response, or have the connection closed. In particular, never use a String's character count as Content-Length for UTF-8 content.

## 6. Closing HttpExchange properly

`HttpExchange.close()` performs two actions in order:

1. Closes the request InputStream if not already closed.
2. Closes the response OutputStream if not already closed.

Closing the response OutputStream also closes the request InputStream if it is still open. Still, if the handler needs the request body, read the entire body before closing the response.

You can manage the exchange using try-with-resources:

~~~java
static void handle(HttpExchange exchange) throws IOException {
    try (exchange) {
        // Read request, prepare headers, send response.
    }
}
~~~

When exiting the block, whether via early return or exception, `exchange.close()` is guaranteed to be called. This is useful for handlers with multiple branches such as unsupported method, invalid body, or empty responses.

### 6.1. Close individual streams or close the exchange?

Both patterns work:

~~~java
try (OutputStream output = exchange.getResponseBody()) {
    output.write(body);
}
~~~

Or:

~~~java
exchange.sendResponseHeaders(200, body.length);
try (exchange) {
    exchange.getResponseBody().write(body);
}
~~~

In the second example, the exchange closes the output stream automatically. Do not call `getResponseBody()` before `sendResponseHeaders(...)`.

A handler can close the request InputStream and response OutputStream individually, and leave `exchange.close()` as a final safety net. Closing streams multiple times normally has no adverse effect, though keeping the lifecycle simple and clear is best.

## 7. HEAD, 204, and responses without a body

Some responses do not send a body:

- `HEAD`: returns headers corresponding to GET without sending a body.
- `204 No Content`: has no response body.
- `304 Not Modified`: has no response body.

Example handler for HEAD:

~~~java
if (exchange.getRequestMethod().equals("HEAD")) {
    exchange.getResponseHeaders().set(
            "Content-Type", "text/plain; charset=utf-8");
    exchange.sendResponseHeaders(200, -1);
    exchange.close();
    return;
}
~~~

Example returning 204:

~~~java
exchange.sendResponseHeaders(204, -1);
exchange.close();
~~~

Even when there is no body, the exchange must still end. Call `exchange.close()` after sending headers to close the response output stream and request input stream.

Never call `sendResponseHeaders()` twice on the same exchange. Once headers have been sent, a second call can throw `IOException`. Decide the status/body before sending response headers.

## 8. Complete example: echoing the request body alongside the file handler

The following example creates two contexts:

- `/echo/`: a custom handler receiving a POST body and returning the exact received bytes.
- `/`: `SimpleFileServer.createFileHandler(root)` serving static files.

The echo handler reads the request body, closes the input stream, sends a response length equal to the exact byte count, writes the response body, and closes the exchange. The server binds to loopback with port `0` to avoid port conflicts during testing.

Save as `ExchangeBodyDemo.java`:

~~~java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import com.sun.net.httpserver.HttpServer;
import com.sun.net.httpserver.SimpleFileServer;

import java.io.IOException;
import java.io.InputStream;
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
import java.util.Comparator;

public class ExchangeBodyDemo {
    private static void sendBytes(
            HttpExchange exchange,
            int status,
            String contentType,
            byte[] body) throws IOException {
        exchange.getResponseHeaders().set("Content-Type", contentType);

        if (body.length == 0) {
            // -1: send no body; try-with-resources closes the exchange.
            exchange.sendResponseHeaders(status, -1);
            return;
        }

        // responseLength is byte count, not character count.
        exchange.sendResponseHeaders(status, body.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(body);
        }
    }

    private static HttpHandler echoHandler() {
        return exchange -> {
            try (exchange) {
                if (!exchange.getRequestMethod().equals("POST")) {
                    exchange.getResponseHeaders().set("Allow", "POST");
                    sendBytes(
                            exchange,
                            405,
                            "text/plain; charset=utf-8",
                            "Method Not Allowed".getBytes(StandardCharsets.UTF_8));
                    return;
                }

                byte[] requestBody;
                try (InputStream input = exchange.getRequestBody()) {
                    // Use readAllBytes only for small bodies in learning examples.
                    requestBody = input.readAllBytes();
                }

                sendBytes(
                        exchange,
                        200,
                        "text/plain; charset=utf-8",
                        requestBody);
            }
        };
    }

    private static URI uri(
            InetAddress address, int port, String path) {
        String host = address.getHostAddress();
        if (address instanceof Inet6Address) {
            host = "[" + host + "]";
        }
        return URI.create("http://" + host + ":" + port + path);
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("exchange-static-root-")
                .toAbsolutePath().normalize();
        Files.writeString(
                root.resolve("hello.txt"),
                "Static file response",
                StandardCharsets.UTF_8);

        HttpServer server = HttpServer.create(
                new InetSocketAddress(InetAddress.getLoopbackAddress(), 0),
                0);
        server.createContext("/echo/", echoHandler());
        server.createContext(
                "/", SimpleFileServer.createFileHandler(root));

        try {
            server.start();

            InetSocketAddress bound = server.getAddress();
            URI echoUri = uri(
                    bound.getAddress(), bound.getPort(), "/echo/");
            URI fileUri = uri(
                    bound.getAddress(), bound.getPort(), "/hello.txt");

            HttpClient client = HttpClient.newHttpClient();
            String message = "Xin chào từ Java 18+";

            HttpResponse<byte[]> echo = client.send(
                    HttpRequest.newBuilder(echoUri)
                            .header("Content-Type", "text/plain; charset=utf-8")
                            .POST(HttpRequest.BodyPublishers.ofString(
                                    message, StandardCharsets.UTF_8))
                            .build(),
                    HttpResponse.BodyHandlers.ofByteArray());

            HttpResponse<String> file = client.send(
                    HttpRequest.newBuilder(fileUri).GET().build(),
                    HttpResponse.BodyHandlers.ofString(
                            StandardCharsets.UTF_8));

            String echoedText = new String(
                    echo.body(), StandardCharsets.UTF_8);

            if (echo.statusCode() != 200 || !echoedText.equals(message)) {
                throw new AssertionError("Echo response does not match request body");
            }
            if (file.statusCode() != 200
                    || !file.body().equals("Static file response")) {
                throw new AssertionError("Invalid static response");
            }

            System.out.println("Echo status: " + echo.statusCode());
            System.out.println("Echo body: " + echoedText);
            System.out.println("Static status: " + file.statusCode());
            System.out.println("Static body: " + file.body());
        } finally {
            server.stop(1);
            try (var paths = Files.walk(root)) {
                for (Path path : paths
                        .sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

Compile and run with JDK 18 or later:

~~~bash
javac ExchangeBodyDemo.java
java ExchangeBodyDemo
~~~

Expected output:

~~~text
Echo status: 200
Echo body: Xin chào từ Java 18+
Static status: 200
Static body: Static file response
~~~

The example shows that `HttpExchange` manages two independent streams: the request InputStream for reading data sent by the client and the response OutputStream for writing data back. The file handler at `/` continues working normally alongside the echo endpoint.

## 9. Common errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| Client hangs waiting for response | Handler did not send response headers or did not close response output stream. | Call `sendResponseHeaders()` and close the output stream or exchange. |
| `getResponseBody()` fails | Called before `sendResponseHeaders()`. | Send status/headers first, then obtain output stream. |
| `sendResponseHeaders()` throws IOException | Headers already sent earlier, or I/O error. | Send response only once; decide status before sending. |
| Connection closed while writing body | Wrote more bytes than fixed response length. | Use exact `body.length` or chunked when length is unknown beforehand. |
| `close()` on output stream throws IOException | Wrote fewer bytes than declared response length. | Ensure the exact committed byte count is written. |
| Client receives unexpected empty body | Used `-1` when body was intended, or wrote nothing to output stream. | Use positive fixed length or `0` for chunked. |
| Empty body yet chunked response | Passed `0` with an empty byte array. | Use `-1` when no body is desired. |
| Subsequent request does not reuse TCP connection | Handler closed request stream before reading the full body. | Read entire request body before closing if connection reuse is desired. |
| Memory spikes on large POST | Used `readAllBytes()` on unbounded payload. | Enforce size limits, streaming, and timeouts. |
| Non-ASCII text garbled | Decoded bytes using the wrong charset. | Use `StandardCharsets.UTF_8` per request/response contract. |
| 204 or HEAD response has body | Handler still wrote body after sending no-body headers. | Use response length `-1` and write no body. |

## 10. Practical rules

1. **Read the request body before closing:** if content is needed, consume the stream to EOF and then close.
2. **Set response headers before sending:** do not alter headers after `sendResponseHeaders()`.
3. **Measure response length in bytes:** for Strings, encode first and use `byte[].length`.
4. **Choose the right response length:** positive for fixed length, `0` for chunked, `-1` for no-body in Java 18-compatible code.
5. **Close the response body:** even no-body responses must close the output stream/exchange.
6. **Use try-with-resources:** guarantee streams and exchange close on return or exception.
7. **Do not send the response twice:** one exchange sends response headers only once.
8. **Limit the request body:** avoid reading unbounded untrusted input into memory.
9. **Never assume Content-Length is always present:** process request bodies as streams.
10. **Keep custom handlers separate from the file server:** custom handlers are responsible for closing the exchange; `SimpleFileServer.createFileHandler()` manages its own file serving.

## 11. Self-check questions

1. Which parts of an HTTP request/response does `HttpExchange` represent?
2. Why must `sendResponseHeaders()` be called before `getResponseBody()`?
3. What kind of stream does `getRequestBody()` return? Why should it be fully read before closing?
4. If the request body is closed before being fully read, what can happen to the TCP connection?
5. What do positive, `0`, and `-1` values of `responseLength` mean?
6. Why can using `String.length()` as response length be wrong for UTF-8?
7. When should chunked transfer encoding be used?
8. Why should an empty byte array not pass `length == 0` if no body is wanted?
9. Which streams does `HttpExchange.close()` close?
10. Why should request bodies be size-limited in endpoints accepting client data?
11. Which JDK introduced the `RSPBODY_EMPTY` and `RSPBODY_CHUNKED` constants?
12. Why should `sendResponseHeaders()` not be called twice on the same exchange?

**Hands-on exercise:** run `ExchangeBodyDemo`, change the body to a string with Vietnamese characters and emoji, and verify the echoed bytes match after UTF-8 decoding. Next, send an empty body and verify no-body with `-1`; test chunked with response length `0`; finally, intentionally pass a response length smaller/larger than the body to observe the I/O error and aborted exchange. Restore the exact length afterward.

## Official references

- [Oracle JDK 27 — HttpExchange](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): exchange lifecycle, request/response bodies, `sendResponseHeaders`, `close`, response lengths, and new constants since JDK 26.
- [Oracle JDK 18 — HttpExchange](https://docs.oracle.com/en/java/javase/18/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpExchange.html): request body, response body, header sending order, and exchange completion contracts compatible with Java 18.
- [Oracle JDK 27 — HttpHandler](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpHandler.html): handler contract receiving HttpExchange.
- [Oracle JDK 27 — HttpServer](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): registering contexts, starting, and stopping the server.
- [Oracle JDK 27 — InputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/InputStream.html): reading bytes, `readAllBytes`, `transferTo`, and closing the input stream.
- [Oracle JDK 27 — OutputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/OutputStream.html): writing bytes, flushing, and closing the output stream.
