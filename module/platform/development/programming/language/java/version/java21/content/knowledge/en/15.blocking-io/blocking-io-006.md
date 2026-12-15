# Configuring connect timeout, read timeout, and business deadlines

In Java 21, timeouts bound how long an I/O operation waits for a result. However, **connect timeout**, **read timeout**, and **business deadline** address three different scopes. A connect timeout bounds connection establishment; a read timeout bounds waiting for data in a single read; a deadline bounds the total time a unit of work is allowed across multiple steps.

If you only set a read timeout per read, a network peer can send small trickles of data steadily to stretch the entire transaction longer than desired. When business logic requires a maximum total duration, use an absolute deadline based on a monotonic clock and compute the remaining time before each potentially blocking operation.

## 1. Distinguishing the three time limits

| Limit type | Scope | Example APIs | What it does not guarantee |
| --- | --- | --- | --- |
| Connect timeout | Network connection establishment time. | `Socket.connect(address, timeout)`, `HttpClient.Builder.connectTimeout(...)` | Does not bound total request processing time; DNS may occur outside `Socket.connect` timeout. |
| Read timeout | Time waiting for data in a read operation or waiting to accept a connection, depending on API. | `Socket.setSoTimeout(...)`, `URLConnection.setReadTimeout(...)`, `ServerSocket.setSoTimeout(...)` | Does not bound total time across multiple reads or business processing time. |
| Request timeout / deadline | Total wait time for a request or multi-step workflow. | `HttpRequest.Builder.timeout(...)`, manual deadline using `System.nanoTime()` | Does not automatically cancel all CPU work or all I/O operations if the API lacks corresponding timeout/cancellation support. |

Timeouts are usually expressed in milliseconds or as a `Duration`. For APIs accepting `int` milliseconds, `0` commonly means infinite wait; for APIs accepting `Duration`, rules vary by method and usually require a positive duration. Always check the specific API contract.

## 2. Setting connect timeout with `Socket`

`Socket.connect(SocketAddress endpoint, int timeout)` bounds the wait time for establishing a TCP connection. The timeout is in milliseconds; `0` means infinite wait. If the time expires, the method throws `SocketTimeoutException`.

```java
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;

public class ConnectTimeoutExample {
    public static void main(String[] args) {
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", 8080), 2_000);
            System.out.println("Connected: " + socket.getRemoteSocketAddress());
        } catch (SocketTimeoutException e) {
            System.out.println("Connection timed out");
        } catch (IOException e) {
            System.out.println("Connection failed: " + e.getMessage());
        }
    }
}
```

Creating an unbound `Socket` and calling `connect(endpoint, timeout)` explicitly specifies the time limit. Constructors like `new Socket(host, port)` provide no timeout parameter for the application to bound connection establishment directly.

A negative timeout throws `IllegalArgumentException`. Do not pass `0` if business logic requires a bound; `0` means no wait limit. `Socket.connect` only bounds the connection phase after the endpoint is determined. If `InetSocketAddress` is constructed from a hostname, DNS resolution may occur before `connect()` starts and is not bounded by this timeout parameter. When DNS must also be bounded, design the name resolution step separately or use a resolver with an appropriate timeout policy.

## 3. Setting read timeout with `Socket.setSoTimeout()`

After connecting, you can set a read timeout using `Socket.setSoTimeout(int timeout)`. The value is in milliseconds; `0` means infinite wait. When reading from `InputStream` waits past the timeout, it throws `SocketTimeoutException`. The socket remains valid after a read timeout and can continue being used if the protocol allows.

```java
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;

public class ReadTimeoutExample {
    public static void main(String[] args) {
        try (Socket socket = new Socket()) {
            socket.connect(new InetSocketAddress("127.0.0.1", 8080), 2_000);
            socket.setSoTimeout(3_000);

            InputStream input = socket.getInputStream();
            int firstByte = input.read();

            System.out.println("Received: " + firstByte);
        } catch (SocketTimeoutException e) {
            System.out.println("No data arrived within the read timeout");
        } catch (java.io.IOException e) {
            System.out.println("Socket error: " + e.getMessage());
        }
    }
}
```

`setSoTimeout()` only affects read operations on the socket; it sets neither a connect timeout nor a write timeout. A negative value throws `IllegalArgumentException`. If a timeout occurs, the exception is thrown at the expired read call; the socket is not automatically closed solely due to a read timeout.

### Read timeout is not a deadline for the entire response

Read timeout applies to each potentially blocking read call. If one read receives data before timing out, the next read can again wait up to that full timeout duration. Therefore, multiple reads can stretch total elapsed time far beyond the `SO_TIMEOUT` value.

For example, a server sending one byte every two seconds could keep a client reading indefinitely if the read timeout is set to three seconds. Every `read()` receives data before expiring, even though the full response might take many minutes.

If business logic requires a maximum total duration, update the timeout to the remaining time until the deadline before each read; see the deadline section below.

## 4. Setting timeout for `ServerSocket.accept()`

`ServerSocket.setSoTimeout(int timeout)` bounds how long `accept()` waits for an incoming connection. The value is in milliseconds; `0` means infinite wait. When it expires, `accept()` throws `SocketTimeoutException`, but the `ServerSocket` stays open so subsequent waits can continue.

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketTimeoutException;

public class AcceptTimeoutExample {
    public static void main(String[] args) {
        try (ServerSocket server = new ServerSocket(8080)) {
            server.setSoTimeout(5_000);

            try (Socket client = server.accept()) {
                System.out.println("Accepted: " + client.getRemoteSocketAddress());
            } catch (SocketTimeoutException e) {
                System.out.println("No client connected within five seconds");
            }
        } catch (IOException e) {
            System.out.println("Server socket error: " + e.getMessage());
        }
    }
}
```

This is a timeout on accepting a connection, not a read timeout on the client socket returned by `accept()`. To bound reading data from the client, call `setSoTimeout()` on the accepted client socket itself.

## 5. Setting timeouts with `URLConnection`

`URLConnection` provides two separate settings:

- `setConnectTimeout(int timeout)`: maximum time waiting to open the communications link.
- `setReadTimeout(int timeout)`: maximum time waiting for data when reading from the input stream.

Both values are in milliseconds; `0` means infinite. Negative values throw `IllegalArgumentException`. Some protocol handlers may not fully implement these timeouts, so verify the documentation of the protocol in use.

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.URLConnection;

public class UrlConnectionTimeoutExample {
    public static void main(String[] args) throws IOException {
        var url = URI.create("https://example.com/").toURL();
        URLConnection connection = url.openConnection();
        connection.setConnectTimeout(2_000);
        connection.setReadTimeout(4_000);

        try (InputStream input = connection.getInputStream()) {
            byte[] buffer = input.readNBytes(4_096);
            System.out.println("Read " + buffer.length + " bytes");
        }
    }
}
```

Timeouts must be set before operations that establish the connection, such as before `connect()`, `getInputStream()`, or `getOutputStream()`. `URLConnection` remains a standard API in Java 21 for corresponding protocol handlers. For new HTTP applications, `java.net.http.HttpClient` is usually a clearer choice because it supports `Duration`, HTTP/2, and an asynchronous API.

## 6. Timeouts with `java.net.http.HttpClient`

Java 21 provides the standard HTTP Client API in module `java.net.http`. You can configure connect timeout on the client and request timeout per request:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpClientTimeoutExample {
    public static void main(String[] args) throws java.io.IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://example.com/api/status"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
```

`HttpClient.Builder.connectTimeout(Duration)` bounds the time to establish a new connection. This timeout may not apply if a request reuses an already established connection. If unconfigured, the default connect timeout is unlimited.

`HttpRequest.Builder.timeout(Duration)` sets the wait time for the request. If the response is not received within the specified duration, the API throws `HttpTimeoutException`. If unconfigured, the default request timeout is unlimited. The duration must be positive; zero or negative values are invalid.

`HttpConnectTimeoutException` is a subtype of `HttpTimeoutException` for connection timeouts. With `client.send(...)`, timeouts are reported via exceptions (in addition to `InterruptedException` and other I/O errors). With `sendAsync(...)`, the future completes exceptionally with the corresponding cause.

### Request timeout and streaming response bodies

With `BodyHandlers.ofString()` or handlers that collect the complete body, `send()` returns after the body is fully processed by that handler. With `BodyHandlers.ofInputStream()`, the response may be returned with an `InputStream` for the application to read the body afterward. When reading a streaming body, manage a separate read deadline and close the stream when no longer used; do not treat request timeout as a socket read timeout that resets for each stream read.

## 7. Business deadline: bounding total time across multiple steps

A deadline is an absolute end timestamp. Each operation obtains remaining time by subtracting the current timestamp from the deadline. When remaining time is zero or negative, the task has exhausted its time budget.

Use `System.nanoTime()` to measure elapsed time. It is a monotonic clock suited for timeouts and deadlines; do not use `System.currentTimeMillis()`, as the system wall clock can be adjusted by time synchronization or administrative changes.

```java
long budgetNanos = TimeUnit.SECONDS.toNanos(5);
long deadline = System.nanoTime() + budgetNanos;

long remainingNanos = deadline - System.nanoTime();
if (remainingNanos <= 0) {
    throw new SocketTimeoutException("Business deadline exceeded");
}
```

Subtracting `deadline - System.nanoTime()` is the proper way to compute remaining time using `nanoTime`. Keep budgets smaller than half the `long` nanosecond range (around 292 years) so difference calculations remain meaningful across counter wraparound. In real applications, deadlines are far shorter.

### Safely converting remaining time to milliseconds

`Socket.connect()` and `Socket.setSoTimeout()` take `int` milliseconds. If remaining time is positive but under one millisecond, do not round down to `0`, because `0` means infinite. Round up to at least one millisecond and clamp to `Integer.MAX_VALUE`:

```java
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

static int remainingMillis(long deadlineNanos) throws SocketTimeoutException {
    long remaining = deadlineNanos - System.nanoTime();
    if (remaining <= 0) {
        throw new SocketTimeoutException("Deadline exceeded");
    }

    long millis = TimeUnit.NANOSECONDS.toMillis(remaining);
    if (remaining % 1_000_000L != 0) {
        millis++;
    }

    return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, millis));
}
```

Rounding up can cause an operation to exceed the deadline slightly, up to almost one millisecond in this conversion step. Therefore, re-check the deadline after the operation returns if business logic needs to reject late results.

### Applying a single deadline across connect and multiple reads

The following example uses the same time budget for the connection phase and all reads up to EOF. The passed `InetSocketAddress` is already resolved; DNS is outside the budget that `Socket.connect()` can enforce in this example.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

public class DeadlineSocketExample {
    static byte[] connectAndReadUntilEof(
            InetSocketAddress remote,
            long budgetNanos
    ) throws IOException {
        if (budgetNanos <= 0) {
            throw new IllegalArgumentException("budgetNanos must be positive");
        }

        long deadline = System.nanoTime() + budgetNanos;

        try (Socket socket = new Socket()) {
            socket.connect(remote, remainingMillis(deadline));

            InputStream input = socket.getInputStream();
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            byte[] buffer = new byte[8_192];

            while (true) {
                socket.setSoTimeout(remainingMillis(deadline));
                int count = input.read(buffer);
                if (count == -1) {
                    break;
                }
                output.write(buffer, 0, count);
            }

            if (deadline - System.nanoTime() <= 0) {
                throw new SocketTimeoutException("Business deadline exceeded");
            }

            return output.toByteArray();
        }
    }

    static int remainingMillis(long deadlineNanos) throws SocketTimeoutException {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new SocketTimeoutException("Business deadline exceeded");
        }

        long millis = TimeUnit.NANOSECONDS.toMillis(remaining);
        if (remaining % 1_000_000L != 0) {
            millis++;
        }
        return (int) Math.min(Integer.MAX_VALUE, Math.max(1L, millis));
    }
}
```

Every read sets `SO_TIMEOUT` to the remaining budget, so a peer trickling small amounts of data cannot prolong reads indefinitely past the deadline. The loop also re-checks elapsed time after EOF is reached to avoid returning a result that arrived late.

This example reads until EOF; real protocols may terminate responses via declared length, delimiters, or frames. In such cases, replace the EOF check with the protocol completion condition while still updating the timeout before each read. If a deadline must encompass DNS, writing the request, or CPU processing, manage those steps separately; `SO_TIMEOUT` does not cover them.

## 8. Write timeouts and blocking `Socket` limitations

The `Socket` API has no `setWriteTimeout()` method. `setSoTimeout()` only governs read operations. An `OutputStream.write()` call on a blocking socket can wait if the send buffer fills up or the network stalls; neither connect timeout nor read timeout bounds write wait time.

If business logic requires a deadline for writing data, consider:

- Using `SocketChannel` in non-blocking mode with `Selector`, registering `OP_WRITE` and computing remaining time before each `select()`.
- Using `AsynchronousSocketChannel` with timeout-enabled read/write overloads and handling `InterruptedByTimeoutException` per the API contract.
- Using HttpClient or a higher-level protocol library that provides request timeouts/cancellation suitable for the workload.

Closing a socket from another thread can terminate a blocked I/O operation, but that is a connection teardown action, not an independently configurable write timeout. Use it only when business policy accepts closing the connection and retrying or failing the request appropriately.

## 9. Combining timeouts with retries and deadlines

Retries must share the overall business deadline. Do not grant the full initial timeout again on each attempt; otherwise total duration grows with the number of retries.

Example of calculating remaining budget before each attempt:

```java
import java.net.SocketTimeoutException;
import java.util.concurrent.TimeUnit;

static void retryWithinDeadline() throws SocketTimeoutException {
    long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(8);

    for (int attempt = 1; attempt <= 3; attempt++) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new SocketTimeoutException("Request deadline exceeded");
        }

        long remainingMillis = TimeUnit.NANOSECONDS.toMillis(remaining);
        if (remaining % 1_000_000L != 0) {
            remainingMillis++;
        }
        int attemptTimeoutMillis = (int) Math.min(
                2_000L,
                Math.max(1L, remainingMillis)
        );

        // Execute one I/O call with attemptTimeoutMillis.
        // If sleeping/backing off, only sleep while budget remains.
    }
}
```

This example caps each attempt at the smaller of two seconds and the remaining budget, while rounding up nanoseconds to milliseconds to avoid accidentally passing `0` (infinite). In real code, check the deadline after each attempt and before/after backoff. Retry only safely retryable errors; do not blindly retry writes or transactions that the server may already have executed.

Timeouts and retries must also account for idempotency. For operations like creating orders or debiting funds, a client can time out after the server finished processing but before the response returned. Resending a request without an idempotency key or reconciliation mechanism can execute the business operation twice.

## 10. Choosing timeouts by task type

| Task | Suitable configuration | Points to verify |
| --- | --- | --- |
| TCP client connecting to server | `Socket.connect(endpoint, connectTimeout)` | DNS resolution may happen before connect timeout starts. |
| TCP client reading data | `Socket.setSoTimeout(readTimeout)` | Timeout applies per read; reset against deadline if a total limit is needed. |
| TCP server waiting for clients | `ServerSocket.setSoTimeout(acceptTimeout)` | Timeout does not close the server socket. |
| New HTTP request | `HttpClient.connectTimeout` and `HttpRequest.timeout` | Reused connections may skip new connect phase; streaming bodies need separate management. |
| Protocols supported via URLConnection | `setConnectTimeout` and `setReadTimeout` | Some protocol handlers may ignore timeout settings. |
| Multi-step I/O or retries | Absolute deadline with `System.nanoTime()` | Each step must use remaining budget rather than resetting full timeout. |
| Blocking socket writes | API has no dedicated write timeout | Use non-blocking selector or asynchronous I/O if write deadlines are required. |

## 11. Common mistakes

| Symptom | Cause | Solution |
| --- | --- | --- |
| Connecting still hangs despite setting read timeout | Read timeout does not apply to the connect phase. | Set a connect timeout separately. |
| `Socket.connect()` still takes long before connecting | DNS may be resolved prior to the connect call. | Manage name resolution separately or use a pre-resolved address. |
| Response exceeds read timeout | Each read receives data before expiration so the timeout resets. | Use an absolute deadline and set read timeout to remaining time. |
| Setting timeout to `0` causes program to wait forever | For Socket/URLConnection, `0` means infinite. | Use positive values and validate input configuration. |
| `SocketTimeoutException` assumed to mean socket is closed | Read timeout does not automatically close the socket. | Decide whether to continue reading or close the socket based on protocol state. |
| Using `SO_TIMEOUT` to bound writes | `SO_TIMEOUT` applies only to reads. | Choose non-blocking or asynchronous I/O if a write deadline is needed. |
| Retries push total duration past SLA | Each retry receives a full fresh timeout. | Share a single deadline and recompute remaining budget before each attempt. |
| Using `currentTimeMillis()` for deadlines | System clock can jump when adjusted. | Use `System.nanoTime()` to measure elapsed time. |
| HTTP request timeout mistaken for timeout on every stream read | Streaming handlers can return InputStream before the app consumes the full body. | Set a separate deadline for stream reading and close the body upon expiration. |

## 12. Official references

- [Java SE 21 API — `Socket`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html): `connect`, `setSoTimeout`, and socket timeout behavior.
- [Java SE 21 API — `ServerSocket`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/ServerSocket.html): `accept()` timeout.
- [Java SE 21 API — `URLConnection`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLConnection.html): connect timeout and read timeout.
- [Java SE 21 API — `HttpClient.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): configuring connect timeout.
- [Java SE 21 API — `HttpRequest.Builder`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): request timeout using `Duration`.
- [Java SE 21 API — `HttpTimeoutException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpTimeoutException.html): timeout when waiting for an HTTP response.
- [Java SE 21 API — `AsynchronousSocketChannel`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): asynchronous read/write operations with timeouts.
- [Java SE 21 API — `System.nanoTime()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html#nanoTime()): monotonic clock for measuring elapsed durations.
