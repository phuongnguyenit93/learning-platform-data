# Draining, Closing, or Canceling Bodies to Release Resources

## Objectives

After this lesson, you will be able to:

- Explain the response body lifecycle in `java.net.http.HttpClient`.
- Choose a `BodyHandler` suited to payload size and data processing requirements.
- Read and close `InputStream` properly using try-with-resources.
- Use `discarding()` when content is not needed and distinguish draining from stream cancellation.
- Manage backpressure and `Flow.Subscription` when handling publisher-based bodies.
- Avoid holding connections, streams, or memory longer than necessary, including on error responses or asynchronous requests.

## 1. Why Must Response Bodies Be Handled to Completion?

Java 11 introduced `java.net.http.HttpClient` into Java SE. It is the JDK's current standard HTTP client, supporting HTTP/1.1, HTTP/2, and both synchronous and asynchronous body processing. When sending a request, the application receives an `HttpResponse<T>`; the type `T` and data lifecycle depend on the `BodyHandler<T>` chosen by the application.

`HttpClient`, `BodyHandlers`, and the `Flow` APIs used here are stable Java SE APIs; no preview flags or incubator modules are required to manage response bodies in these ways on JDK 26.

A body can hold onto resources while data is being transferred or waiting for the application to consume it. Depending on the protocol and implementation, associated resources may include:

- Sockets or streams of the HTTP connection.
- Network buffers and JVM buffers.
- File-writing or data-processing resources.
- Slots in the connection pool needed by the client to reuse connections.

If the application obtains an `InputStream` but neither reads nor closes it, response consumption may never finish. Under increased load, multiple abandoned responses can hold resources longer than intended, reducing connection reuse and causing slowdowns or resource exhaustion.

There are three common ways to finish a body:

1. **Drain completely:** continue reading until EOF. The client knows all content has been consumed.
2. **Close:** close the stream or reader when no further reading is needed. This ends the application's use of the body and lets the client release associated resources.
3. **Cancel the subscription:** for reactive publisher bodies, call `Flow.Subscription.cancel()` when no further data is needed.

Not every response requires the application to close a stream manually. Some `BodyHandler`s read the entire body before returning a result; others return a stream for the application to manage. Therefore, you must understand the chosen body type rather than looking only at `HttpResponse`.

## 2. Choosing a BodyHandler Based on Data Usage

`HttpResponse.BodyHandlers` provides common handlers:

| BodyHandler | Returned Body Type | Completion Behavior and Notes |
|---|---|---|
| `ofString(Charset)` | `String` | Reads the full body before the response completes; entire content resides in heap. |
| `ofByteArray()` | `byte[]` | Reads the full body into a byte array; suited for small payloads with bounded size. |
| `ofFile(Path)` | `Path` | Writes the body to a file; the write operation is managed by the handler and completes before the body stage finishes. Validate the target file and handle partial files on error. |
| `ofInputStream()` | `InputStream` | Returns a stream for the application to read after receiving the response; the application must drain or close the stream. |
| `ofPublisher()` | `Flow.Publisher<List<ByteBuffer>>` | The application subscribes, requests data according to demand, and cancels if stopping early. |
| `discarding()` | `Void` | Consumes and discards the body when content is unnecessary. |

Handlers like `String` or `byte[]` are convenient but keep the entire body in memory. Do not use them for large payloads or unbounded sizes. For large files, use `ofFile`; for incremental processing, use `ofInputStream` or `ofPublisher`.

For example, reading small JSON into a string with an explicit charset:

~~~java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
);

int status = response.statusCode();
String body = response.body();
~~~

When `send` returns, the handler has finished reading the body into a `String`. There is no need to call `close()` on `HttpResponse` or on the string. However, the application has allocated memory for the content; set reasonable limits on accepted responses.

## 3. Reading InputStream and Always Closing with try-with-resources

`BodyHandlers.ofInputStream()` is useful when the body is large or needs streaming processing. `send()` may return once headers and the stream are ready, while body bytes are still arriving.

Example downloading the body to a file without loading the entire payload into heap:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

Path destination = Path.of("download.bin");

try (InputStream body = response.body();
     OutputStream output = Files.newOutputStream(destination)) {
    body.transferTo(output);
}
~~~

Import the corresponding types from `java.io`, `java.net.http`, and `java.nio.file`. This snippet assumes the destination file was chosen safely and is writable. If you do not want to overwrite an existing file, configure file creation with appropriate `OpenOption`s or check the target before downloading.

Try-with-resources ensures both the input stream and output stream are closed even if `transferTo` or file I/O throws an exception. Upon reaching EOF, the entire body has been consumed. If the application stops before EOF, closing the input stream ends reading and cancels the remaining body according to client mechanics.

### Reading in Chunks for Processing

There is no need to copy the entire body into a single large array. You can process chunk by chunk:

~~~java
try (InputStream body = response.body()) {
    byte[] buffer = new byte[8192];

    for (int count; (count = body.read(buffer)) != -1; ) {
        processChunk(buffer, count);
    }
}
~~~

`processChunk` represents application logic such as decoding, format validation, or writing to another processor. Finish processing the data in the buffer before overwriting it on the next read. If processing logic fails, try-with-resources still closes the stream.

Do not use `InputStream.available()` to conclude that the body has been completely read. That method only estimates how many bytes can be read without blocking; returning 0 does not mean EOF.

## 4. Closing Early When Only Part of the Body Is Needed

In some cases, the application needs only the beginning of the body, such as reading a file header to check its format or capturing diagnostic data. In such cases, bound the bytes read and close the stream as soon as you have enough data.

~~~java
byte[] prefix;

try (InputStream body = response.body()) {
    prefix = body.readNBytes(4096);
}

// Process the prefix after the stream is closed.
inspectHeader(prefix);
~~~

Closing early ends body consumption on the application side. The remaining data will not be read by the application. The client may have to cancel the stream or discard the connection depending on the protocol and transfer state; do not assume a response closed midway always preserves the connection for reuse.

If you want to ensure normal connection reuse via standard reading, read to EOF. If no data is needed, use `discarding()` so the client consumes the body through the appropriate handler rather than obtaining a stream and neglecting it.

## 5. Content Not Needed: Use discarding()

Some requests only need the status code or headers, such as health-check endpoints or commands whose response body has no meaning to the application. In that case, use `BodyHandlers.discarding()`:

~~~java
HttpResponse<Void> response = client.send(
    request,
    HttpResponse.BodyHandlers.discarding()
);

if (response.statusCode() == 200) {
    // Handle outcome based on status/headers.
}
~~~

This handler consumes and discards the body, so the application does not have to hold a stream to close itself. This is usually clearer than using `ofInputStream()` and leaving the body unread.

Do not confuse `discarding()` with immediately canceling the request: the handler still processes the body to complete the response. If the body is very large and the application truly wants to stop receiving data immediately, consider canceling the stream or subscription; doing so may affect connection reuse.

## 6. Handling Bodies with Publishers and Flow

`BodyHandlers.ofPublisher()` returns a `Flow.Publisher<List<ByteBuffer>>`. This is the choice when you want to control body reception via backpressure rather than reading through an `InputStream`.

The subscriber receives a subscription in `onSubscribe`, then must call `request(n)` to demand data. On each `onNext`, the subscriber processes the buffers and requests the next batch. If the rest is not needed, call `cancel()`.

Skeleton handler example:

~~~java
HttpResponse<Flow.Publisher<List<ByteBuffer>>> response =
    client.send(request, HttpResponse.BodyHandlers.ofPublisher());

response.body().subscribe(new Flow.Subscriber<List<ByteBuffer>>() {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(List<ByteBuffer> buffers) {
        try {
            for (ByteBuffer buffer : buffers) {
                while (buffer.hasRemaining()) {
                    byte value = buffer.get();
                    processByte(value);
                }
            }

            if (shouldStop()) {
                subscription.cancel();
                return;
            }

            // Request the next batch of buffers after finishing the current batch.
            subscription.request(1);
        } catch (RuntimeException failure) {
            subscription.cancel();
            handleFailure(failure);
        }
    }

    @Override
    public void onError(Throwable error) {
        handleFailure(error);
    }

    @Override
    public void onComplete() {
        handleComplete();
    }

});
~~~

`processByte`, `shouldStop`, `handleFailure`, and `handleComplete` are application-defined methods. In real code, call `request(1)` only while you still want data; once the stop condition is met, call `cancel()` and stop requesting more.

Notes when writing a subscriber:

- Must respond to `onSubscribe` and request data if the body is to continue flowing.
- Do not request an unbounded amount of data if the application wants to control memory and processing rate.
- Handle exceptions in `onNext`; if unable to continue, cancel the subscription and record the error.
- Do not retain buffers longer than necessary; process or copy needed data within the proper lifecycle.
- Do not assume `onComplete` will fire after calling `cancel()`. Canceling terminates the data stream at the subscriber's request.

For most applications, `ofInputStream()` is easier to read and manage. Use a publisher when integrating with reactive pipelines or when per-chunk backpressure control is needed.

## 7. Error Responses Must Also Finish Their Bodies

`HttpClient` does not throw an exception merely because the server returned status 400, 404, or 500. The request can complete normally at the HTTP layer, with the status provided via `response.statusCode()`. Error bodies still must be read, saved, or discarded.

For example, when a short error message is needed, read up to a bounded number of bytes and close the stream:

~~~java
HttpResponse<InputStream> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofInputStream()
);

if (response.statusCode() >= 200 && response.statusCode() < 300) {
    try (InputStream body = response.body()) {
        handleSuccess(body);
    }
} else {
    try (InputStream body = response.body()) {
        byte[] errorPrefix = body.readNBytes(16 * 1024);
        logSafeError(response.statusCode(), errorPrefix);
    }
}
~~~

`handleSuccess` and `logSafeError` are illustrative application methods. When an error body exceeds the limit, closing the stream ends reading the remainder. Before logging error contents, filter out tokens, cookies, personal data, and sensitive information.

If error content is never needed, use `discarding()` upfront. If both success and error bodies are needed, pick a handler suited to the overall size and processing model; never let the error status branch neglect the stream.

## 8. Combining with sendAsync

With `sendAsync`, body management semantics do not change. If you choose `ofString`, the future completes only after the handler builds the string. If you choose `ofInputStream`, the future may complete once the stream is ready, leaving reading and closing the stream as the application's responsibility.

Example:

~~~java
CompletableFuture<HttpResponse<InputStream>> pending =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream());

pending.thenAcceptAsync(response -> {
    try (InputStream body = response.body()) {
        consumeBody(body);
    } catch (IOException error) {
        reportBodyFailure(error);
    }
}, bodyExecutor);
~~~

`bodyExecutor`, `consumeBody`, and `reportBodyFailure` are provided by the application. Use an executor suitable for body reading/decoding and avoid performing heavy blocking work on an executor reserved for other tasks.

Canceling the `CompletableFuture` after the future has already completed and returned an `InputStream` does not substitute for closing that stream. Once the application receives the response, it must manage the body itself according to the chosen handler. For a publisher, cancel `Flow.Subscription`; for an input stream, close the stream.

## 9. Impact on Connections and the Connection Pool

The HTTP client can reuse established connections for subsequent requests when protocol conditions permit. Body consumption determines when a response is considered finished and whether transport resources can be reused.

- **Draining the body:** the client knows the entire response content has been consumed. The connection may be reused if the protocol, server, and connection state allow.
- **Closing the stream early:** the application stops reading. The client releases or cancels body resources; an HTTP/1.1 connection may have to be discarded if it cannot synchronize to the end of the response. With HTTP/2, the stream can be canceled while the underlying connection continues serving other streams.
- **Canceling a publisher:** the subscriber signals it needs no more data. The client can stop delivering body data for that stream according to protocol mechanics.
- **Discarding the body:** the handler reads and drops data, allowing consumption to complete without storing content in the application.

Closing the body does not guarantee the connection will always be reused. The server might close the connection, the response might request closure, a network error might occur, or the protocol might need to cancel the stream. The goal is to terminate the body lifecycle properly so the client has the opportunity to manage resources accurately.

Also distinguish the body from `HttpClient` itself: the response body is managed according to the `BodyHandler` and returned body type. `HttpResponse` is not a resource that the application closes via `response.close()`; no such API exists in this response model. In current JDKs, `HttpClient` has its own lifecycle, yet closing the client at application shutdown does not replace closing open body streams.

## 10. Common Mistakes and Fixes

| Mistake | Possible Consequence | Fix |
|---|---|---|
| Obtaining `ofInputStream()` and ignoring the body | Stream or connection resources remain held for a long time. | Read to EOF or close the stream with try-with-resources. |
| Reading partially and leaving the branch | Body remains unfinished. | Close the stream in every branch, including error handling. |
| Using `ofString()` for very large files | Heap spikes, potential GC pressure or `OutOfMemoryError`. | Use `ofFile()` or streaming processing. |
| Failing to subscribe or request data from a publisher | Body is not consumed according to subscriber demand. | Subscribe, call `request(n)`, and cancel when stopping. |
| Subscriber fails without canceling | Data delivery flow may continue holding resources. | Cancel the subscription when unable to continue and handle the error. |
| Handling body only on success status | Error response bodies are neglected. | Use an appropriate handler for both success and error branches; read, close, or discard. |
| Canceling the future but forgetting the received stream | The body stream still has its own lifecycle. | Close the stream after the response has been delivered to the application. |

## 11. Checklist Before Putting HTTP Client Code into Production

- [ ] Every response body has a clear termination path: drain completely, close, or cancel.
- [ ] Streams and readers are placed in try-with-resources blocks.
- [ ] The chosen handler matches the maximum payload size.
- [ ] Error bodies are handled as well, not only 2xx status bodies.
- [ ] Logged content is filtered so sensitive information is not exposed.
- [ ] Publishers follow backpressure and cancel subscriptions when stopping early.
- [ ] Asynchronous body processing uses an appropriate executor.
- [ ] Repeated load tests are run to detect growth in connections, sockets, or memory over time.

## Conclusion

In `java.net.http.HttpClient`, the response body lifecycle depends on the selected `BodyHandler`. Handlers producing `String`, `byte[]`, a file, or a discarded value manage body consumption in their own way; handlers returning `InputStream` require the application to drain or close the stream; handlers returning a publisher require the subscriber to manage demand and cancel when data is no longer needed. Proper body handling releases resources promptly, avoids holding unnecessary connections, and maintains stable service under load.

## References

- [Java 26 API – HttpClient](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java 26 API – HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html)
- [Java 26 API – HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html)
- [Java 26 API – Flow](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.html)
- [Java 26 API – InputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html)
- [JEP 321: HTTP Client (Standard)](https://openjdk.org/jeps/321)
