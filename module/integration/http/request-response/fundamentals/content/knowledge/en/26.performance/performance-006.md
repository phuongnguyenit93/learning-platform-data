# Streaming by Line to Bound Memory and Receive Data Early

An HTTP response does not necessarily have to be downloaded completely before the client begins processing it. When the body consists of multiple independent records separated by newlines, the client can **read line by line as data arrives**, process the current record, and continue waiting for the next one. This approach is especially useful for logs, large query results, job progress streams, and real-time events.

In the HTTP request–response journey, this technique is directly tied to **status codes, headers, bodies, message framing, and connections**. The client still needs to read the status and headers first to understand the body; however, instead of holding the entire body in memory, it consumes a byte stream incrementally and identifies line boundaries at the content layer.

> Key idea: **Line boundaries are a convention of the application data, not boundaries of TCP packets, HTTP/1.1 chunks, or HTTP/2/HTTP/3 frames.** A single network read may contain half a line, multiple lines, or part of a UTF-8 character. The reader must reassemble bytes into characters before identifying complete lines.

## 1. When Should You Read Line by Line?

Imagine a client calling **GET /api/export/books** to receive one million book records. If the server outputs each record as an independent JSON line, the client has two options:

| Approach | When First Record Is Processed | Body-Related Memory | Suitable Scenarios |
|---|---|---|---|
| **Buffer entire body, then parse** | After the entire body has been received | Usually grows with total response size | Small bodies, need to process as a single unit. |
| **Read and process line by line** | When the first complete line arrives and is decoded | Mainly proportional to largest line size, buffers, and in-flight work | Multiple independent records, exports, logs, progress, events. |

Suppose the server sends headers at 80 ms, the first line at 120 ms, the second line at 350 ms, and completes the response at 5 seconds:

~~~text
Time            0      80 ms   120 ms       350 ms                  5 s
                |-------|--------|------------|------------------------|
HTTP            GET   Headers  Line 1       Line 2                  End

Read whole body ....................................................Process
Read by line                 Process 1    Process 2                 Done
~~~

With properly formatted data and network layers that allow early delivery, the client can display the first line after about 120 ms instead of waiting 5 seconds. This improves **time to first useful result**; it does not necessarily mean total completion time for the whole response decreases.

**Lesson objectives:**

- Distinguish HTTP chunked/framed body transmission from application-level line-by-line reading.
- Understand why simply reading line by line is **not enough** to guarantee bounded memory if individual lines or processing queues can grow unbounded.
- Use Java **HttpClient** and **BufferedReader** to process responses line by line, close streams properly, and check status and content encoding.
- Distinguish **NDJSON** from **Server-Sent Events (SSE)** and know when to wait for a blank line to form a complete event.
- Analyze latency, buffering, timeouts, network errors, and stream integrity.

## 2. Four Layers to Distinguish: Network, HTTP, Characters, and Lines

When a client receives a text response, data passes through several layers:

~~~mermaid
flowchart LR
    A["TCP byte stream / QUIC stream"] --> B["HTTP message framing<br/>Content-Length, chunked, or DATA frames"]
    B --> C["Representation bytes<br/>decode Content-Encoding if present"]
    C --> D["Character decoding<br/>UTF-8, ..."]
    D --> E["Line assembly<br/>LF, CRLF per data protocol"]
    E --> F["Record processing<br/>NDJSON / SSE / logs"]
~~~

### 2.1. Transport Boundaries Differ from Record Boundaries

In **HTTP/1.1**, a body may have **Content-Length**, use **Transfer-Encoding: chunked**, or follow corresponding message-termination rules. With **HTTP/2** and **HTTP/3**, the body travels in data frames of a stream; the application does not need to—and should not—manually parse HTTP/1.1 chunks here.

Example application data to read:

~~~text
{"id":1,"name":"HTTP"}
{"id":2,"name":"Cache"}
~~~

The server might transmit it in three arbitrary parts:

~~~text
Transmission part 1: {"id":1,"na
Transmission part 2: me":"HTTP"}\n{"id":2,
Transmission part 3: "name":"Cache"}\n
~~~

Or combine both lines into one transmission. The client **cannot** rely on the number of socket read calls or chunk/frame boundaries to infer how many records exist. It must look for line delimiter characters after decoding with the right charset.

**Content-Length can exist on a response read incrementally**: knowing total length does not force the client to wait for the entire body. Conversely, lacking Content-Length does not prove the server is pushing the body record by record. In HTTP/1.1, **chunked** represents a body of unknown length, but a **chunk** does not correspond to a **line**.

### 2.2. Decode Bytes Before Splitting Lines

With UTF-8 text, a Vietnamese character may span multiple bytes. If a network read splits right in the middle of a character's bytes, converting individual byte arrays directly into strings can corrupt text. **InputStreamReader** or a stateful character decoder properly reassembles bytes before **BufferedReader** handles lines.

Regarding line endings:

- **NDJSON / JSON Lines** data typically separates records with **LF (\n)**, and may encounter **CRLF (\r\n)**.
- **BufferedReader.readLine()** recognizes LF, CR, or CRLF; the line terminator is not included in the returned string.
- Other line-oriented protocols may specify their own endings. The client must read according to the **Content-Type** contract, rather than assuming every text response is "one record per line".

### 2.3. A Single Line Read May Still Wait

If the server has sent 20 KB without sending a newline character, **readLine()** will typically wait until a line terminator or end of stream is received. Similarly, the server may write a line without **flushing**, or a proxy/compressor may buffer data before forwarding. Thus "streaming" at the API level only creates the **capability** for early processing; actual latency depends on the entire chain: server → proxy → network → client.

## 3. Application Format Defines What a Line Means

### 3.1. NDJSON: One JSON Object/Value per Line

**Newline Delimited JSON (NDJSON)** uses one complete JSON text per line. A response might look like:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: no-store

{"id":101,"title":"HTTP fundamentals"}
{"id":102,"title":"Status codes"}
{"id":103,"title":"Content negotiation"}
~~~

Here the illustration shows a text body. In actual execution, bytes are transmitted using the framing mechanism of the HTTP version in use. **application/x-ndjson** is a commonly used media type for this format; client and server must agree on the data contract.

Advantage: once a line is read, the client can parse it independently into a JSON object, process it, and release references to it. If line 15,000 has a syntax error, a clear policy is needed: skip and log, stop and report an error, or ask the server to resend from a valid position. Do not arbitrarily treat a parse error as an empty record.

**Do not confuse NDJSON with a standard JSON array:**

~~~json
[
  {"id":101},
  {"id":102}
]
~~~

This is a single JSON document containing an array that may span multiple lines, where **a single line is not necessarily complete JSON**. To stream a very large JSON array, a stateful streaming JSON parser (such as a token parser from an appropriate library) is required; you cannot just call readLine and parse each line individually.

### 3.2. SSE: Multiple Lines Form One Event

**Server-Sent Events (SSE)** uses **Content-Type: text/event-stream** for a unidirectional event stream from server to client. For example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache

event: progress
id: 71
data: {"percent":20}

event: progress
id: 72
data: {"percent":80}

: heartbeat

event: done
id: 73
data: {"percent":100}

~~~

In SSE, **a blank line terminates an event block**; **event:**, **id:**, **data:**, and **retry:** lines have specific meanings, while lines starting with a colon are comments. Multiple **data:** lines within one event are concatenated with newline characters according to SSE rules. Therefore, you must not treat each **data:** line as an independent event.

Browsers typically use **EventSource**, which automatically parses SSE and has built-in reconnection. On reconnect, **Last-Event-ID** can assist resuming from the last received event; how events are stored, deduplicated, and replayed must still be explicitly designed by the application/server.

~~~javascript
const stream = new EventSource("/events");

stream.addEventListener("progress", (event) => {
  const progress = JSON.parse(event.data);
  console.log("Progress:", progress.percent);
});

stream.addEventListener("done", () => {
  stream.close();
});

// When monitoring is no longer needed, call stream.close() to release the connection.
~~~

SSE is well suited for progress updates, status notifications, and monitoring dashboards. If both client and server need to proactively send messages bidirectionally on a continuous basis, consider another bidirectional communication technology based on system requirements.

### 3.3. Logs/Plain Text and Other Formats

**text/plain** may contain multiple lines without promising "each line is one business record". A Java error log entry may span multiple stack-trace lines. Conversely, a valid CSV record may contain newlines inside quoted fields. Reading line by line is still helpful for display, but **business parsing** must follow the format specification rather than inferring boundaries from every newline.

## 4. Reading an HTTP Response Line by Line in Java

### 4.1. Why BodyHandlers.ofString() Is Not Enough

Java **HttpClient** provides multiple **BodyHandler** implementations. Compare two approaches:

~~~java
// Waits and builds the entire String before further processing.
HttpResponse<String> whole =
    client.send(request, HttpResponse.BodyHandlers.ofString());

// Receives an InputStream and consumes the body incrementally.
HttpResponse<InputStream> streaming =
    client.send(request, HttpResponse.BodyHandlers.ofInputStream());
~~~

If you call **whole.body().lines()**, lines are split from a **String already in memory**; this does not turn a fully buffered response into streaming network reads. By contrast, **ofInputStream()** lets you read data as soon as response headers arrive, without accumulating the entire body in a String.

Java also provides **HttpResponse.BodyHandlers.ofLines()**, returning a **`Stream<String>`** to consume line by line. This is concise; when you need to **limit the size of each line** and explicitly control decoding, the **ofInputStream() + BufferedReader** pattern lets you implement concrete checks.

### 4.2. Self-Contained Example: NDJSON with Per-Line Length Limit

The code below uses **Java 11+**, assuming the endpoint returns uncompressed UTF-8 NDJSON. It:

1. Sends **GET** with an appropriate **Accept** header, requesting an uncompressed representation for illustration.
2. Checks **status** and **Content-Encoding** before interpreting the body.
3. Uses **BufferedReader** to decode UTF-8 and read incrementally.
4. Limits a line to **16,384 UTF-16 char units**; an overly long line throws an error instead of growing memory indefinitely.
5. Closes the reader so the underlying response body is closed on both success and exceptions.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class ReadNdjson {
    private static final int MAX_LINE_CHARS = 16_384;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/stream/books"))
                .header("Accept", "application/x-ndjson")
                .header("Accept-Encoding", "identity")
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofInputStream()
        );

        // BufferedReader.close() also closes the response.body() InputStream.
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(response.body(), StandardCharsets.UTF_8))) {

            if (response.statusCode() != 200) {
                throw new IOException("HTTP " + response.statusCode());
            }
            String contentEncoding = response.headers()
                    .firstValue("Content-Encoding")
                    .orElse("identity");
            if (!"identity".equalsIgnoreCase(contentEncoding)) {
                throw new IOException("Unsupported encoding: " + contentEncoding);
            }

            String line;
            while ((line = readBoundedLine(reader, MAX_LINE_CHARS)) != null) {
                if (line.isBlank()) {
                    continue; // Depends on NDJSON contract: may need to error on blank lines.
                }
                processRecord(line); // In practice: parse JSON, process, do not accumulate all.
            }
        }
    }

    // Bounds memory used per line; handles LF and CRLF.
    // Do not use for protocols that use bare CR as a line terminator.
    private static String readBoundedLine(BufferedReader reader, int maxChars)
            throws IOException {
        StringBuilder line = new StringBuilder(Math.min(maxChars, 1024));
        int ch;
        while ((ch = reader.read()) != -1) {
            if (ch == '\n') {
                return withoutTrailingCR(line);
            }
            if (line.length() >= maxChars) {
                throw new IOException("Line exceeded limit of " + maxChars + " chars");
            }
            line.append((char) ch);
        }
        return line.length() == 0 ? null : withoutTrailingCR(line);
    }

    private static String withoutTrailingCR(StringBuilder line) {
        int size = line.length();
        if (size > 0 && line.charAt(size - 1) == '\r') {
            line.setLength(size - 1);
        }
        return line.toString();
    }

    private static void processRecord(String jsonText) {
        // Replace with a JSON parser / per-record business logic.
        System.out.println(jsonText);
    }
}
~~~

**Operational conditions to keep in mind:**

- **Accept-Encoding: identity** expresses a preference for uncompressed content, but the client must still inspect the actual response. If the server returns **Content-Encoding: gzip**, it must be decompressed with an appropriate layer (e.g., **GZIPInputStream**) *before* decoding into UTF-8. The example deliberately rejects any content encoding other than identity.
- The example assumes a **UTF-8** contract. If the endpoint declares another charset, you must agree on or select the right charset; never convert bytes arbitrarily.
- The example reads **LF/CRLF** and limits by **UTF-16 chars**, not UTF-8 byte count. If **byte-level** protection is required, add limits at the byte and decoder layers.
- **readBoundedLine** returns remaining content at EOF even if the trailing newline is missing. For protocols requiring a mandatory terminator, validate completeness or use an **end** marker / expected record count; EOF alone does not confirm an export succeeded.
- **processRecord** in the example logs to the console for visibility. In a real application, parse and handle each record, enforce JSON depth/structure caps, track errors, and avoid keeping processed records in an unbounded list.

### 4.3. Shorter Version with BodyHandlers.ofLines()

If the data contract guarantees each line is sufficiently small and inline size limits are unnecessary:

~~~java
HttpResponse<java.util.stream.Stream<String>> response = client.send(
        request, HttpResponse.BodyHandlers.ofLines());

try (java.util.stream.Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("HTTP " + response.statusCode());
    }
    lines.forEach(ReadNdjson::processRecord);
}
~~~

This assumes **client**, **request**, and **processRecord** from the previous example; the snippet only illustrates the line-reading variant. **Stream<String> must be closed**, even if only a few elements are read. **forEach** does not require storing all lines, though slow processing prolongs consumption; **collect(toList())** pulls data into memory and loses the memory benefit of streaming.

When stopping early—for example, needing only the first 100 records—**close the stream/body** in **finally** or **try-with-resources**. Stopping mid-stream and closing early may force the library to cancel the remainder of the response; connection reusability depends on the client, protocol, and reception state.

## 5. Bounding Memory: More Than Just Calling readLine()

If the total response is \(N\) bytes long, reading everything into a **String** or byte array can consume memory growing with \(N\). When reading line by line and processing immediately, working memory typically depends on:

\[
M \approx M_{\text{buffer}} + M_{\text{line}} + M_{\text{record}} + M_{\text{queue}}
\]

Where:

- **buffer**: receive and decoding buffers of the HTTP client/reader;
- **line**: the line currently being accumulated;
- **record**: temporary objects after parsing;
- **queue**: unprocessed records if the client hands work off to other threads/workers.

To keep memory independent of the number of records received, you must **bound line length, record size, and pending work**, and release references after processing. If a single line can be hundreds of MB long, standard **BufferedReader.readLine()** can still use huge memory without reading the whole response into one String. If every line is pushed into a **List** or unbounded queue, memory grows with line count again.

### Backpressure: When the Reader Is Slower Than the Sender

Suppose the server sends 5,000 lines/second while processing logic only keeps up with 500 lines/second. If the client appends every line to an unbounded queue, the queue will swell even though network reception uses streaming.

Three common approaches:

- **Sequential processing** per line if speed is sufficient, keeping a small amount of active data.
- **Bounded queue** with waiting/throttling when full; must define how to cancel/close the stream if unable to keep up.
- **Controlled spilling/buffering** to file or storage when business needs fast ingestion despite slower processing, accompanied by disk caps and recovery mechanisms.

TCP, HTTP/2, and client libraries have their own flow-control mechanisms; however, do not assume they automatically bound an application queue you create yourself. Proxies, libraries, and servers may also have additional buffers. Measure RAM, queue size, and receive/processing rates under real load.

## 6. How Do Servers and Intermediaries Actually Send Data Early?

Client code may read incrementally, yet if the server generates the entire report before writing the body, there will be no "early results". A server emitting NDJSON record by record typically does:

~~~text
1. Send status and appropriate Content-Type.
2. As each record is available, serialize into one JSON text.
3. Write JSON + newline character to the output stream.
4. Flush at an appropriate cadence to push available data.
5. Repeat; close stream on completion or on error/cancellation.
~~~

Pseudocode example:

~~~java
for (Book book : source) {
    writer.write(toJson(book));
    writer.write('\n');
    writer.flush(); // Can batch a few lines before flushing to balance throughput.
}
~~~

**Application-level flushing does not guarantee each line appears immediately at the client.** Web servers, frameworks, reverse proxies, CDNs, compressors, TLS, and network buffers can all affect when bytes arrive. Compression generally reduces total bytes, but if the compressor holds data before flushing, time to first line can increase. Testing must traverse the **actual production infrastructure chain**.

When streaming with unknown length, HTTP/1.1 typically uses **Transfer-Encoding: chunked** for applicable bodies; HTTP/2 and HTTP/3 use their respective protocol framing/streams. Never manually add the **Transfer-Encoding: chunked** header in HTTP/2 or HTTP/3. If Content-Length is already known, incremental writing is still possible as long as framing rules and exact byte counts are satisfied.

For SSE, servers often send heartbeat comments such as **: ping** followed by a blank line to keep activity alive and detect unresponsive connections. However, heartbeats **do not eliminate** timeouts or connection limits enforced by proxies/providers. The server must have a policy for disconnected clients and avoid holding resources indefinitely for cancelled requests.

## 7. Status, Headers, Connections, and Error Handling

### 7.1. Read Status/Headers Before Parsing the Body

Normal flow starts with response headers. The client must branch on status and media type:

| Response | Reasonable Handling |
|---|---|
| **200 OK + application/x-ndjson** | Can read line by line as NDJSON per contract. |
| **200 OK + text/event-stream** | Parse per SSE rules; events end on a blank line. |
| **200 OK + application/json** | Do not automatically assume NDJSON; may be a single JSON document. |
| **204 No Content** | No body to read line by line. |
| **304 Not Modified** | No response body to stream; use cache per conditional semantics. |
| **4xx/5xx** | Handle error according to status; body may be error JSON, HTML, or another format. |
| **3xx redirect** | Check client redirect policy and Location header; the post-redirect endpoint may be the stream to read. |

**Content-Encoding** is representation encoding such as gzip/br; decode properly before splitting lines. **Content-Type** describes the format and may include a charset. **Transfer-Encoding** or DATA frames only describe how the message is transported. Confusing these layers can lead to corrupted parsing or indefinite waiting.

### 7.2. An Open Body Does Not Mean the TCP Connection Must Close Afterwards

In HTTP/1.1, a response can finish while the TCP connection stays open for the next request, depending on framing and reusability. With HTTP/2/HTTP/3, ending one **stream** does not mean the entire network connection closes. Reading to EOF of the response body completes **the current response stream**, not necessarily closing the TCP/QUIC connection.

Conversely, when the application no longer needs the body, it must close the stream/reader. Leaving unfinished streams open can exhaust resources, connection slots, or concurrency capacity.

### 7.3. Timeouts, Cancellation, and Completion

An SSE stream may live for a long time; an export stream may run for minutes. Therefore distinguish:

- **Connect timeout**: limits time to establish the connection.
- **Response headers / request timeout**: limits the corresponding phase as defined by the library.
- **Idle timeout / inter-record timeout**: detects intervals without useful data exceeding business thresholds.
- **Total processing duration and cancellation**: stops work when the user leaves the screen or the system no longer needs the result.

Do not assume simply setting **connectTimeout** or **HttpRequest.timeout** handles all long-lived streaming responses properly; timeout behavior depends on the body handler, library version, and system policy. When strict deadlines or idle timeouts are needed, design stream monitoring and cancellation matching the API in use.

**HTTP 200 only confirms the initial response phase succeeded**; it does not prove the entire data stream completed properly. If the network drops after 300 of 1,000 records, the client may have already processed 300 records before hitting an error. In systems requiring reliability, use **end markers**, **record counts**, **checksums**, **cursors/sequence IDs**, or resume-and-deduplication protocols as appropriate.

When retrying, re-reading may produce duplicate records. If each line triggers a side-effecting action, use **record IDs**, **idempotent** handling, or checkpointing to avoid applying changes twice.

## 8. Observing in Practice with curl and Browsers

**curl** can display an incoming body in real time:

~~~bash
# -N / --no-buffer: disable output buffering in curl itself.
curl -i -N -H 'Accept: application/x-ndjson' \
  https://api.example.com/stream/books

# Watch SSE over time, preserving event/data/comment lines.
curl -i -N -H 'Accept: text/event-stream' \
  https://api.example.com/events
~~~

These URLs are examples; replace them with real endpoints. On Windows PowerShell, you may use **curl.exe** and adjust line-continuation syntax. **-N** does not disable buffering at the server or proxies: it only keeps curl itself from waiting before printing data to the screen.

In DevTools **Network**, check:

1. **Request**: URL, method (usually GET), Accept, Accept-Encoding, Authorization if present.
2. **Response headers**: status, Content-Type, Content-Encoding, Cache-Control, Content-Length, or appropriate framing.
3. **Timing**: time to headers/first byte and time to first record; if the tool does not show per-record milestones, log timestamps in the client application.
4. **Data size, memory, and latency**: the response may still be incomplete when some records have already been processed; measure **time to first useful record** and **total completion time** separately.
5. **Intermediate layers**: test directly against the origin and through proxy/CDN to detect buffering, disconnects, or time limits.

A simple test: the server emits one NDJSON line per second for 10 seconds. If curl with **-N** sees lines appear every second while Java only displays them after 10 seconds, check how the client reads/parses. If both curl and Java wait until the end when going through a CDN but receive early directly from the origin, inspect intermediate buffering/configuration.

## 9. Common Errors and Diagnostics

| Symptom | Common Cause | How to Check and Fix |
|---|---|---|
| Reading line by line yet RAM keeps growing | Using **collect(toList())**, an unbounded list, or unbounded queue | Process and release each record; cap queue, line size, and record size. |
| A very long line makes the app consume huge RAM | **readLine()** accumulates until newline/EOF | Enforce line limits, payload limits, and timeouts as needed. |
| Long wait for first line despite streaming | Server did not flush, proxy buffering, gzip buffering, or no newline | Log timestamps per layer, check line terminators and actual transmission path. |
| Vietnamese text has garbled characters | Splitting UTF-8 bytes per chunk and decoding separately, or wrong charset | Use a stateful decoder and the charset matching the representation. |
| Client JSON parse fails on the very first line | Server returned a JSON array, HTML error, or undecoded compressed body | Check **status**, **Content-Type**, **Content-Encoding**, and raw bytes. |
| SSE shows **data:** lines without emitting events | Missing blank line ending the event, or buggy custom SSE parser | Follow SSE framing; use **EventSource** when appropriate. |
| Client hangs after reading only a few lines | Forgot to close the body or waiting for EOF on a long-lived stream | Close stream on early termination; design cancellation and deadlines. |
| Network drops mid-stream yet system reports success | Relying on **200** status or EOF without a completion signal | Use completion markers, counts/cursors/checksums, and handle transport errors. |
| Retry causes data to be processed twice | Missing ID/cursor and deduplication mechanism | Use record identifiers, checkpoints, and idempotent logic. |

## 10. Thinking Exercise: Choosing a Strategy per Endpoint

A course-management system has three endpoints:

**A. GET /api/courses/42** returns 2 KB of JSON with information for one course. For small bodies, **ofString()** or regular JSON parsing can be simpler; there is no need to switch to NDJSON.

**B. GET /api/courses/export** returns 800,000 records, each a single LF-delimited JSON line up to 8 KB. Use **NDJSON**, **ofInputStream() + BufferedReader**, a 8–16 KB line limit per contract, and sequential processing or a bounded queue. Avoid collecting all results before writing to a file or database.

**C. GET /api/jobs/458/events** sends progress updates every minute. Use **SSE**, keep the connection open when needed, send heartbeats, allow client cancellation, and consider **event IDs** for resuming after reconnect. The client must not treat each **data:** line as a complete event without a terminating blank line.

Each choice is based on the **representation contract and how the body is consumed**, not on HTTP version alone. HTTP/1.1, HTTP/2, and HTTP/3 can all carry incrementally consumed bodies.

## 11. Knowledge Self-Check

**Question 1.** A server sends one NDJSON record across three TCP segments, where the first ends mid-UTF-8 character and the second has no newline yet. When should the client parse?

**Answer:** After the decoder reassembles the characters properly and a **complete line** is received according to the data convention. Never parse per network packet/segment.

**Question 2.** A streaming endpoint has Content-Length: 1000000. Must the client read all 1,000,000 bytes into RAM before processing?

**Answer:** No. **Content-Length** specifies the body length at the HTTP layer; the client can still read incrementally via an InputStream if supported by the tooling.

**Question 3.** Why can calling BufferedReader.readLine() still cause an out-of-memory condition?

**Answer:** A single line may be extremely long or lack a newline. **readLine()** will keep accumulating; you must bound line length and pending work.

**Question 4.** An SSE response contains two **data:** lines followed by a blank line. How many events is that?

**Answer:** Normally **one event** with the data segments joined according to SSE rules, not two events.

**Question 5.** The server delivers all 10 lines after 10 seconds, even though the client reads line by line and uses curl -N. Why is data not arriving early?

**Answer:** Check whether the server generates and flushes each line, whether newlines are present, and whether proxy/compression layers are buffering. Line-by-line reading at the client cannot force the server or intermediaries to send early.

**Question 6.** The client receives status 200 and 90/100 records, then loses the connection. Can it automatically conclude the export task succeeded?

**Answer:** No. **200** does not prove the stream finished. Errors or missing records must be detected and completion contracts (marker, count, cursor, checksum, etc.) checked before marking success.

## References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, Content-Type, Content-Encoding, and representation semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing, Content-Length, and chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): protocol-specific framing and streams.
- [MDN — Using server-sent events](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events): SSE structure and EventSource.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): body handlers such as ofString, ofInputStream, and ofLines.
- [NDJSON specification](https://github.com/ndjson/ndjson-spec): convention for newline-delimited JSON texts.

**Takeaway:** Line-by-line reading reduces memory and delivers early results **when** the server provides a format with clear line boundaries, data is flushed/transmitted promptly, the client processes each record incrementally, and retained data is bounded. Checking status, Content-Type, charset, Content-Encoding, framing, timeouts, and proper body closing are inseparable parts of a semantically correct streaming HTTP client.
