# Response Buffering, Flushing, and When a Response Is Committed

In a Servlet application running on Apache Tomcat, the response is typically written into a buffer before data is handed down to the network layer. This mechanism lets the application prepare the body, status, and headers before transmitting them. When the buffer fills up or the application explicitly flushes, Tomcat commits the response: status and headers are locked in for transmission, and the body begins moving down through subsequent output layers. After that point, the application can no longer arbitrarily change the status, modify headers, or swap the response for an error page.

Understanding buffering, flushing, and commitment is essential when building APIs, file downloads, streaming, Server-Sent Events (SSE), error handling, and performance tuning. A committed response can still transmit additional body bytes, while its HTTP metadata is finalized. Conversely, calling flush in the Servlet API does not guarantee the browser renders data immediately, because the connector, TLS, reverse proxy, and client may each hold buffers of their own.

This lesson belongs to the HTTP Processing chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. It covers the response lifecycle in Servlet/Tomcat, buffer control operations, when commitment happens, error handling before and after commit, and buffering layers in production.

## 1. Which Layers Does a Response Traverse?

When a servlet writes data, bytes are not necessarily sent out as an immediate network packet. Data passes through multiple layers:

~~~text
Servlet / Filter / JSP
        |
        v
HttpServletResponse
        |
        v
Servlet response buffer
        |
        v
Tomcat Coyote output buffer
        |
        v
HTTP protocol handler
        |
        v
Socket / TLS buffers
        |
        v
Reverse proxy / load balancer (if any)
        |
        v
Client / browser
~~~

Each layer serves a distinct purpose:

| Layer | Role |
|---|---|
| Servlet response buffer | Holds body temporarily so the application can modify or discard the response before commit |
| Tomcat/Coyote output | Translates body and metadata into the representation required by the HTTP Connector |
| Protocol handler | Produces HTTP/1.1 bytes or HTTP/2 frames, handling framing and connection state |
| Socket/TLS | Writes data to the network and encrypts it if using HTTPS |
| Reverse proxy | May coalesce, compress, buffer, or delay data before sending to the client |
| Browser/client | May buffer incoming bytes further before rendering or handing them to client code |

In the Servlet API, **`HttpServletResponse.isCommitted()`** reflects the response's commit state at the container boundary. It does not indicate whether a proxy has finished forwarding data or whether the browser has rendered the content.

## 2. What Is the Response Buffer For?

The Servlet container normally holds the body in a buffer before writing to the underlying output layer. While the application builds the response, buffering allows it to:

- Write part of the body and still change the status or headers.
- Clear written content if a different response must be returned.
- Coalesce small writes into more efficient writes at lower layers.
- Delay commitment until HTTP metadata is complete.

For instance, an application might serialize a portion of JSON, validate state, and if an error occurs, clear the buffer to return a valid error payload. That flexibility exists only while the response remains uncommitted.

The buffer is not an unbounded store for an entire response. When written bytes exceed buffer capacity, the container automatically flushes to continue transmitting body data. From the moment a flush commits the response, status and headers are locked in.

### 2.1. Buffer Size

The Servlet API provides **`setBufferSize(int)`** to request a response buffer size. The container may adjust the actual size to what it supports; do not assume every container or version shares the same default.

Configure the size before writing any body content:

~~~java
response.setBufferSize(16 * 1024);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
~~~

If body bytes have already been written or the response is committed, calling **`setBufferSize`** is invalid and may throw `IllegalStateException`. Decide on buffer sizing at the start of response generation.

A larger buffer can delay commitment and give the application more time to finalize the response. However, every open response can retain more memory. Under high concurrency, overly large buffers increase heap usage and garbage collection pressure. Smaller buffers hold less memory per request but fill and commit sooner.

No single buffer size fits every endpoint. Small JSON payloads, large file downloads, streaming, and SSE have very different characteristics.

## 3. When Is a Response Committed?

A response is committed when the container begins sending the HTTP status and headers down to the output layer. Common triggers that commit a response include:

1. The application calls **`response.flushBuffer()`**.
2. The application calls **`flush()`** on `PrintWriter` or `ServletOutputStream`.
3. The response buffer fills up and the container automatically flushes.
4. The application closes or finishes output in a way that triggers a flush.
5. The application calls response-control APIs such as **`sendError()`** or **`sendRedirect()`**.

Exact timing depends on the execution path and container, but the guiding rule is clear: once **`isCommitted()`** returns `true`, the application must treat status and headers as immutable.

### 3.1. Checking State with isCommitted()

~~~java
if (response.isCommitted()) {
    // Status and headers have been committed.
    // Cannot replace the response with a new status/headers.
} else {
    // Can still reset the buffer or alter the response.
}
~~~

**`isCommitted()`** is helpful during exception handling, though it should not be used as a synchronization mechanism across multiple threads. A single response should never be written to concurrently by multiple threads without explicit coordination.

### 3.2. Filling the Buffer Also Commits the Response

Suppose the response buffer is 8 KB and the application writes a body larger than 8 KB without calling flush. Once the buffer fills, the container automatically pushes data downward to free buffer space. This commits the response even though the application never called `flushBuffer()`.

This explains why an endpoint can change the status when returning small JSON responses yet fails to change status after writing larger output. Never assume "we never called flush" means the response is still uncommitted.

## 4. How Do flushBuffer(), flush(), and close() Differ?

| Operation | Primary effect |
|---|---|
| `response.flushBuffer()` | Asks the Servlet container to flush the response buffer downstream; commits the response |
| `writer.flush()` | Flushes writer data; normally commits the response |
| `outputStream.flush()` | Flushes stream data; normally commits the response |
| `writer.close()` / `outputStream.close()` | Closes the output stream/writer and flushes remaining data; finishes body output |
| Exceeding buffer capacity | Container automatically flushes and commits |

`flushBuffer()` is a `ServletResponse` API; `flush()` is a Java writer or stream API. Both can trigger commitment, though they live at different abstraction layers.

### 4.1. Example: Writing a Response and Flushing

~~~java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    response.setContentType("text/plain");
    response.setCharacterEncoding("UTF-8");

    PrintWriter writer = response.getWriter();
    writer.write("First chunk of data\n");
    writer.flush();

    // By this point the response is normally committed.
    writer.write("Next chunk of data\n");
}
~~~

After `writer.flush()`, the application can continue writing body content while the output remains valid. However, it cannot switch the status from 200 to 500 or alter already-sent headers. If processing fails after flushing, the application must handle it as a mid-stream failure.

### 4.2. Flushing Does Not Mean the Client Sees Data Immediately

`flushBuffer()` instructs the container to push data out of its Servlet buffer. Bytes may still reside in buffers within the protocol handler, TLS, OS kernel, reverse proxy, or browser. If a reverse proxy has response buffering enabled, the proxy may wait for additional bytes or the complete response before forwarding to the client.

Therefore, distinguish four states:

- **Servlet response committed:** status/headers are locked at the container.
- **Bytes written to socket:** the network stack has accepted data from the container.
- **Bytes arrived at client:** data has crossed the network to the peer.
- **Data rendered:** the browser or client application has parsed and displayed it.

A flush in the Servlet API only triggers the first step; it does not guarantee the subsequent three stages have completed.

## 5. resetBuffer() and reset(): Modifying the Response Before Commit

While the response remains uncommitted, the Servlet API lets you discard written content to prepare a different response.

### 5.1. resetBuffer()

**`resetBuffer()`** clears body bytes currently in the response buffer while preserving already-set status and headers.

~~~java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("text/plain");
response.getWriter().write("Temporary content");

// While uncommitted, clears only the body.
response.resetBuffer();
response.getWriter().write("Replacement content");
~~~

This is useful when an application has written partial body output and needs to replace the body while keeping current metadata.

### 5.2. reset()

**`reset()`** clears the buffered body, clears set headers, and resets the status to its default state. It allows starting a fresh response while uncommitted.

~~~java
if (!response.isCommitted()) {
    response.reset();
    response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
    response.setContentType("application/json");
    response.setCharacterEncoding("UTF-8");
    response.getWriter().write(
        "{\"error\":\"internal_error\"}"
    );
}
~~~

Both `reset()` and `resetBuffer()` are invalid after commit and can throw `IllegalStateException`. `resetBuffer()` preserves status/headers, whereas `reset()` clears response metadata as well.

Note: once the application has obtained `getWriter()` or `getOutputStream()`, it should not arbitrarily switch output methods. The Servlet API forbids calling both on the same response. Choose writer or output stream upfront based on data type.

## 6. How sendError() and sendRedirect() Affect Commit

These two APIs do more than write a body: they control HTTP status and container response handling.

### 6.1. sendError()

**`sendError(status)`** instructs the container to emit an HTTP error response. While uncommitted, the container clears the buffer, sets the error status, and runs configured error pages. Afterward, the application must not continue writing normal body output.

~~~java
if (invalidRequest) {
    response.sendError(HttpServletResponse.SC_BAD_REQUEST,
                       "Invalid request");
    return;
}
~~~

If already committed, `sendError()` cannot alter the status and typically throws `IllegalStateException`. To return custom structured JSON errors, set the status and write JSON before commit rather than relying on default HTML error pages.

### 6.2. sendRedirect()

**`sendRedirect(location)`** instructs the container to produce a redirect response and set the `Location` header. It clears any uncommitted buffer and configures the redirect status per Servlet/container rules.

~~~java
response.sendRedirect(request.getContextPath() + "/login");
return;
~~~

Do not continue writing body output after `sendRedirect()`. If already committed, the redirect cannot modify the sent response and the API may throw `IllegalStateException`.

### 6.3. Do Not Mix sendError/sendRedirect with a Flushed Body

A common bug is writing partial output, flushing so the user sees early progress, then hitting an error and calling `sendError(500)`. Once committed, Tomcat cannot go back to change the status or headers. The result is an exception in logs or a truncated response body.

If returning accurate HTTP error statuses is required, defer flushing until critical fallible operations finish. For true streaming where errors can occur mid-stream, define an in-stream error representation (if the application protocol supports it) and log on the server.

## 7. Ordering Status, Headers, Encoding, and Body

To avoid premature commits, configure metadata before obtaining the writer or writing body bytes.

~~~java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-store");
response.setBufferSize(16 * 1024);

PrintWriter writer = response.getWriter();
writer.write("{\"status\":\"ok\"}");
~~~

Key rules:

- Set status, content type, charset, and headers before writing the body.
- Set buffer size before any body content is written.
- `getWriter()` locks in the response's character encoding at the time it is retrieved.
- Changing character encoding after calling `getWriter()` has no effect.
- Never call both `getWriter()` and `getOutputStream()` on the same response; the container throws `IllegalStateException`.
- Use `getOutputStream()` for binary payloads such as PDF, ZIP, or image files.
- Use `getWriter()` with an explicit charset for text payloads such as JSON, HTML, or CSV.

### 7.1. Content-Length Is Byte Count, Not Character Count

`Content-Length` specifies the body length in bytes over HTTP. In UTF-8, a single character can span multiple bytes. Never use `String.length()` as `Content-Length` for Unicode text.

When setting length manually, compute it from the encoded byte array:

~~~java
byte[] body = json.getBytes(StandardCharsets.UTF_8);

response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.setContentLength(body.length);
response.getOutputStream().write(body);
~~~

If the response is compressed or transformed by a filter, `Content-Length` must reflect the final transformed byte count. For streaming responses where final length is unknown upfront, let the container and protocol handler handle framing. Never manually set `Transfer-Encoding` in a Servlet response.

## 8. Buffering and Framing in HTTP/1.1 and HTTP/2

While the Servlet API provides a unified response model, Tomcat encodes the body according to the active protocol.

### 8.1. HTTP/1.1

When response length is known, the server can send `Content-Length`. When length is unknown and the connection is kept open for reuse, HTTP/1.1 typically uses a framing mechanism such as chunked transfer coding, splitting body data into chunks terminated by a zero-length chunk.

Servlet applications must not emit chunk markers manually or set `Transfer-Encoding`. Tomcat Coyote and the Connector manage HTTP framing.

### 8.2. HTTP/2

HTTP/2 transmits body content inside stream `DATA` frames. It does not use HTTP/1.1 chunked transfer coding; never set `Transfer-Encoding: chunked` on HTTP/2 responses. When the response finishes, the stream is closed per HTTP/2 framing rules.

Servlets still write and flush through the standard writer/stream APIs. Tomcat translates those operations into appropriate frames in the protocol handler.

### 8.3. Incorrect Content-Length Can Corrupt the Response

If `Content-Length` is smaller than actual bytes written, trailing data may be truncated or behave unexpectedly. If larger than actual bytes sent, the client may hang waiting for remaining bytes or treat the response as incomplete. Exact behavior varies by protocol and connection closure.

Set `Content-Length` only when the exact final byte count is known. For dynamic, compressed, or streaming responses, letting the container manage framing is safer.

## 9. Streaming: Intentional Partial Flushing

For file downloads, large report exports, SSE, or time-sliced output, buffering the entire body in memory is unsuitable. The application can write incrementally and flush at deliberate intervals.

Illustrative text streaming example:

~~~java
protected void doGet(HttpServletRequest request,
                     HttpServletResponse response) throws IOException {
    response.setContentType("text/plain");
    response.setCharacterEncoding("UTF-8");

    PrintWriter writer = response.getWriter();
    for (int i = 1; i <= 5; i++) {
        writer.println("record-" + i);
        writer.flush();
    }
}
~~~

The first flush commits the response. Subsequent flushes push more body data, though status and headers can no longer change. Do not flush after every character or line unnecessarily; overly frequent flushing increases downstream write syscalls and defeats buffering efficiency.

### 9.1. SSE and Long-Lived Responses

SSE uses `text/event-stream` responses to push events over time. Minimal example:

~~~java
response.setContentType("text/event-stream");
response.setCharacterEncoding("UTF-8");
response.setHeader("Cache-Control", "no-cache");

PrintWriter writer = response.getWriter();
writer.write("event: status\n");
writer.write("data: started\n\n");
writer.flush();
~~~

In production, include connection lifecycle handling, heartbeats, timeouts, client-disconnect handling, and limits on concurrent long-lived connections. If a reverse proxy buffers responses, SSE events may stall at the proxy even after the servlet flushes. Configure the proxy appropriately—such as disabling response buffering on SSE routes per infrastructure policy.

Never size a huge response buffer to hold an entire long stream. The goal of streaming is bounding memory usage and pushing chunks at a steady cadence.

## 10. Servlet Asynchronous Processing and Commit

With Servlet asynchronous processing, an application can return the initial worker thread to the container while background work generates the response. Even so, the response still obeys buffering and commitment rules.

Conceptual example:

~~~java
@WebServlet(urlPatterns = "/async-report", asyncSupported = true)
public class AsyncReportServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");

        AsyncContext async = request.startAsync();
        async.start(() -> {
            try {
                PrintWriter writer = response.getWriter();
                writer.write("report-ready\n");
                writer.flush();
            } catch (IOException e) {
                // Log and handle according to connection state.
            } finally {
                async.complete();
            }
        });
    }
}
~~~

This example is simplified to illustrate flow. Production code must ensure filters and servlets support async, prevent concurrent response writes across threads, and handle timeouts/errors via `AsyncListener`.

`AsyncContext.complete()` ends the request's async processing cycle. It does not guarantee the browser has received or rendered every byte. If a background task fails after the response is committed, the application cannot call `sendError()` to change the status.

For non-blocking output with `WriteListener`, obey the `onWritePossible()` callback and write only while `ServletOutputStream.isReady()` returns `true`. This provides Servlet-level backpressure; never write unbounded data when the container signals not ready.

## 11. JSP and Buffering

JSP also includes page-level output buffering. The page directive configures `buffer` and `autoFlush`.

~~~jsp
<%@ page buffer="16kb" autoFlush="true" %>
~~~

- `buffer` sets the output buffer size for the JSP.
- `autoFlush="true"` flushes the buffer automatically when full.
- With `autoFlush="false"`, filling the buffer causes JSP to throw `IOException` rather than auto-flushing.
- `<jsp:flush/>` flushes the current output.

Once a JSP flushes output and commits the response, a downstream exception later on the page cannot replace the response with an error page. Avoid early flushes while fallible operations remain that might require a different HTTP status.

## 12. Response Compression and Additional Buffer Layers

Tomcat or a reverse proxy may compress responses with gzip or similar encodings. Compressors buffer data internally to produce efficient compressed blocks. When the application flushes, data passes downward, yet proxies or clients may still buffer.

Key considerations:

- Compression changes body byte size, so `Content-Length` (if sent) must reflect compressed bytes.
- A compression filter may introduce its own internal buffer.
- Reverse proxies may enable response buffering or caching.
- TLS records and OS socket buffers can delay immediate delivery to the client.
- Browsers may wait for enough bytes or structural markers before rendering.

When testing streaming, verify one tier at a time. Call Tomcat directly over the internal network, then call through the proxy and compare arrival timings. If delays appear only behind the proxy, inspect proxy buffering and compression before altering Servlet buffer settings.

## 13. Handling Exceptions Before and After Commit

This is one of the primary reasons to understand `isCommitted()`.

### 13.1. Exceptions While Uncommitted

If the response has not yet committed, the application can clear the buffer and return a structured error:

~~~java
try {
    buildResponse(response);
} catch (Exception e) {
    log.error("Cannot build response", e);
    if (!response.isCommitted()) {
        response.resetBuffer();
        response.setStatus(HttpServletResponse.SC_INTERNAL_SERVER_ERROR);
        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
            "{\"error\":\"internal_error\"}"
        );
    }
}
~~~

This assumes `buildResponse` has not flushed or closed the writer/stream. If it already committed the response, resetting the buffer cannot restore status or headers.

### 13.2. Exceptions After Commit

After commit:

- Do not call `reset()` or `resetBuffer()` to swap responses.
- Do not call `sendError()` or `sendRedirect()` to alter the status.
- Do not append an HTML error page onto a partial JSON/PDF/stream payload.
- Log the exception, request ID, and bytes sent if available.
- Close or terminate the stream appropriately for the active protocol and API.
- Monitor client disconnects, broken pipes, and I/O errors.

For streaming endpoints, mid-stream failures must be accounted for in the protocol design. If the application protocol supports error events, send a terminal error event before closing the stream; the committed HTTP status itself cannot be changed.

## 14. Common Response Commit Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `IllegalStateException: Cannot call sendError() after the response has been committed` | Body flushed or buffer filled before `sendError()` | Defer flushing, check `isCommitted()`, and handle mid-stream errors |
| `IllegalStateException` on `reset()` | Response already committed | Do not reset after commit; log and close response |
| Header changes ignored despite `setHeader()` | Headers already sent or response committed | Set headers before writing body or flushing |
| Wrong character encoding | `getWriter()` called before setting encoding | Set content type and charset before `getWriter()` |
| `getWriter()` and `getOutputStream()` conflict | Both APIs used on the same response | Pick one output API matching the payload type |
| Client receives truncated body or hangs | Wrong `Content-Length` or stream never finalized | Compute exact byte length or let container frame; close/complete properly |
| SSE arrives in bursts | Proxy/browser buffering or missing flushes | Check each tier, proxy config, and heartbeats |
| Error page appended after partial JSON | Exception thrown after body committed | Avoid emitting new error HTML; design stream errors and server logging |
| Memory spikes with large responses | Oversized buffers or in-memory response retention | Right-size buffers, stream output, cap concurrency/body size |
| Compressed response has wrong `Content-Length` | Length calculated before compression filter ran | Avoid setting `Content-Length` manually when compression alters size |

## 15. Observing and Testing in Tomcat

When investigating commit/flush behavior, record:

- Status code, response headers, and when headers were transmitted.
- When the application wrote body chunks and called flush.
- Body size, `Content-Length`, and `Transfer-Encoding` for HTTP/1.1.
- Active protocol (`HTTP/1.1` or `HTTP/2`) on each leg.
- Time from servlet entry to first flush and to final write.
- Open response count, async request count, and buffer/body memory usage.
- Proxy logs, compression behavior, and client disconnects.

You can add targeted debug logs around key checkpoints:

~~~java
log.debug("before flush: committed={}", response.isCommitted());
response.flushBuffer();
log.debug("after flush: committed={}", response.isCommitted());
~~~

Never log sensitive payloads, cookies, `Authorization` headers, or full bodies just for debugging. Use byte counters rather than logging raw contents.

Test streaming behavior with `curl`:

~~~bash
curl -N -i https://app.example.test/events
~~~

The `-N` flag disables `curl`'s client-side buffering so chunks display as they arrive. If data still arrives in bursts, an upstream proxy or server buffer is holding it—compare direct backend calls against proxied calls to pinpoint the buffering layer.

With HTTP/2, use an HTTP/2-capable client and inspect the negotiated protocol. Do not infer commit behavior solely from TCP packet counts, as HTTP/2 multiplexes multiple streams over a single connection.

## 16. Choosing a Buffering Strategy by Response Type

| Response type | Recommended strategy | Rationale |
|---|---|---|
| Small, fast JSON responses | Default or moderate buffer; flush only on completion | Enables error handling before commit and minimizes writes |
| Large JSON with known size | Buffer within limits or stream; set exact `Content-Length` if feasible | Clear framing when required, balanced against heap usage |
| Large files | Stream in blocks; never hold full file on heap | Bounds memory; respects backpressure and client disconnects |
| Large CSV/reports | Generate incrementally and flush at steady intervals | Avoids filling buffers or heap with full output |
| SSE | Flush per event or small batch; send heartbeats and check proxy buffering | Clients expect prompt delivery as events occur |
| Async responses | Maintain a single writer flow; handle timeouts/errors and call `complete()` properly | Prevents concurrent writes and premature/leaked lifecycles |
| JSP/HTML | Keep enough buffer to finalize metadata and handle errors before flush | Prevents committing before page rendering finishes |

There is no universal "always flush" or "never flush" rule. Base your choice on latency goals, error-handling needs, payload sizes, concurrency, and network layer behavior.

## 17. Pre-Production Response Handling Checklist

- [ ] Status, content type, charset, and headers are set before writing the body.
- [ ] Buffer size is configured prior to the first write if customized.
- [ ] Code accounts for automatic commits when the buffer fills.
- [ ] Only one of `getWriter()` or `getOutputStream()` is used per response.
- [ ] `Content-Length` is set only when the exact final byte count is known.
- [ ] `Transfer-Encoding` is never set manually in Servlet responses.
- [ ] Error handling checks `isCommitted()` before attempting response replacement.
- [ ] `reset`/`sendError`/`sendRedirect` are never called after commit.
- [ ] Streaming uses deliberate flush cadence, bounded resources, and disconnect handling.
- [ ] Async responses handle timeouts, error listeners, and proper `complete()` lifecycle.
- [ ] Proxy buffering, compression, and TLS behavior have been verified in real topology.
- [ ] Both HTTP/1.1 and HTTP/2 have been tested if both are served.
- [ ] Logs capture commit timing and state without exposing sensitive data.

## 18. Official References

- [Jakarta Servlet 6.0 - ServletResponse API](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletresponse): `flushBuffer`, `isCommitted`, `reset`, `resetBuffer`, and `setBufferSize`.
- [Jakarta Servlet 6.0 - HttpServletResponse API](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservletresponse): `sendError`, `sendRedirect`, status, and response headers.
- [Apache Tomcat 10.1 - Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): HTTP Connector settings and related output behavior.
- [Jakarta Server Pages 3.1 Specification](https://jakarta.ee/specifications/pages/3.1/): JSP page `buffer`, `autoFlush`, and output flushing.
- [RFC 9112 - HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing and `Content-Length`/`Transfer-Encoding`.
- [RFC 9113 - HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `DATA` frames and HTTP/2 stream termination.

The response buffer gives applications room to finalize body content and metadata before transmission. Commitment is the boundary after which status and headers cannot be altered. Flushing pushes data out of the Servlet buffer, though it does not guarantee the client immediately receives or renders it since downstream layers may continue buffering. When designing responses, choose flush timing to match content type, gate error recovery on `isCommitted()`, compute `Content-Length` in bytes, and validate behavior through the actual production connector and proxy stack.
