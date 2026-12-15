# Testing HttpClient Resources, Unicode, and New API Boundaries

Java 21 adds lifecycle APIs to `java.net.http.HttpClient`, including `shutdown()`, `shutdownNow()`, `awaitTermination(Duration)`, `isTerminated()`, and `close()`. When testing clients, verify that in-flight requests are handled per the shutdown policy, new requests are rejected after shutdown, body streams are consumed or closed properly, and test resources are released. For Unicode data, test byte encoding, code points, and normalization separately; two visually identical strings do not necessarily share the same UTF-8 representation or code point sequence.

Within the scope of `JAVA_VERSION_JAVA21` (Java 21), this lesson focuses on testing finalized APIs, especially the `HttpClient` lifecycle APIs added in Java 21. The examples use JUnit Jupiter and `com.sun.net.httpserver.HttpServer` as a local server to avoid external service dependencies. `jdk.httpserver` is a JDK module; if a project uses `module-info.java`, test sources need read access to this module. None of the examples require preview features.

## Organizing Resources in Tests

An HTTP test should start a local server on a dynamic port, create an isolated `HttpClient` for the test, and close both after assertions finish. Port `0` asks the operating system to choose a free port, preventing collisions between parallel tests or repeated runs.

JUnit Jupiter fixture example:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

abstract class HttpClientTestSupport {
    HttpServer server;
    ExecutorService serverExecutor;
    HttpClient client;
    URI baseUri;

    @BeforeEach
    void startServer() throws IOException {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        serverExecutor = Executors.newFixedThreadPool(2);
        server.setExecutor(serverExecutor);

        server.createContext("/echo", exchange -> {
            try {
                byte[] requestBytes;
                try (InputStream body = exchange.getRequestBody()) {
                    requestBytes = body.readAllBytes();
                }
                writeResponse(exchange, requestBytes, 200);
            } finally {
                exchange.close();
            }
        });

        server.start();
        baseUri = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
        client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
    }

    static void writeResponse(HttpExchange exchange, byte[] bytes, int status)
            throws IOException {
        exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream body = exchange.getResponseBody()) {
            body.write(bytes);
        }
    }

    @AfterEach
    void stopResources() throws Exception {
        if (client != null) {
            client.close();
        }
        if (server != null) {
            server.stop(0);
        }
        if (serverExecutor != null) {
            serverExecutor.shutdown();
            if (!serverExecutor.awaitTermination(2, TimeUnit.SECONDS)) {
                serverExecutor.shutdownNow();
            }
        }
    }
}
```

In a real project, the fixture is often a test superclass or extension reused across test classes. Each test must still own its client and server cleanly. If `@AfterEach` calls `client.close()`, a test may already have called `shutdown()` earlier; calling `close()` on an already-terminated client is safe.

`HttpClient` should be reused within the scope of a component or test case. Do not create and close a client for every request in production solely to test cleanup. Tests should verify ownership boundaries: whichever component creates a client is responsible for closing it.

## Testing shutdown and awaitTermination

`shutdown()` initiates an orderly shutdown. Requests already submitted via `send()` or `sendAsync()` are allowed to run to completion; new requests are rejected. The method does not wait for existing requests to finish. `awaitTermination(Duration)` waits up to the specified duration and returns `true` if all operations completed, or `false` if the timeout expired before termination.

An important test holds an in-flight request open, calls `shutdown()`, confirms the client has not yet terminated, then releases the server and waits for the client to terminate:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpClientLifecycleTest extends HttpClientTestSupport {
    @Test
    void shutdownWaitsForAnAlreadySubmittedExchange() throws Exception {
        CountDownLatch requestArrived = new CountDownLatch(1);
        CountDownLatch releaseResponse = new CountDownLatch(1);

        server.createContext("/hold", exchange -> {
            requestArrived.countDown();
            try {
                if (releaseResponse.await(3, TimeUnit.SECONDS)) {
                    writeResponse(exchange, "done".getBytes(StandardCharsets.UTF_8), 200);
                } else {
                    writeResponse(exchange, new byte[0], 504);
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            } finally {
                exchange.close();
            }
        });

        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/hold"))
                .GET()
                .build();
        CompletableFuture<HttpResponse<String>> pending = client.sendAsync(
                request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        try {
            assertTrue(requestArrived.await(2, TimeUnit.SECONDS));

            client.shutdown();
            assertFalse(client.isTerminated());
            assertFalse(client.awaitTermination(Duration.ofMillis(100)));

            releaseResponse.countDown();
            assertEquals(200, pending.get(3, TimeUnit.SECONDS).statusCode());
            assertTrue(client.awaitTermination(Duration.ofSeconds(3)));
            assertTrue(client.isTerminated());
        } finally {
            releaseResponse.countDown();
        }
    }
}
```

`CountDownLatch` gives the test control over when the server receives the request. Do not use `Thread.sleep()` to guess whether the request has started, as that makes tests flaky. The short timeout in `awaitTermination()` only confirms the held exchange has not finished yet; once the latch opens, the test waits for the response and termination with clear bounds.

`isTerminated()` is not a "shutdown was called" flag. The `HttpClient` API has no `isShutdown()` method like `ExecutorService`. `isTerminated()` returns `true` only after `shutdown` or `shutdownNow` has been called and all associated operations have completed. Do not use `isTerminated()` to distinguish an active client from a client that just started shutting down while requests remain active.

## Testing New Requests After Shutdown

After `shutdown()`, new requests are rejected. With the JDK built-in `HttpClient`, submission methods surface this error via `IOException` (for `sendAsync()`, the future completes exceptionally). Tests should verify the failure at the public API boundary:

```java
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.ExecutionException;
import org.junit.jupiter.api.Test;

class HttpClientRejectAfterShutdownTest extends HttpClientTestSupport {
    @Test
    void rejectsNewAsyncRequestAfterShutdown() {
        client.shutdown();

        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/echo"))
                .GET()
                .build();

        ExecutionException failure = assertThrows(
                ExecutionException.class,
                () -> client.sendAsync(request, HttpResponse.BodyHandlers.ofString())
                        .get(2, java.util.concurrent.TimeUnit.SECONDS));

        assertInstanceOf(IOException.class, failure.getCause());
    }
}
```

If using `join()` instead of `get()`, the error is wrapped in `CompletionException` rather than `ExecutionException`. Tests should check the cause rather than depending on which wrapper is chosen. Checking exact message text is unnecessary because messages can vary across JDK releases or providers.

## Testing shutdownNow Without Assuming Instant Stopping

`shutdownNow()` attempts to initiate an immediate shutdown. Implementations may attempt to interrupt active operations, though the specification does not guarantee they will stop or that threads waiting on them will always be notified. Therefore, tests must not assert that every future is cancelled immediately or that every server-side request rolled back.

For a client with no active requests, you can verify termination state:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpClientShutdownNowTest extends HttpClientTestSupport {
    @Test
    void shutdownNowTerminatesAnIdleClient() throws InterruptedException {
        client.shutdownNow();

        assertTrue(client.awaitTermination(Duration.ofSeconds(2)));
        assertTrue(client.isTerminated());
    }
}
```

This tests the JDK built-in implementation when the client is idle. For in-flight requests, verify only documented guarantees and treat stopping as best effort. If business logic must know whether the server applied a side effect, check business state or use idempotency keys; client-side future state does not prove server rollback.

## Testing close and Resource Ownership

`HttpClient` implements `AutoCloseable` in Java 21. `close()` starts an orderly shutdown and waits for submitted operations to complete. If the calling thread is interrupted while `close()` is waiting, the implementation may invoke `shutdownNow()`, continue waiting for running operations to finish, and restore the interrupt status before returning.

For short-lived clients serving a single operation, try-with-resources clearly expresses ownership:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

static int fetchStatus() throws Exception {
    try (HttpClient client = HttpClient.newHttpClient()) {
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://example.com/health"))
                .GET()
                .build();

        return client.send(request, HttpResponse.BodyHandlers.discarding())
                .statusCode();
    }
}
```

For a client shared across an entire service, do not wrap the client in try-with-resources per request. Close it in the service's lifecycle instead. Tests should confirm the service calls `close()` when stopping and does not close a shared client while other requests still need it.

## Testing Response Body Streams So Shutdown Does Not Hang

The JDK built-in `HttpClient` considers a request complete before orderly shutdown can finish. When using `BodyHandlers.ofInputStream()`, `ofLines()`, or streaming publishers/subscribers, the application must consume the body fully, close the stream, or cancel the subscription. Neglecting this can leave the request open and cause `awaitTermination()` to wait a long time.

Example reading a stream and closing the resource:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.InputStream;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpClientBodyResourceTest extends HttpClientTestSupport {
    @Test
    void closesStreamingResponseBody() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/echo"))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            assertEquals("", new String(body.readAllBytes(), StandardCharsets.UTF_8));
        }

        client.shutdown();
        assertTrue(client.awaitTermination(Duration.ofSeconds(2)));
    }
}
```

With `BodyHandlers.ofString()` or `ofByteArray()`, the body is collected before the response completes, so there is no stream for the caller to close. With `ofLines()`, use try-with-resources on `Stream<String>`. With a custom `BodySubscriber`, request data until `onComplete()`/`onError()` or cancel the subscription when no longer needed.

## Testing Unicode Over HTTP

HTTP transmits bytes; Java's `String` represents text as UTF-16 code units. When sending or receiving text, tests must specify charsets on both sides. UTF-8 is the common choice and should be stated explicitly in `BodyPublisher`, `BodyHandler`, and `Content-Type`.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import org.junit.jupiter.api.Test;

class HttpClientUnicodeTest extends HttpClientTestSupport {
    @Test
    void roundTripsUtf8WithoutChangingCodePoints() throws Exception {
        String nfc = "\u00E9";
        String nfd = "e\u0301";
        String payload = "Xin chào, Việt Nam — " + nfc + " / " + nfd + " / 😀 / 漢字";

        assertNotEquals(nfc, nfd);
        assertEquals(nfc, Normalizer.normalize(nfd, Normalizer.Form.NFC));
        assertEquals(2, "😀".length());
        assertEquals(1, "😀".codePointCount(0, "😀".length()));

        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/echo"))
                .header("Content-Type", "text/plain; charset=utf-8")
                .POST(HttpRequest.BodyPublishers.ofString(
                        payload, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        assertEquals(200, response.statusCode());
        assertEquals(payload, response.body());
        assertEquals(payload.getBytes(StandardCharsets.UTF_8).length,
                response.body().getBytes(StandardCharsets.UTF_8).length);
    }
}
```

This test confirms the echo server returns the exact string after UTF-8 encoding and decoding. The two forms of `é`—NFC and `e` plus combining acute in NFD—look identical visually, yet `String.equals()` returns `false` because their code unit sequences differ. Java does not automatically normalize Unicode over HTTP; if business contracts require canonical equivalence, the application must normalize explicitly and test it separately.

Characters outside the Basic Multilingual Plane, such as emoji, are represented by surrogate pairs in UTF-16, so `String.length()` counts two code units whereas `codePointCount()` counts one code point. Do not use `length()` as a visual character count for general Unicode text.

## Testing Query Parameter Encoding

When placing Unicode text into a query string, percent-encode values as UTF-8 instead of raw concatenation. `URLEncoder` and `URLDecoder` follow form encoding rules, representing spaces as `+`; they suit query/form values but are not general-purpose encoders for path segments.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class UnicodeQueryTest extends HttpClientTestSupport {
    @Test
    void encodesAndDecodesUnicodeQueryValue() throws Exception {
        String original = "Đà Nẵng & C++ 😀";
        String encoded = URLEncoder.encode(original, StandardCharsets.UTF_8);

        server.createContext("/query", exchange -> {
            try {
                String rawQuery = exchange.getRequestURI().getRawQuery();
                String decoded = URLDecoder.decode(
                        rawQuery.substring("q=".length()), StandardCharsets.UTF_8);
                writeResponse(exchange, decoded.getBytes(StandardCharsets.UTF_8), 200);
            } finally {
                exchange.close();
            }
        });

        URI uri = baseUri.resolve("/query?q=" + encoded);
        HttpRequest request = HttpRequest.newBuilder(uri).GET().build();
        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        assertEquals("q=" + encoded, uri.getRawQuery());
        assertEquals(200, response.statusCode());
        assertEquals(original, response.body());
    }
}
```

The integration test above verifies both the constructed raw query and the HTTP server round-trip. The handler decodes only the value after the `q=` prefix; for queries with multiple parameters, split each key/value pair before decoding. Do not decode the entire raw query prior to splitting pairs, because encoded `&` characters inside values must remain data.

## Testing Unicode Normalization and Invalid Data

Unicode can represent the same visible content in multiple ways. For example, NFC uses precomposed characters, whereas NFD uses a base character plus combining marks. If an API stores or compares identifiers, clarify the contract:

- If the API preserves text verbatim, tests must verify code point sequences round-trip without automatic normalization.
- If the API requires canonical equivalence, normalize at a designated boundary—typically to NFC—and test both NFC and NFD yielding the same business result.
- If the API rejects strings with invalid surrogates, validate before encoding and return a clear validation error.

A Java `String` can hold unpaired surrogates even though it is not a valid sequence of Unicode scalar values. Conversion utilities like `String.getBytes(UTF_8)` substitute malformed input with replacement bytes; if the contract requires rejecting such data, use `CharsetEncoder` with `CodingErrorAction.REPORT` and test validation separately. Do not assume `String.getBytes(UTF_8)` throws on every malformed surrogate.

## Testing Boundaries of HttpRequest.Builder

New APIs or APIs with multiple overloads should be tested at contract boundaries: URIs must be valid, timeouts must be positive, and headers must have valid names and values. Invalid inputs should be caught when the builder constructs the request rather than waiting for network dispatch.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.net.URI;
import java.net.http.HttpRequest;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class HttpRequestBoundaryTest {
    @Test
    void rejectsRelativeUri() {
        assertThrows(IllegalArgumentException.class,
                () -> HttpRequest.newBuilder(URI.create("relative/path")));
    }

    @Test
    void rejectsZeroTimeout() {
        assertThrows(IllegalArgumentException.class,
                () -> HttpRequest.newBuilder()
                        .uri(URI.create("https://example.com"))
                        .timeout(Duration.ZERO));
    }

    @Test
    void rejectsInvalidHeaderName() {
        assertThrows(IllegalArgumentException.class,
                () -> HttpRequest.newBuilder()
                        .uri(URI.create("https://example.com"))
                        .header("Bad Header", "value"));
    }
}
```

These tests check invalid builder inputs. For valid requests, also test timeout, method, headers, and body per the application's API contract. Do not depend on exception message text; check only documented exception types or outcomes.

## Distinguishing HTTP Statuses from Transport Errors

`HttpClient.send()` does not automatically throw an exception merely because the server returns HTTP 4xx or 5xx. That is still an `HttpResponse`; the application must inspect `statusCode()` according to policy. Exceptions typically reflect send/receive failures such as I/O, timeout, or interruption.

```java
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(404, response.statusCode());
```

Tests should separate at least three groups: successful HTTP responses, error HTTP responses where transport succeeded, and transport/timeout failures. Collapsing everything into "request failed" can miss crucial differences between a server rejecting a request and a client receiving no response.

For example, a local server without a `/missing` context returns 404; the client still receives a normal response:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class HttpClientStatusTest extends HttpClientTestSupport {
    @Test
    void treatsNotFoundAsAnHttpResponse() throws Exception {
        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/missing"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        assertEquals(404, response.statusCode());
    }
}
```

## Testing HttpClient APIs with Custom Implementations

`HttpClient` is an abstract class. Its lifecycle methods have default implementations in the base class; some defaults perform no actual shutdown (`shutdown()` defaults to a no-op, `awaitTermination()` defaults to `true`, `isTerminated()` defaults to `false`, and `shutdownNow()` defaults to calling `shutdown()`). The JDK built-in implementation overrides these methods to provide real behavior.

If an application or test framework creates a custom subclass or fake of `HttpClient`, do not assume the default lifecycle methods mimic the JDK client's behavior. Fakes must override the relevant methods if tests verify lifecycle behavior. For shutdown integration tests, prefer a real client from `HttpClient.newBuilder().build()` against a local server.

## Common Testing Mistakes

- **Using public internet servers:** tests depend on DNS, networking, TLS, and external service availability; prefer a loopback server for functional tests.
- **Using sleep to wait for requests:** introduces race conditions; use `CountDownLatch` or an explicit sync signal.
- **Failing to close clients:** can leave background activity running and slow down or hang test runs.
- **Not reading or closing streaming bodies:** can leave requests incomplete so `awaitTermination()` never finishes.
- **Assuming `shutdownNow` always stops every request:** the specification guarantees only best-effort attempts on active operations.
- **Inspecting Unicode only visually:** NFC/NFD differences or surrogate pairs may not be distinguishable by eye.
- **Treating `String.length()` as character count:** it counts UTF-16 code units, not code points or grapheme clusters.
- **Assuming 4xx/5xx throws an exception:** those are HTTP responses; assert the status code.
- **Relying on exception messages:** messages can change across JDKs/providers; check exception types and causes.

## Testing Workflow in Java 21 Projects

1. **Create isolated fixtures.** Use a loopback `HttpServer` on a dynamic port and a dedicated `HttpClient` per test.
2. **Close resources intentionally.** Stop the server, shut down the test executor, and close the client in lifecycle hooks.
3. **Test graceful shutdown.** Hold a running request via a latch, call `shutdown()`, confirm not terminated yet, then release the request and await `awaitTermination()`.
4. **Test new request rejection.** After shutdown, verify `sendAsync()` completes exceptionally with an I/O error per the JDK built-in contract.
5. **Test `shutdownNow` as best effort.** Do not assert in-flight operations stop immediately or the server rolls back side effects.
6. **Test body resources.** Read to completion or close `InputStream`/`Stream`; custom subscribers must request data or cancel.
7. **Test Unicode by bytes and code points.** Specify UTF-8 on request and response, testing round-trips, NFC/NFD, and supplementary code points.
8. **Test API boundaries.** Cover URIs, timeouts, headers, status codes, and transport errors.
9. **Separate unit and integration tests.** Builder/normalization tests need no network; lifecycle and encoding tests use a loopback server.
10. **Run on JDK 21.** Use Java 21 stable APIs; do not enable preview features for the topics in this lesson.

Good `HttpClient` testing goes beyond checking status codes. It verifies client ownership, which requests are allowed to finish during shutdown, whether body streams are released, and whether tests clean up their own server and executor. For Unicode, verify exact charsets, byte sequences, code points, and normalization per contract. Separating these boundaries yields stable tests free from external network dependencies and catches resource leaks before deployment.

## References

- [Oracle Java 21 API: HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Oracle Java 21 API: HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html)
- [Oracle Java 21 API: HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Oracle Java 21 API: String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html)
- [Oracle Java 21 API: Normalizer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/text/Normalizer.html)
- [Oracle Java 21 API: HttpServer](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
