# Reading All at Once, Reading Incrementally, and Line-Oriented Streaming

## 1. The problem: one HTTP response, three ways to consume data

Suppose an e-commerce system provides an order status report at `/v1/orders/export`. One call may return only 15 orders or up to millions of orders. The client must decide **when to receive data, how much data to keep in memory, and when the first record can be processed**.

Three common perspectives:

1. **Read all** (*read all / buffered*): download the entire response body, then parse and process.
2. **Read incrementally** (*incremental / chunk-by-chunk*): receive byte buffers as they arrive, decoding/parsing progressively instead of holding the whole body.
3. **Line-oriented streaming**: an application-level protocol specifies each line is a record, such as NDJSON; the client assembles each complete **logical line** and processes it immediately.

The three approaches are not mutually exclusive. A program can **read bytes buffer by buffer** while simultaneously **processing NDJSON lines one by one**. A browser may also use HTTP streaming at the network layer while an API call to `response.json()` still **waits for the entire JSON document** before returning an object.

> **Core principle:** HTTP delivers an **ordered stream of content bytes**, whereas *how the application splits content into records* is the responsibility of the media type and API contract. Boundaries of an HTTP chunk, HTTP/2 DATA frame, TCP segment, `InputStream.read()`, or `ReadableStream.read()` are **not** record boundaries.

This lesson belongs to the **Content Transfer** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's scope is understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing caching, redirects, content negotiation, and semantically sound transport error handling.

### Learning outcomes

After this lesson, you can:

- Choose among reading all, reading bytes incrementally, and line streaming based on payload size, latency, format, memory, and complexity.
- Distinguish **HTTP message end**, **chunk/frame/buffer boundary**, and **business record end**.
- Handle UTF-8 split across two buffers, CRLF, final lines lacking a newline, and line length limits.
- Produce/consume NDJSON and distinguish NDJSON from JSON arrays, multi-line CSV, and SSE.
- Use Java `HttpClient`, `InputStream`, `BufferedReader`, JDK `HttpServer`, JavaScript `fetch`/`ReadableStream`, and `curl` to test consumption modes.
- Explain backpressure, flushing, timeouts, cancellation, truncated-stream errors, and retry safety.
- Understand the roles of `Content-Length`, chunked, HTTP/2–3 stream termination, `Content-Encoding`, caching, and redirects.

## 2. HTTP framing mechanisms differ from how applications consume bodies

An illustrative HTTP/1.1 response:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Transfer-Encoding: chunked
Cache-Control: no-store

[HTTP chunks containing NDJSON content]
```

The bracketed part is a **comment**, not a wire-valid chunked message. Real HTTP chunked requires hex sizes, CRLFs, chunk-data, and a last chunk. The purpose of `Transfer-Encoding: chunked` is to state **how the body is delimited in HTTP/1.1**, not to claim each chunk carries one order.

The content the application wants to receive might be:

```text
{"id":"O-501","status":"created"}
{"id":"O-502","status":"paid"}
{"id":"O-503","status":"pending"}
```

Suppose along the wire, the HTTP stack splits data into buffers:

```text
Buffer A: {"id":"O-501","sta
Buffer B: tus":"created"}\n{"id":"O-502",
Buffer C: "status":"paid"}\n{"id":"O-503","status":"pending"}\n
```

**Three buffers do not equal three records.** Record `O-501` is split across A/B; record `O-502` is split across B/C; buffer C also carries another record.

### Four independent boundaries

| Boundary | Who defines it? | Example termination marker | Matches a record? |
|---|---|---|---|
| HTTP message end | HTTP framing per version/method/status | CL exact N bytes; H1 last chunk; H2 END_STREAM | Not necessarily |
| Delivery chunk/frame/buffer | HTTP stack, transport, read API | H1 chunk; H2 DATA frame; `read()` returns N bytes | No |
| Text line end | Format rules / line parser | LF, CRLF per contract | Maybe, if format is line-delimited |
| Business record end | Media type and contract | One NDJSON line; SSE event separator; length-prefix | Format-dependent |

**Reading buffer by buffer** is an I/O technique. **Line-oriented streaming** is an application format/contract choice. A system can do either, both, or neither.

## 3. Option A — read the entire response before processing

In JavaScript:

```javascript
async function fetchAllProducts() {
  const response = await fetch("/v1/products?limit=50");
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  const products = await response.json(); // Reads and parses whole JSON document.
  return products;
}
```

In Java:

```java
HttpResponse<String> response = client.send(
    request, HttpResponse.BodyHandlers.ofString());
if (response.statusCode() != 200) {
    throw new IllegalStateException("HTTP " + response.statusCode());
}
String jsonDocument = response.body();
// Parse entire document using JSON library per contract.
```

The Java snippet is a **code fragment**, assuming `client` and `request` are already constructed. `BodyHandlers.ofString()` can buffer the body to create a String; if subsequently parsed into an object tree, the program retains both text and objects in memory.

### Advantages

- **Simple** logic: parse/validate only after having the whole body.
- Easy to work with a **complete nested JSON array/document**.
- Can verify a checksum, signature, or integrity **of the entire document** before deciding to commit.
- Convenient with SDKs, REST clients, and document-mode JSON parsers.

### Disadvantages

- RAM grows with body size and string/object-tree copies.
- For very large reports, risks `OutOfMemoryError`, GC pressure, or unresponsive browser tabs.
- Cannot process the first record until the body finishes and the parser returns.
- A long-lived stream response (like SSE) may **never finish** for `response.text()` to return normally.

### When should it be used?

Payloads that are **small or strictly bounded**, requiring processing a single whole JSON document, where holding data in RAM is acceptable. "Small" has no universal threshold; account for concurrent requests, copies, decoded size, and object structure.

## 4. Option B — read incrementally as a byte stream

Instead of buffering the whole body, the client consumes `byte[]` / `Uint8Array` slices:

```text
HTTP response stream:
  read #1 → 4096 bytes
  read #2 → 139 bytes
  read #3 → 8192 bytes
  ...
  end / error / cancellation
```

**Numbers are illustrative**, not sizes promised by the server or protocol. The same response may be split differently depending on OS, TLS, HTTP stack, network latency, and consumer speed.

### What improves

- Can process, write to disk, or forward data **as soon as bytes arrive**.
- Memory usage can stay nearly constant if the algorithm does not accumulate all content.
- Well suited for large file downloads, incremental hashing, line-based record parsers, multipart decoders, and proxy streaming.
- Can cancel mid-way on timeout, validation error, size limit, or user request.

### What gets harder

- A JSON token, Unicode code point, or record can be split across reads.
- Must maintain **parser state** across buffers.
- Must not process too many concurrent records if the source outpaces storage.
- Must monitor **valid EOF vs. error**, handle content coding, trailing leftover buffers, truncated bodies, and connection cleanup.

**Reading incrementally does not automatically mean faster:** if the application waits for all bytes before acting anyway, changing only how bytes are read may bring no business-latency gain.

## 5. Option C — line-oriented streaming: NDJSON/JSON Lines

**NDJSON** (*Newline Delimited JSON*) specifies each line is **one valid JSON text**, typically using LF newlines to separate records:

```text
{"id":"O-501","status":"created"}
{"id":"O-502","status":"paid"}
{"id":"O-503","status":"pending"}
```

A response may declare media type `application/x-ndjson` by system convention; this MIME type is common, yet **never assume every API called NDJSON shares the exact same charset, empty-line, and error conventions**. The contract must explicitly specify format, newline, encoding, final-record handling, size limits, and error rules.

### NDJSON differs from a JSON array

An array-shaped JSON document:

```json
[
  {"id":"O-501","status":"created"},
  {"id":"O-502","status":"paid"}
]
```

A JSON array is **one JSON document**; a whole-document parser normally must read past `]` to confirm the document is complete. NDJSON can emit and parse each object **as soon as the first line ends**, without waiting for the entire report.

| Criterion | JSON array | NDJSON |
|---|---|---|
| Top-level format | One JSON document containing an array | Multiple JSON texts, typically one record per line |
| Can parse records early? | Yes, using a more complex streaming JSON parser | Easy, once one complete line is assembled |
| Record boundary | JSON syntax parsing | Newline per contract |
| Requires closing `]` at end? | Yes for valid arrays | No; needs message end or contract end marker |
| Can a record contain newlines inside strings? | Yes, **escaped** newlines inside JSON strings | Also can use escaped `\\n`; **raw literal LF in JSON strings is invalid** |
| Suits finite / long-lived data? | Usually finite | Can stream many records or stay open long-term |

**Never call `response.json()` directly on multiple NDJSON lines as one JSON document.** Two JSON objects side by side separated by a newline do not automatically form one valid JSON value. You must parse **each line** (or use an NDJSON parser).

## 6. Latency: time-to-first-record differs from time-to-complete

Suppose the server generates 1,000 orders over 5 seconds:

```mermaid
sequenceDiagram
    participant S as Server
    participant H as HTTP stack/gateway
    participant C as Client
    S->>H: 200 headers, application/x-ndjson
    H-->>C: Headers
    S->>H: Record #1 + LF
    H-->>C: Bytes arrive
    Note over C: If streaming by line, can process #1
    S->>H: Record #2 + LF
    H-->>C: Bytes arrive
    Note over C: Continue processing #2
    S->>H: ... Record #1000 + LF
    H-->>C: Bytes arrive
    S->>H: Complete response
    H-->>C: HTTP message/stream end
    Note over C: Knows entire response succeeded per framing
```

| Metric | Read all | Read and parse by line |
|---|---|---|
| Time to headers | Similar over same link | Similar |
| Time to first processable record | Usually waits for full response | Potentially right when first line arrives |
| Time to complete | Depends on server/network/parser | Still needs end-of-stream to know everything arrived |
| RAM for body | Typically O(total body) | Potentially O(max line size + buffers) |
| Application complexity | Low | Higher: parser state, retries, partial results |

**Timings represent possible behavior**, not a promise every LF arrives immediately at the browser: compressor buffering, HTTP stacks, proxies, or the network can batch multiple lines together.

## 7. Why isn't one `read()` call one record?

Java's `InputStream.read(buffer)` returns **the number of bytes read this time**. It does not say:

- "This is a complete HTTP chunk."
- "This is one JSON object."
- "This is one line."
- "This is all data currently available at the origin."

For example, content with two lines:

```text
{"id":1}\n{"id":2}\n
```

It might arrive across buffers as:

```text
read #1: {"id":1}\n{"i
read #2: d":2}\n
```

Or:

```text
read #1: {"id":
read #2: 1}
read #3: \n{"id":2}\n
```

**Same content, different read splits.** A line-oriented parser must concatenate leftover bytes/characters and emit a record only when encountering the **logical delimiter**.

### A record can be larger than the buffer

If a line is 100 KB while the `read()` buffer is 4 KB, the parser must keep reading across iterations and hold the incomplete line. Yet **never let the line buffer grow unbounded**: enforce `maxLineBytes` or `maxLineChars` per contract and error if exceeded.

### One buffer can contain many records

If `read()` returns 16 KB holding 200 short NDJSON lines, the parser can emit 200 records in that single read. Never drop lines appearing after the first newline.

## 8. UTF-8 split across two buffers: a very common bug

Vietnamese characters or emojis have multiple UTF-8 bytes. For example, `ổ` takes **3 UTF-8 bytes**, and emoji `😊` takes **4 UTF-8 bytes**. An HTTP buffer can end right in the middle of a character's bytes.

If JavaScript does:

```javascript
// Wrong when a UTF-8 code point is split across two buffers:
const textPart = new TextDecoder("utf-8").decode(uint8Array);
```

each independent decode can replace incomplete trailing/leading bytes with replacement characters. **Right** is preserving decoder state across buffers:

```javascript
const decoder = new TextDecoder("utf-8", { fatal: true });
let text = "";
for (const bytes of byteBuffers) {
  text += decoder.decode(bytes, { stream: true });
}
text += decoder.decode(); // Flush decoder at end-of-stream.
```

`byteBuffers` is an illustrative data variable assumed available. This is a **decoder pattern**; it does not yet handle newlines, memory bounds, or HTTP errors.

### UTF-16 strings also do not equal UTF-8 byte length

Do not derive `Content-Length` or line byte limits from `String.length()` in Java or `string.length` in JavaScript. JavaScript/Java generally count UTF-16 code units, not UTF-8 bytes.

**A byte-oriented line parser** can scan for LF byte `0x0A` first and then decode the complete line using a strict UTF-8 decoder; this makes byte limits easy and avoids splitting code points across buffers. In NDJSON, the line-separating LF is an unambiguous single ASCII byte in UTF-8.

## 9. Do lines end with LF, CRLF, or EOF?

A streaming API must specify a delimiter convention:

| Form | Bytes | Handling |
|---|---|---|
| LF | `\\n` / byte 0x0A | Commonly used with NDJSON |
| CRLF | `\\r\\n` / bytes 0x0D 0x0A | May be supported by line readers if contract permits |
| Empty line | LF right after LF, or consecutive CRLF | Skip/error/heartbeat per format; **do not guess** |
| Final line lacking newline | EOF after a JSON text | Accept only if contract permits; must verify HTTP completeness |
| Leading UTF-8 BOM | Bytes EF BB BF | Contract must define; never assume every parser allows it |

In many NDJSON APIs, **LF** is the record separator; CRLF may be accepted by parsers yet should be explicit. Empty lines may be ignored or treated as errors depending on protocol. **Never reuse an NDJSON parser for SSE**, because SSE uses multiple lines to form **one event** and uses a **blank line** as the event separator.

### EOF is not a second newline

If an HTTP stream ends validly right after a JSON text with no trailing LF, there are two design choices:

1. **Accept** the final record at EOF if the contract permits and the JSON parser confirms valid syntax.
2. **Reject** because every record requires LF and missing a final LF means an incomplete stream per contract.

No single answer applies to all line-delimited formats. **Separate "HTTP framing complete" from "record contract complete."**

## 10. Does line-oriented streaming fit CSV, SSE, and JSON arrays?

### NDJSON / JSON Lines

Each line holds one JSON value. When the writer puts one object per line, the client gets one record per line after parsing. JSON strings containing logical newlines must escape them as `\\n`, never raw literal LF.

### CSV

**A physical line is not always a CSV record.** CSV supports quoted fields containing newlines; a record can span multiple physical lines:

```text
id,description
1,"First line
second line"
2,"One line"
```

A proper CSV parser must track quote/escape state rather than calling `BufferedReader.readLine()` and treating each line as a complete CSV record.

### SSE — Server-Sent Events

`text/event-stream` uses the format:

```text
event: order.updated
id: 102
data: {"id":"O-501","status":"paid"}

: heartbeat

event: order.updated
data: {"id":"O-502","status":"shipped"}

```

In SSE, a single **event** can have multiple `data:`, `id:`, `event:`, and `retry:` lines; a **blank line** terminates the event block. Lines starting with `:` are usually comments/heartbeats. Browser `EventSource` provides an SSE parser and reconnection logic, unlike custom NDJSON clients.

### JSON array document

A JSON array can be parsed incrementally using a **streaming JSON parser** aware of JSON state/grammar, yet cannot be split solely by newlines. JSON allows whitespace/newlines in many places, nested objects, and commas.

**Pick the parser per media type/contract**, not out of a habit of "reading line by line" for every text format.

## 11. Comparing architectural decisions

| Requirement | Read all | Incremental bytes | NDJSON line streaming |
|---|---|---|---|
| API returning small JSON | **Prefer simplicity** | Possible yet needless complexity | No need to change format |
| Large PDF/video file | Wastes RAM if buffered whole | **Very suitable** to write to file | Unsuitable |
| Report with many JSON records | Can consume huge RAM | Foundation for incremental parser | **Suitable** if API supports NDJSON |
| UI updating as results arrive | Waits for whole response | Needs extra record parser | Can update line by line |
| Long-lived SSE | Unsuited to waiting for all | Can build SSE parser | SSE differs from NDJSON; use dedicated parser |
| Whole-file hash/digest | Can hash after download | Hash incrementally as bytes arrive | Not tied to lines |
| Nested JSON object/array | Convenient | Needs streaming JSON parser | Cannot turn into NDJSON if contract is JSON document |
| Need integrity check before commit | Convenient | Spool/hash then commit at end | Needs staged results/rollback or summary marker |
| Want bounded RAM | Harder | **Good if buffers bounded** | **Good if max line bounded** |

**Make choices at two independent layers:** how bytes are fetched (**buffer all** vs. **incremental**) and how representations are parsed (**JSON document**, **NDJSON**, **CSV**, **SSE**, **multipart**...). You do not need to convert an endpoint to NDJSON just to stream-download a large file.

## 12. HTTP/1.1: how do Content-Length, chunked, and close-delimited affect this?

HTTP framing determines **message boundaries**, not whether the application must buffer or stream:

| HTTP/1.1 response | When does the message end? | Can it be read incrementally? |
|---|---|---|
| Valid `Content-Length: N` | Read exact N content bytes | **Yes**, e.g., reading 4 KB at a time |
| `Transfer-Encoding: chunked` | Zero-sized last chunk and trailer termination | **Yes**, HTTP library dechunks on receive |
| Close-delimited response | Connection closes | **Yes**, yet hard to detect truncated business body without independent verification |
| HEAD, `1xx`, `204`, `304` | Ends at headers | **No body** to stream |
| `205` | Generates no content, zero length per rules | No business content to stream |
| H1 `2xx` to CONNECT | Switches to tunnel after headers | Subsequent bytes are not an ordinary HTTP response body |

### Chunked is not required for streaming

**Wrong:** "For a client to stream, the response must use `Transfer-Encoding: chunked`."

**Right:** if the server knows the exact total byte count, it can still emit bytes incrementally in a `Content-Length` response; the client still reads across multiple `read()` calls. H1 chunked is an option when total body length is unknown upfront.

### Chunked wire vs. NDJSON lines example

Suppose there are two lines:

```text
{"id":1}\n{"id":2}\n
```

The server can pack the content into one chunk, two chunks, or three chunks depending on the HTTP stack. **Having two records does not mean two HTTP chunks must be produced.**

### In HTTP/2/3

H2/H3 do not use H1 chunked. DATA frames and stream end handle framing; streaming applications still work normally, and one DATA frame does not equal one NDJSON line.

## 13. HTTP/2 and HTTP/3: streaming does not depend on chunked

In HTTP/2, each request/response uses its own **stream** exchanging HEADERS/DATA frames. In HTTP/3, HTTP messages travel on a **QUIC request stream**. An HTTP response can send DATA incrementally and then signal a valid stream end.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS :method=GET, :path=/v1/orders/export, END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/x-ndjson
    S-->>C: DATA: bytes part 1
    Note over C: May not yet have a full NDJSON line
    S-->>C: DATA: bytes part 2
    Note over C: Line completed, process record
    S-->>C: DATA: final bytes + END_STREAM
    Note over C: HTTP stream ended validly
```

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Typical body-end signal | CL/chunked/close per rules | Stream end/`END_STREAM` | Valid QUIC stream end |
| Has `Transfer-Encoding: chunked`? | Yes when applicable | **No** | **No** |
| Client incremental reads? | Yes | Yes | Yes |
| Supports multiplexing requests on one connection? | Not in H2/H3 style | Yes | Yes |
| Has `Content-Encoding: gzip/br`? | Yes | Yes | Yes |
| Can receive half an NDJSON line in one buffer? | Yes | Yes | Yes |

**Do not confuse DATA frames with NDJSON lines.** H2/H3 stream framing tells the HTTP stack which bytes belong to the response; the application parser still reassembles bytes by content delimiters. A gateway translating HTTP/2 to H1 can **reframe** to chunked, yet must never keep `Transfer-Encoding: chunked` in H2/H3 messages.

### Head-of-line blocking and applications

HTTP/2 multiplexes streams over a single TCP connection; streams can still experience delays upon TCP packet loss. HTTP/3 uses QUIC, reducing inter-stream head-of-line blocking at the transport layer. **Neither turns a DATA frame into a record nor removes the need for backpressure, limits, or timeouts in application parsers.**

## 14. Java HttpClient: reading all with `BodyHandlers.ofString()`

This is a standalone Java 11+ program calling an endpoint that returns a small JSON array:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ReadAllJsonDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8100/json"))
            .timeout(Duration.ofSeconds(15))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "HTTP " + response.statusCode());
        }
        System.out.println("Body characters: " + response.body().length());
        System.out.println(response.body());
        // Parse full JSON document per schema using JSON library when needed.
    }
}
```

**Things to understand:**

- `send(...)` with `ofString()` returns only after the body handler finishes processing the body.
- `response.body().length()` counts **UTF-16 code units**, not HTTP content bytes.
- `ofString()` does not parse JSON into business objects; it returns a `String`.
- For huge or unbounded bodies, whole-body handlers can exhaust RAM or **never complete**.

For small JSON documents, this approach is usually **simple and suitable**. For millions of records, consider streaming or a paginated API.

## 15. Java HttpClient: reading bytes incrementally via `ofInputStream()`

An API downloading a large file does not need to keep the entire body in RAM. Java 11+ can use `BodyHandlers.ofInputStream()` to read the response stream and write to a file:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

public class StreamDownloadDemo {
    private static final long MAX_BYTES = 100L * 1024 * 1024;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8100/file"))
            .timeout(Duration.ofSeconds(30))
            .GET().build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());
        if (response.statusCode() != 200) {
            try (InputStream ignored = response.body()) {
                // Close error stream to release resources.
            }
            throw new IllegalStateException(
                "HTTP " + response.statusCode());
        }

        Path output = Path.of("download.part"); // Temporary practice file.
        long received = 0;
        try (InputStream body = response.body();
             OutputStream out = Files.newOutputStream(output)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = body.read(buffer)) != -1) {
                received += count;
                if (received > MAX_BYTES) {
                    throw new IllegalStateException("File too large");
                }
                out.write(buffer, 0, count);
            }
        }
        System.out.println("Received bytes: " + received);
        // Only rename .part to final file after verifying
        // checksum/length/version per contract.
    }
}
```

### Strengths and limitations

- The stream uses a **fixed buffer** of 8 KiB; the body never has to sit wholly in RAM.
- `read(buffer)` may return **fewer than 8192 bytes**; handle `count` properly.
- `count == -1` marks end of the stream exposed by the HTTP stack; distinguish valid completion from exceptions.
- I/O errors or exceeded limits mean the program **must not treat the file as complete**. Handle `.part` cleanup per policy.
- If the HTTP client automatically decoded content coding, the written byte count may be **decoded**; never compare it directly against an encoded `Content-Length` without knowing which layer the API delivers.

**Production note:** upon failure, delete or quarantine temporary files per policy rather than publishing partial files as complete; enforce upper bounds, timeouts, MIME/checksum/ETag checks, and path-traversal protection when taking filenames from headers. The demo does not handle all of that automatically.

## 16. Java: reading NDJSON with `BufferedReader.readLine()`

For **UTF-8 NDJSON** streams, Java can pair `ofInputStream()` with `InputStreamReader`:

```java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class NdjsonLinesDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8100/ndjson"))
            .timeout(Duration.ofSeconds(20))
            .header("Accept", "application/x-ndjson")
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IllegalStateException(
                    "HTTP " + response.statusCode());
            }
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(
                        body, StandardCharsets.UTF_8))) {
                String line;
                long recordCount = 0;
                while ((line = reader.readLine()) != null) {
                    if (line.isEmpty()) continue; // Only if contract allows.
                    recordCount++;
                    System.out.println("Record " + recordCount + ": " + line);
                    // Parse each line with JSON library and validate schema.
                }
            }
        }
    }
}
```

### What does `readLine()` help with and not help with?

**It helps with**:

- Reassembling characters across buffers decoded by `InputStreamReader`.
- Reading a text line delimited by LF, CR, or CRLF per `BufferedReader` rules.
- Avoiding manual byte buffering across `read()` calls in small examples.

**It does not help with**:

- Capping bytes/characters of **an extremely long line** before allocating a String.
- Enforcing strict encoding failure policies if you need a UTF-8 decoder configured with `REPORT`.
- Verifying whether an NDJSON line is valid JSON or schema-compliant.
- Knowing whether the stream closed prematurely **yet close-delimited framing completed**, or business records are missing.
- Guaranteeing one physical CSV line equals one CSV record.

Thus this example **fits trusted sources or already-bounded payloads**. For untrusted input, use a byte-level bounded parser, total body caps, timeouts, and error policies.

## 17. Java: byte-bounded NDJSON parser with strict UTF-8 decoding

The snippet below is a **self-contained streaming parser sample** for UTF-8 NDJSON content, taking an `InputStream` already stripped of transfer framing by the HTTP stack. It does not parse JSON schemas itself; it emits **each line** to a callback.

### Parser contract

- Delimiter byte is LF `0x0A`; if CR immediately precedes LF, strip one CR to support CRLF.
- Skips empty lines by **illustrative convention** (can be changed to error).
- Accepts a final line without LF if the underlying HTTP stream **ends cleanly**.
- Caps total content at **20 MiB** and per-line length at **64 KiB**, measured in bytes.
- Uses a UTF-8 decoder configured to **report** malformed bytes.
- Never assumes HTTP chunks/buffers carry record meaning.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.function.Consumer;

public class BoundedNdjsonReader {
    private static final long MAX_TOTAL_BYTES = 20L * 1024 * 1024;
    private static final int MAX_LINE_BYTES = 64 * 1024;

    public static long readLines(InputStream in, Consumer<String> onLine)
            throws IOException {
        byte[] buffer = new byte[4096];
        ByteArrayOutputStream line = new ByteArrayOutputStream(256);
        long totalBytes = 0;
        long records = 0;

        int n;
        while ((n = in.read(buffer)) != -1) {
            totalBytes += n;
            if (totalBytes > MAX_TOTAL_BYTES) {
                throw new IOException("NDJSON body too large");
            }
            for (int i = 0; i < n; i++) {
                int b = buffer[i] & 0xff;
                if (b == 0x0A) { // LF
                    String text = decodeLine(line.toByteArray());
                    line.reset();
                    if (!text.isEmpty()) {
                        onLine.accept(text);
                        records++;
                    }
                } else {
                    if (line.size() >= MAX_LINE_BYTES) {
                        throw new IOException("NDJSON line too long");
                    }
                    line.write(b);
                }
            }
        }

        // If contract accepts final JSON without trailing LF:
        if (line.size() > 0) {
            String last = decodeLine(line.toByteArray());
            if (!last.isEmpty()) {
                onLine.accept(last);
                records++;
            }
        }
        return records;
    }

    private static String decodeLine(byte[] raw) throws IOException {
        int len = raw.length;
        if (len > 0 && raw[len - 1] == 0x0D) {
            len--; // CR before LF or EOF.
        }
        try {
            return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(raw, 0, len))
                .toString();
        } catch (CharacterCodingException error) {
            throw new IOException("Invalid UTF-8 NDJSON line", error);
        }
    }
}
```

Usage with Java HttpClient:

```java
HttpResponse<InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException("HTTP " + response.statusCode());
    }
    long records = BoundedNdjsonReader.readLines(body, line -> {
        // JSON library: parse and validate exactly one JSON text.
        System.out.println(line);
    });
    System.out.println("Records: " + records);
}
```

This is a **usage fragment** assuming `client` and `request` are already initialized. `Consumer.accept` may throw unchecked exceptions; applications must treat record-processing errors as operation failures and **stop/close the stream properly**. In production, increment the counter only after the record is **confirmed successfully processed** per design.

### Why is this safer than unbounded `readLine()`?

An abnormally long line is rejected when it hits the byte limit, **before** the program allocates a giant String. The parser does not decode individual buffers separately, so a UTF-8 character split across buffers is never corrupted. It separates **logical lines** from byte read chunks.

**Remaining limitations:** the example does not parse JSON, has no checksum/end marker, does not check expected record count, does not resume/retry, does not directly enforce time limits, and does not decode `Content-Encoding`. Integrate with full HTTP client controls and application contracts.

## 18. Java HttpClient `BodyHandlers.ofLines()` and other stream forms

Java HttpClient provides a dedicated handler for obtaining a **stream of text lines**:

```java
HttpResponse<java.util.stream.Stream<String>> response =
    client.send(request, HttpResponse.BodyHandlers.ofLines());

try (java.util.stream.Stream<String> lines = response.body()) {
    if (response.statusCode() != 200) {
        throw new IllegalStateException(
            "HTTP " + response.statusCode());
    }
    lines.forEach(line -> {
        // Line-oriented logic; JSON/schema parser if NDJSON.
        System.out.println(line);
    });
}
```

**This is a code fragment** using pre-created `client`/`request` variables. The line handler can be convenient for text data, yet **does not turn lines into NDJSON objects or manage business backpressure for the app**. When you need per-line byte caps before allocation, specialized charset decoder error handling, or binary data, pick `ofInputStream()` with a custom parser.

### `BodyHandlers.ofPublisher()`

Another option is receiving the body as `Flow.Publisher<List<ByteBuffer>>` to consume with **Reactive Streams-style demand**. This suits certain reactive pipelines or integration frameworks, though it is more complex:

- Subscribers must request item counts and follow `onNext/onError/onComplete` contract rules.
- Each `ByteBuffer` is **not a record**.
- Cancellation and publisher/subscriber lifecycles must be explicit.
- Requires bounding in-flight records and a downstream delivery strategy.

Not every app needs a publisher: `ofInputStream()` with a sequential read loop is often enough to avoid buffering the whole body.

## 19. Java HttpServer: serving JSON, NDJSON, and SSE on localhost

For practice, create a JDK HTTP server listening on **loopback** `127.0.0.1:8100` with four routes: `/json` returns a short JSON array, `/file` returns simulated file bytes, `/ndjson` streams NDJSON lines, and `/events` sends SSE.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class StreamingDemoServer {
    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8100), 0);
        server.createContext("/json", StreamingDemoServer::json);
        server.createContext("/ndjson", StreamingDemoServer::ndjson);
        server.createContext("/events", StreamingDemoServer::events);
        server.createContext("/file", StreamingDemoServer::file);
        server.start();
        System.out.println("Server: http://127.0.0.1:8100");
    }

    private static boolean allowGet(HttpExchange ex)
            throws IOException {
        if ("GET".equals(ex.getRequestMethod())) return true;
        ex.getResponseHeaders().set("Allow", "GET");
        ex.sendResponseHeaders(405, -1);
        ex.close();
        return false;
    }

    private static void json(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        byte[] data = ("[{\"id\":\"O-501\",\"status\":\"created\"}," +
                       "{\"id\":\"O-502\",\"status\":\"paid\"}]")
            .getBytes(StandardCharsets.UTF_8);
        try {
            ex.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            ex.sendResponseHeaders(200, data.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(data);
            }
        } finally {
            ex.close();
        }
    }

    private static void file(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        // Dummy content to test incremental download, not a real file.
        byte[] bytes = new byte[16 * 1024];
        for (int i = 0; i < bytes.length; i++) {
            bytes[i] = (byte) (i % 251);
        }
        try {
            ex.getResponseHeaders().set(
                "Content-Type", "application/octet-stream");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            ex.sendResponseHeaders(200, bytes.length);
            try (OutputStream out = ex.getResponseBody()) {
                out.write(bytes);
            }
        } finally {
            ex.close();
        }
    }

    private static void ndjson(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        String all =
            "{\"id\":\"O-501\",\"note\":\"Cảm ơn\"}\n" +
            "{\"id\":\"O-502\",\"status\":\"paid\"}\n" +
            "{\"id\":\"O-503\",\"status\":\"shipped\"}\n";
        byte[] bytes = all.getBytes(StandardCharsets.UTF_8);
        int split = ("{\"id\":\"O-501\",\"note\":\"C")
            .getBytes(StandardCharsets.UTF_8).length + 1;

        try {
            ex.getResponseHeaders().set(
                "Content-Type", "application/x-ndjson; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            // JDK HttpServer: 0 = H1 chunked; total length unknown.
            ex.sendResponseHeaders(200, 0);
            try (OutputStream out = ex.getResponseBody()) {
                // Intentionally split inside the UTF-8 bytes of 'ả'.
                out.write(bytes, 0, split);
                out.flush();
                sleepBriefly();
                out.write(bytes, split, bytes.length - split);
                out.flush();
            }
        } finally {
            ex.close();
        }
    }

    private static void events(HttpExchange ex) throws IOException {
        if (!allowGet(ex)) return;
        try {
            ex.getResponseHeaders().set(
                "Content-Type", "text/event-stream; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");
            ex.sendResponseHeaders(200, 0);
            try (OutputStream out = ex.getResponseBody()) {
                String first = "id: 101\n" +
                    "event: order.updated\n" +
                    "data: {\"id\":\"O-501\",\"status\":\"paid\"}\n\n";
                String second = ": heartbeat\n\n" +
                    "id: 102\n" +
                    "event: order.updated\n" +
                    "data: {\"id\":\"O-502\",\"status\":\"shipped\"}\n\n";
                out.write(first.getBytes(StandardCharsets.UTF_8));
                out.flush();
                sleepBriefly();
                out.write(second.getBytes(StandardCharsets.UTF_8));
                out.flush();
            }
        } finally {
            ex.close();
        }
    }

    private static void sleepBriefly() throws IOException {
        try {
            Thread.sleep(250);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IOException("Demo interrupted", e);
        }
    }
}
```

### Three things to notice

1. `/json` has a **JSON document** body and fixed CL, convenient for `response.json()`.
2. `/ndjson` sends content across two `write()` calls, **deliberately splitting between the bytes of `ả`**. The client must reassemble/decode UTF-8 properly and then parse **three NDJSON lines**.
3. `/events` sends **two SSE events** with a heartbeat comment, **not** three NDJSON records. Browser `EventSource` is the right choice when the application needs SSE.

**Never infer from two `out.write()` calls that the HTTP stack will emit exact two HTTP chunks or the client will see two corresponding reads.** Chunk/frame boundaries, buffering, and flushing depend on implementation.

### Limitations of the test server

The server uses dummy data and binds only to loopback, lacking TLS, authentication, concurrency strategy, quotas, or graceful shutdown. `Thread.sleep()` merely illustrates a time gap; never block server threads long-term in multi-client systems. Production SSE usually requires long-lived streams, keep-alives, reconnects, authorization, and connection limits.

## 20. Running the Java server and observing with curl

Save as `StreamingDemoServer.java` in your separate learning environment:

```bash
javac --add-modules jdk.httpserver StreamingDemoServer.java
java --add-modules jdk.httpserver StreamingDemoServer
```

In another terminal:

```bash
# Single complete JSON document:
curl --http1.1 -i http://127.0.0.1:8100/json

# NDJSON: -N / --no-buffer prevents curl from buffering stdout:
curl --http1.1 -N -i http://127.0.0.1:8100/ndjson

# SSE: receive event lines and heartbeat:
curl --http1.1 -N -i http://127.0.0.1:8100/events

# Inspect headers and connection:
curl --http1.1 -v -N http://127.0.0.1:8100/ndjson
```

PowerShell 5.1 may alias `curl` to `Invoke-WebRequest`. To run the installed curl binary:

```powershell
curl.exe --http1.1 -N -i http://127.0.0.1:8100/ndjson
curl.exe --http1.1 -N -i http://127.0.0.1:8100/events
```

**`curl -N` does not force the server, proxy, or network to flush each record immediately.** It mainly disables **curl's own output** buffering. In real apps, inspect server flushing, content coding, reverse proxy buffering, and network behavior.

### Why not compare line counts with chunk counts?

`curl` usually removes H1 chunking before displaying content. If you use `--raw` to see chunk framing in a test environment, remember those are **HTTP transfer coding bytes**, not parsed JSON/NDJSON. Avoid printing raw binary/gzip to the terminal and never include credentials in public `-v` traces.

## 21. Browser Fetch: processing NDJSON line by line via `ReadableStream`

In modern browsers, `fetch()` allows reading the response body from `response.body.getReader()`. The example below **incrementally decodes UTF-8 text** and parses only when a full NDJSON line arrives:

```javascript
async function consumeNdjson(url, onRecord, signal) {
  const response = await fetch(url, {
    headers: { Accept: "application/x-ndjson" },
    signal
  });
  if (response.status !== 200) {
    throw new Error("Unexpected HTTP " + response.status);
  }
  if (!response.body) {
    throw new Error("Streaming body unavailable");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const MAX_PENDING_CHARS = 64 * 1024;
  const MAX_TOTAL_BYTES = 20 * 1024 * 1024;
  let pending = "";
  let receivedBytes = 0;
  let records = 0;

  async function emit(rawLine) {
    const line = rawLine.endsWith("\r")
      ? rawLine.slice(0, -1) : rawLine;
    if (line.length > MAX_PENDING_CHARS) {
      throw new Error("NDJSON line too long");
    }
    if (line === "") return; // Only if contract allows empty lines.
    const record = JSON.parse(line);
    await onRecord(record);  // Wait for downstream processing: backpressure.
    records++;
  }

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      receivedBytes += value.byteLength;
      if (receivedBytes > MAX_TOTAL_BYTES) {
        throw new Error("Stream too large");
      }

      // Preserve decoder state if UTF-8 code point is split across buffers.
      pending += decoder.decode(value, { stream: true });
      let newline;
      while ((newline = pending.indexOf("\n")) !== -1) {
        const line = pending.slice(0, newline);
        pending = pending.slice(newline + 1);
        await emit(line);
      }
      if (pending.length > MAX_PENDING_CHARS + 1) {
        throw new Error("Partial NDJSON line too long");
      }
    }

    pending += decoder.decode(); // Flush UTF-8 decoder.
    if (pending !== "") {
      await emit(pending); // Example contract accepts EOF without LF.
    }
    return records;
  } catch (error) {
    try {
      await reader.cancel(error);
    } catch {
      // Preserve original stream/parse error.
    }
    throw error;
  } finally {
    reader.releaseLock();
  }
}

// Example call inside an event handler / async context:
const controller = new AbortController();
consumeNdjson("/ndjson", async record => {
  console.log("Record:", record.id);
}, controller.signal).catch(console.error);

// When user cancels, call controller.abort() in an event handler.
```

### What does this get right?

1. **Does not parse each `Uint8Array` as JSON**: keeps `pending` across reads.
2. **Does not decode each buffer independently**: `TextDecoder(..., {stream:true})` retains incomplete UTF-8 bytes.
3. **Does not drop lines in the same buffer**: the `while` loop processes every LF received.
4. **Supports CRLF**: trims one trailing CR when present.
5. **Enforces limits**: total bytes and line length, preventing an oversized record from growing RAM indefinitely.
6. **Applies application-level backpressure**: `await onRecord(record)` makes the parser wait for downstream before calling `reader.read()` again.
7. **Handles cancellation/cleanup**: `AbortController`, `reader.cancel()` on error, and `releaseLock()`.

### Limitations to understand clearly

- `MAX_TOTAL_BYTES` counts bytes **delivered by the Fetch stream to JavaScript**; the browser may already have decoded `Content-Encoding`. It does **not necessarily equal gzip/br bytes on the network**.
- `MAX_PENDING_CHARS` caps **UTF-16 code units**, not UTF-8 bytes. For exact byte-length per-line policies, implement a bounded byte parser or use `TextEncoder` with appropriate limits.
- The parser only validates JSON syntax per line; production needs **schema validation, business status, total record checks, and retry/cancel policies**.
- If callback `onRecord` has non-idempotent side effects, design duplicate handling; `await` does not guarantee "exactly once."
- A `200` response may end early under H1 close-delimited where the HTTP layer cannot detect missing records; verify independently at the business layer.

### Warning on `AbortController`

Upon cancellation, reads may reject with an abort error; that is an **intentional cancellation** state, not automatically HTTP `500`. If the user canceled, avoid persisting or accumulating records as if the stream were complete.

## 22. Browser SSE: use `EventSource` instead of splitting newlines manually

If the API actually uses SSE, the browser has an appropriate built-in parser:

```javascript
const source = new EventSource("/events");

source.addEventListener("order.updated", event => {
  const order = JSON.parse(event.data);
  console.log("Order event:", order.id, order.status);
});

source.onerror = () => {
  console.warn("SSE disconnected; browser may reconnect");
};

// When leaving the page or no longer tracking:
// source.close();
```

### How does SSE differ from NDJSON?

| Criterion | NDJSON | SSE |
|---|---|---|
| Common media type | `application/x-ndjson` | `text/event-stream` |
| Record/event unit | One JSON text / line | A group of fields ending with a blank line |
| Multi-line data in one event? | Literal JSON newlines must be escaped | Can have multiple `data:` lines |
| Built-in browser API | Can use `fetch()` with NDJSON parser | `EventSource` |
| Automatic reconnect | Application designs itself | EventSource has built-in reconnect |
| Resume token | Custom contract (cursor/ID) | Has `id` field and `Last-Event-ID` per SSE rules |
| Response termination | HTTP end per framing | HTTP end may trigger reconnect depending on client |

**SSE is still HTTP response content**, not WebSocket. Its data is text; an SSE event can hold a JSON string for the handler to parse. EventSource typically uses GET; sending custom authorization headers is less convenient than `fetch` and requires suitable authentication/CORS design.

### Demo server closes after two events

The JDK server example in section 19 intentionally closes `/events` after two events. **EventSource may automatically reconnect** if the page keeps listening; that is SSE client behavior, not the server sending forever. In the demo, call `source.close()` once you have observed enough data to prevent repeated requests.

## 23. Backpressure: when downstream is slower than upstream

A stream does not save RAM if the application keeps receiving and queuing data endlessly. **Backpressure** is the mechanism that causes upstream to **slow down** or pause sending more data when downstream cannot keep up.

```mermaid
flowchart LR
    A["HTTP server emits records"] --> B["Network / HTTP stack"]
    B --> C["Client NDJSON parser"]
    C --> D["Validate record"]
    D --> E["Database / UI"]
    E -. "Slow / queue full" .-> D
    D -. "Wait before next record" .-> C
    C -. "Reduce demand/read rate" .-> B
```

### Example

The server emits 10,000 records/second, while the database can only write 1,000 records/second. If the parser reads every record and pushes it into an **unbounded queue**, the queue grows by ~9,000 records/second and can eventually exhaust RAM.

Strategies:

- **Synchronous/await downstream**: process and acknowledge each record before reading the next.
- **Bounded queue**: cap queued records; block/throttle when full.
- **Reactive demand**: subscriber requests more items per processing capacity.
- **Bounded batches**: write 100–500 records/batch per benchmarks, rather than accumulating the entire report.
- **Rate limits and circuit breakers** at the source or gateway when downstream overloads.

**Note:** `await onRecord(...)` provides backpressure **at the JS application layer**; whether it propagates to TCP receive windows, H2/H3 flow control, or the upstream server still depends on browser, HTTP stack, and hop buffering. Never promise that one record makes the server immediately wait for exact one record.

### Do not treat `flush()` as a "delivery guarantee"

A server calling `OutputStream.flush()` may push data out of its managed buffer, yet **does not guarantee** the client received, parsed, or committed the record. Recording business completion requires ACKs/cursors/transactions per contract if needed.

## 24. Streaming and gzip/br compression: does content arrive faster or slower?

A response can use both content compression and streaming:

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson
Content-Encoding: gzip
Transfer-Encoding: chunked

[HTTP chunks containing gzip stream bytes]
```

This is a **diagram**, not a raw chunked message. Receiver processing order:

```mermaid
flowchart LR
    A["H1 chunked gzip bytes"] --> B["HTTP dechunk"]
    B --> C["Gzip content decoder"]
    C --> D["Stateful UTF-8 decoder"]
    D --> E["Line splitter"]
    E --> F["NDJSON JSON/schema parser"]
```

Compression can reduce bandwidth yet **increase buffering and time to first record**:

- The compressor may hold bytes to compress efficiently.
- The decompressor may need additional encoded bytes before producing text output.
- Proxies/CDNs may buffer to switch codings or compute Content-Length.
- An HTTP chunk can contain a **fragment of a gzip stream** that cannot decompress on its own.

For real-time SSE or NDJSON, benchmark **time to first record**, not just total encoded bytes. Sometimes disabling compression or choosing a lower quality / aggressive flush policy works better.

### Decompression safety

Cap **compressed bytes, decoded bytes, expansion ratio, CPU time, and memory**. A small gzip body can expand to GBs, and a very long NDJSON line after decompression still requires its own limit.

## 25. Caching, ETag, and content negotiation when streaming

Streaming does not disable HTTP caching semantics, though **long-lived or personalized responses** usually need explicit policies.

### Private report

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: no-store
Transfer-Encoding: chunked

[private data, line-delimited per contract]
```

Illustrative diagram only. `Cache-Control: no-store` instructs caches not to store per HTTP semantics. If content is for a single user, **authentication and authorization** are still needed; no-store does not replace access control.

### Cacheable representations

A static resource or report snapshot can use `ETag`, `Last-Modified`, `Cache-Control`, and appropriate validators. Caches must verify **the complete response was received** per framing/truncation rules, never storing a broken stream as a complete resource.

### Content negotiation

`Accept: application/json` or `Accept: application/x-ndjson` can cause the server to select **different formats** for the same URI if supported by the API. When selection depends on `Accept`, caches must respect `Vary: Accept` per rules. `Accept-Encoding: gzip, br` negotiates **content coding**, not NDJSON records vs. JSON arrays.

| Field | Purpose | Does not mean |
|---|---|---|
| `Content-Type` | Media type: JSON/NDJSON/SSE/... | How many lines will arrive |
| `Accept` | Which media type client wants | Client wants gzip/chunked |
| `Content-Encoding` | gzip/br applied to representation | One gzip block equals one record |
| `Accept-Encoding` | Content codings client accepts | Automatically sending compressed request body |
| `Transfer-Encoding` | H1 framing, e.g., chunked | Media type is NDJSON |
| `ETag` | Representation validator | Guarantees records committed |
| `Cache-Control` | Caching policy | Controls line boundaries |

## 26. Redirects, HEAD, 204, 304: not every request has a stream to read

**Read method and status before starting a line parser.**

| Case | Body content | Handling |
|---|---|---|
| `GET 200` with NDJSON | May exist | Start NDJSON parser after checking media type |
| `HEAD 200` | **None** | Read headers; do not wait for NDJSON lines |
| `204 No Content` | **None** | Success yet do not parse body |
| `205 Reset Content` | Generates no content | Zero-length per rules |
| `304 Not Modified` | **None** | Use cached representation when valid |
| `1xx Informational` | **None** | Provisional response; final response follows |
| Traditional H1 `2xx CONNECT` | No ordinary HTTP response body | Subsequent bytes are tunnel |
| `307 Temporary Redirect` | May have explanatory body | If following redirect, create new request per semantics |
| `401/403/429/500` | Depends on method/status; often has error body | Never feed JSON error into NDJSON stream as a normal record |

**A redirect is a separate response.** A client auto-following redirects may only expose the final response; with streaming carrying credentials or non-replayable request bodies, check redirect and origin policies. `307/308` preserve method/body per semantics; `303` typically leads to GET for another resource. `304` is **not a redirect**.

### HEAD metadata is not 1 NDJSON line

A HEAD response can send `Content-Length` describing a hypothetical GET. **Never read that many bytes as a HEAD body**. On `304`, CL if present also describes a hypothetical `200` content length, not a `304` body.

### Check media type before streaming

Never assume from URL `/export` that the body is definitely NDJSON. If the server returns a `text/html` error page or `application/problem+json` error payload, the NDJSON line parser must refuse it or route to a different error contract.

## 27. Truncated streams, partial results, and verifying business completion

Suppose the server intends to send **1,000 records**. The client processed 600 lines and then the connection fails.

| Framing / scenario | What does the HTTP layer know? | What does the application know? |
|---|---|---|
| CL=100,000, EOF after 60,000 bytes | **Incomplete body** | Has 600 records, **incomplete** |
| H1 chunked, disconnect before last chunk | **Incomplete message** | Received records are only partial |
| HTTP/2 stream reset before END_STREAM | **Stream error** | Stream completion not confirmed |
| H1 close-delimited, server closes after record 600 | May finish per framing | **Does not know 400 records are missing** without extra contract |
| NDJSON HTTP-complete yet last JSON line invalid | HTTP may have completed | Content/record parser reports error |

### Side-effect concerns

If each line immediately **creates/writes an order** in the database upon arrival, failing after 600 lines leaves **partial state**. Design the import/transaction flow accordingly:

- **Staging**: write to a staging table/transactional batch and publish only after stream completion and full checks pass.
- **Idempotent upsert**: records carry unique IDs so retries can repeat without creating duplicates.
- **Cursor/checkpoint**: record committed position to resume from a valid point.
- **End marker**: sender emits a summary record with count/checksum/version and client verifies it.
- **Compensation**: if a long transaction is impractical, provide rollback or mark import incomplete.

NDJSON contract example with a footer:

```text
{"type":"record","id":"O-501","status":"paid"}
{"type":"record","id":"O-502","status":"shipped"}
{"type":"end","count":2}
```

Here the end marker is **an application convention**, not the HTTP last chunk. If the stream ends missing `{"type":"end","count":2}`, the client can recognize the **business protocol is incomplete** even if HTTP close-delimited only saw EOF.

**Remember:** end markers must also verify record count/checksum/version as appropriate, not merely accept "saw a line with type=end" as proof data is untampered.

## 28. Retries, duplicate records, and exactly-once

Streaming does not inherently provide "exactly once" guarantees. When the network drops:

1. The client does not know whether final records were emitted by the server yet unreceived.
2. Some records may have been processed by the app before the ACK/checkpoint persisted.
3. If a new connection restarts the stream from the beginning, the client may receive **duplicate records**.
4. If the request is a side-effecting POST, a timeout does not prove the server did not commit.

### Strategies per contract

| Strategy | When suitable | Risks to manage |
|---|---|---|
| Restart GET from beginning | Small/idempotent data reads | May re-process duplicate records |
| Cursor-based resume | API provides stable snapshot/cursor | Cursor expiration, underlying data mutation |
| Sequence number/record ID | NDJSON/SSE events carry IDs | Needs deduplication and persisted checkpoints |
| Conditional request with ETag | Resource snapshot requires consistent version | Validator changes between fetches |
| Idempotency key | POST/write when server supports it | TTL/scope/idempotency contract |
| Transaction/staging | Import requires all-or-nothing | Transaction duration/locks and resources |

**Never assume that having read 600 lines means retrying with `Range: bytes=600-...`.** `Range` uses **byte offsets of the selected representation**, not line counts. Byte offsets are also affected by UTF-8, gzip/br content coding, NDJSON formatting, and resource updates.

## 29. Range requests and pagination vs. continuous streaming

Three ways to read large datasets serve different goals:

| Style | Client requests | How it splits | Best for |
|---|---|---|---|
| **HTTP streaming** | One response kept open to send content incrementally | HTTP bytes, format-specific parser | Large reports, event flows |
| **Pagination/cursor** | Multiple HTTP requests, each fetching one page | Explicit business page/cursor | Large lists, easy retry/progress tracking |
| **Byte Range** | GET with `Range: bytes=M-N` | Byte range of selected representation | Binary file downloads/resumes |

### Pagination can be better than NDJSON streaming

For a list API with 10 million products, pagination:

- Has clear business boundaries via `limit/nextCursor`.
- Makes rate limiting, snapshotting, and retriable pages easy.
- Can cache/query individual pages per contract.
- Avoids holding a single response or connection open for a long time.

NDJSON streaming:

- Delivers records quickly when the backend can scan/produce incrementally.
- Avoids multi-request overhead.
- Requires managing long connections, partial failures, checkpoints, backpressure, and progress.

**No single choice fits every scenario.** For a large PDF, incremental download/Range works well; for continuously changing tabular data, cursor pagination or an event stream may fit better.

### Range + Content-Encoding

Byte Ranges apply to the **selected encoded representation**. If a response is gzipped, byte offsets in the gzip stream do not match bytes in decompressed JSON/NDJSON. Never use parsed text offsets to arbitrarily resume raw gzip bytes. When resuming, verify `206 Partial Content`, `Content-Range`, validators, and resource version.

## 30. Security and resource limits for streaming

Streaming can lower memory footprint, yet **an unbounded stream** can tie up resources long-term or become a channel feeding untrusted data into the app.

| Risk | Mitigation |
|---|---|
| Giant NDJSON line without LF | Cap **max line bytes/chars**; reject when exceeded |
| Unending stream | Deadlines, idle timeouts, cancellation, and maximum duration |
| Excessive record count | Max records, quotas, backpressure, and rate limits |
| Deeply nested JSON / huge fields | Schema limits, depth limits, parser limits |
| Small gzip/br expanding enormously | Cap encoded + decoded bytes, CPU/time, and expansion ratio |
| Resource holds private data | Authentication/authorization, no raw content in logs, proper cache policy |
| Client disconnects mid-send | Handle IOException/cancel and release stream/DB cursors |
| App processes records before confirming stream end | Staging, checkpoints, idempotency, and business end marker |
| Proxy buffers entire response | Configure streaming per reverse proxy; monitor TTFB/time-to-first-record |
| Rapid repeated SSE reconnects | Retry backoff, event IDs, dedup, connection quotas |
| Invalid UTF-8 or wrong media type | Strict decoder, JSON/schema validator, error handling |
| Logging raw Authorization/Cookie/records | Redaction, data minimization, retention limits |

### Enforcing limits at the right layer

Suppose an API allows **2 MiB encoded gzip**, which decompresses to **200 MiB**. If the app caps only 2 MiB at HTTP ingress, it can still burn 200 MiB of memory/CPU during decoding and line parsing. Set **encoded limits, decoded limits, and per-record limits**.

### Avoid holding connections unnecessarily

When the client stops processing mid-stream, **cancel or close the body stream** per the HTTP library's API. Never leave an `InputStream` dangling open or return an errored/unframed connection to a pool. The HTTP stack determines which connections are safe to reuse after clean cancellation.

## 31. Troubleshooting streaming: when the client "sees no lines"

A real-world bug is when the server "called `write()`" yet the browser renders results only seconds later.

### Investigation workflow

```mermaid
flowchart TD
    A["Client sees no first record or body fails"] --> B["Verify HTTP method, status, and media type"]
    B --> C{"Response has a body?"}
    C -- "No: HEAD/204/304..." --> D["Do not use line parser; read metadata/status"]
    C -- "Yes" --> E["Check Content-Encoding / decoder"]
    E --> F["Check framing: CL/chunked/stream end"]
    F --> G["Check network/DevTools and curl -N"]
    G --> H{"Did bytes reach the client API?"}
    H -- "No" --> I["Inspect server buffering, compressor, proxy, TLS/flow control"]
    H -- "Yes" --> J["Check UTF-8 decode state, newline/record parser"]
    J --> K["Check slow callbacks, backpressure, max line/bytes"]
    K --> L["Verify EOF, end marker, count, and business outcome"]
```

### Common symptom table

| Symptom | Possible cause | What to check |
|---|---|---|
| `response.json()` hangs forever | Response is a long-lived NDJSON/SSE stream, not a complete JSON document | Use suitable parser; check media type |
| JSON parse fails at start of second buffer | Parsed each buffer instead of assembling full lines | Line accumulator + streaming decoder |
| Vietnamese characters turn into `�` | UTF-8 split and decoded independently | Stateful decoder or decode whole line bytes |
| Received 100 lines in one read | Multiple lines landed in one buffer | Loop over every newline |
| 10 MB line exhausts RAM | Missing line size limit | Bounded parser and max total |
| `curl -N` still shows batched bursts | Server/compressor/proxy/network is buffering | Inspect each hop and flush strategy |
| NDJSON parser hits `Unexpected token <` | Server returned an HTML error page | Check status/Content-Type before parsing |
| Browser `fetch` text garbled after gzip | Double-decoded or wrong content coding | Inspect Content-Encoding and client auto-decompression |
| Final record has no LF | Contract unclear on EOF final record | Finalize accept/reject policy |
| SSE receives duplicate events after reconnect | Client/server replayed events without ID dedup | Last-Event-ID, checkpoints |
| HTTP 200 then connection reset | Incomplete body / network error | Do not commit full report |
| HTTP 200, EOF, only 600/1000 records | H1 close-delimited does not detect business shortage | Count/end marker/checksum |
| Downloaded file has right byte count yet bad checksum | Wrong bytes or wrong representation version | Check validator and checksum |
| Client cancels yet server keeps running query | Cancellation did not propagate downstream | Handle server-side disconnect/cancel |

### Distinguishing "no new data yet" from "stream finished"

When no new bytes appear for 5 seconds, it could mean:

- The server is still computing and has no record yet.
- A proxy/compressor is buffering.
- The client received bytes yet **has not seen LF** to emit a record.
- Downstream is slow / applying backpressure.
- The connection failed or timed out.

**Silence is not EOF.** Timeouts are operational conditions to handle, not valid message-end signals. Heartbeats (like SSE comments) show the connection is alive, yet do not prove all business records have arrived.

## 32. Monitoring: metrics to measure when choosing a read strategy

| Metric | Meaning | Used to decide |
|---|---|---|
| `content_bytes_received` | Content bytes read by the API at the specified layer | Throughput and limits |
| `decoded_bytes_received` | Bytes after Content-Encoding decoding | Decompression limits |
| `records_received` | Number of validly parsed lines/events | Progress |
| `records_committed` | Number of business records persisted/applied | Business progress |
| `time_to_headers` | Time until headers arrive | Backend latency |
| `time_to_first_byte` | Time until first bytes (per tool definition) | Streaming/network start |
| `time_to_first_record` | Time until first complete line/event | User-visible latency |
| `stream_total_duration` | Duration of entire stream | Timeouts and resource scheduling |
| `line_max_bytes` | Largest line length | Bounded parser sizing |
| `queue_depth` | Records waiting downstream | Backpressure |
| `stream_cancel_count` | User/app cancellations | UX and cost control |
| `stream_truncation_count` | Missing CL/chunk end/reset errors | Transport reliability |
| `business_end_marker_missing` | Missing footer/count/checksum per contract | Data completeness |

**Label precisely:** `content_bytes_received` may be gzip bytes while `decoded_bytes_received` is UTF-8 JSON bytes. Never merge both into `response_size`. Metrics sliced by route/HTTP version/hop/client version isolate origin, gateway, and client bottlenecks.

### A performance thought experiment

For a 50 MB report:

- Read all then parse JSON array: can consume **far more than 50 MB RAM** due to string objects and JSON tree.
- Stream 4 KiB buffers to disk: I/O memory can stay **nearly constant**, while disk usage is still 50 MB.
- Stream NDJSON: memory can stay O(max record size + buffer + queue) **when genuine limits exist**.

This is a qualitative model, not a benchmark. Actual heap usage also depends on serializer, encoding, copies, concurrency, and GC.

## 33. Misconceptions that easily lead to bugs

| Claim | True/False | Explanation |
|---|---|---|
| "One `read()` is always one record." | **False** | Buffer boundaries carry no record meaning |
| "HTTP chunked means NDJSON." | **False** | Chunked is solely H1 transfer framing |
| "Without chunked, streaming is impossible." | **False** | CL responses can also send bytes incrementally |
| "HTTP/2 still has chunk-size 0." | **False** | H2 uses stream end/END_STREAM |
| "One TCP packet holds exact one JSON object." | **False** | TCP is a byte stream |
| "Every CSV line is one record." | **False** | Quoted CSV fields can contain newlines |
| "Every SSE line is one event." | **False** | Events end at blank lines; data can span lines |
| "`response.json()` handles infinite NDJSON fine." | **False** | NDJSON is multiple JSON texts; needs a dedicated parser |
| "A fresh TextDecoder can be created per buffer." | **False** on split UTF-8 | Must keep decoder state |
| "Reading line by line automatically bounds RAM." | **False** | One line can be huge, or queues unbounded |
| "Seeing status 200 means all records arrived." | **False** | Body can fail/truncate after headers |
| "Connection close always proves the report is complete." | **False** | Close-delimited does not verify business completeness |
| "A slow async callback needs no backpressure." | **False** | Risks unbounded queues/memory |
| "Calling `flush()` means the client committed." | **False** | Flush is not a business ACK |
| "A final line without LF is always wrong." | **Not fixed** | Depends on contract for final record at EOF |
| "Any JSON array can be split on newlines." | **False** | Needs a grammar-aware streaming JSON parser |
| "SSE reconnect guarantees exactly-once." | **False** | Event IDs/dedup and state are still needed |
| "`Range: bytes=600` resumes from record #600." | **False** | Range uses representation bytes, not records |
| "Gzip compression lets clients read one record per gzip block." | **False** | Content coding defines no record boundaries |
| "Streaming is always faster than reading all." | **False** | Involves trade-offs depending on payload/format/backpressure |

## 34. Practice exercises and suggested answers

### Exercise 1 — choosing an approach

An endpoint returns a 1 KB JSON object and the client only displays it once downloaded. Should you read all at once or write an NDJSON parser?

**Answer:** Reading all at once is simpler and more sensible; no need to change the protocol to NDJSON.

### Exercise 2 — 4 GB download

A client wants to download a 4 GB file while the JVM has a 512 MB heap. Is `BodyHandlers.ofByteArray()` suitable?

**Answer:** No. Use `ofInputStream()` or a streaming pipeline writing to disk with bounded buffers, checksums, and partial-file cleanup.

### Exercise 3 — two records, three buffers

NDJSON has 2 lines yet the HTTP client called `read()` three times. How many business records are there?

**Answer:** 2, if each line per contract is one JSON record; the number of read calls is irrelevant.

### Exercise 4 — one buffer, five lines

A single read returns 5 complete NDJSON lines. Should the parser take only the first line?

**Answer:** No. Must parse **all** lines present in the buffer and retain any remainder lacking LF.

### Exercise 5 — UTF-8 split

The character `ổ` is split into 1 byte at the end of buffer A and 2 bytes at the start of buffer B. Are two independent `new TextDecoder().decode(...)` calls correct?

**Answer:** No. Keep decoder state with `{stream:true}` or assemble complete line bytes before decoding.

### Exercise 6 — final line without LF

An HTTP stream ends validly with a JSON object lacking a trailing newline. Can it be accepted?

**Answer:** Depends on contract; if accepting final record at EOF, parse/validate it. If LF is mandatory on every line, report an incomplete record.

### Exercise 7 — CSV

A quoted CSV `description` field contains a newline. Does `BufferedReader.readLine()` always return one CSV record?

**Answer:** No. A CSV parser must track quote state and may join multiple physical lines.

### Exercise 8 — SSE

SSE has `event:`, `id:`, two `data:` lines, and then a blank line. How many SSE events is that?

**Answer:** One event, with data concatenated per SSE rules.

### Exercise 9 — non-chunked streaming

Server returns H1 `Content-Length: 1000000`, sending 4 KB at a time. Can the client process bytes incrementally?

**Answer:** Yes. Content-Length specifies total body length yet does not force server or client to buffer everything before reading.

### Exercise 10 — chunked missing last chunk

Client already parsed 200 NDJSON records, yet the chunked response disconnects before the last chunk. Can the full report be treated as complete?

**Answer:** No. The HTTP message is incomplete; those 200 records are only partial results.

### Exercise 11 — close-delimited

H1 response without CL/TE; sender meant to generate 1,000 records yet closed the connection after 600. Can the HTTP parser tell 400 records are missing?

**Answer:** Not from framing alone. Needs total count, end marker, or checksum/application contract.

### Exercise 12 — browser NDJSON

Why does `await response.json()` typically fail when a response contains three JSON objects separated by LF?

**Answer:** Those are three separate JSON texts, not one valid JSON document. Must parse line by line per NDJSON contract.

### Exercise 13 — browser auto-decompression

An H1 response has `Content-Encoding: gzip` and `Transfer-Encoding: chunked`. Does `fetch().body.getReader()` return chunk-size lines?

**Answer:** Not under Fetch's contract; the browser HTTP stack removes transfer framing and typically auto-decodes content. JS receives buffers of processed content, not H1 chunk metadata.

### Exercise 14 — backpressure

Server emits 10,000 records/s while DB handles 1,000 records/s. App pushes every record into an unbounded queue. What is the risk?

**Answer:** Queue grows ~9,000 records/s, RAM climbs, risking an outage; use a bounded queue, demand, await, or batching/rate limits.

### Exercise 15 — 204

POST returns `204 No Content`. Should the client wait for `{"success":true}` to confirm completion?

**Answer:** No. 204 has no content; success per HTTP semantics and business contract requires no body parsing.

### Exercise 16 — error after headers

Server already sent `200 OK` and then lost connection mid-content. Can it resend status `500` within the same response?

**Answer:** It cannot easily/validly alter an already-sent status line; the stream must error/cancel per protocol, log it, and not treat the body as complete.

### Exercise 17 — resume

Client already parsed 600 NDJSON lines. Can it send `Range: bytes=600-` to resume from the next record?

**Answer:** No. Range uses byte offsets of the selected representation; needs contract cursor/record ID/checkpoint or verified byte offsets.

### Exercise 18 — stream finished, missing footer

A close-delimited NDJSON response finished via EOF yet is missing `{"type":"end","count":1000}`. Should the report be published as complete?

**Answer:** No if the contract requires the footer. HTTP-framing EOF does not replace the business completeness signal.

### Exercise 19 — security

A small gzip request expands to 200 MB of NDJSON. Is a 1 MB Content-Length limit sufficient?

**Answer:** No. Must cap decoded bytes, per-line size, records, CPU/time, and memory.

### Exercise 20 — parse callback

Consumer invokes `onRecord()` asynchronously without awaiting and keeps reading non-stop. What can happen?

**Answer:** Task/queue buildup and RAM exhaustion; use `await onRecord()` or a bounded queue with error and cancellation policies.

### Exercise 21 — HTTP/3

An HTTP/3 response sends DATA over a QUIC stream. Must it wait for an H1 zero-sized last chunk?

**Answer:** No. HTTP/3 has stream framing and valid stream termination, not chunked.

### Exercise 22 — client cancel

User closes the page mid-stream. Should the server keep holding the database cursor / generating the report indefinitely?

**Answer:** No. Handle disconnect/cancellation, release resources, stop the task, or offload to a background job if permitted by design.

### Exercise 23 — performance

A system wants lower time to first record, yet after turning up Brotli quality, all records arrive in bursts. What should be inspected?

**Answer:** Encoder buffering/flush policy, proxy buffering, TTFB/time-to-first-record, network, and client parser; not total bytes alone.

### Exercise 24 — caching

An API returns personalized NDJSON consumed line by line. Does `Transfer-Encoding: chunked` itself make the response uncacheable?

**Answer:** No. Chunked is framing. Caching depends on method/status/Cache-Control/auth/private data and HTTP caching rules. Private APIs should apply policies such as `no-store` when needed.

## 35. Checklist for choosing a read mode and implementing streaming properly

1. **Format:** Does the endpoint return a JSON document, NDJSON, CSV, SSE, or binary? Did you check `Content-Type`?
2. **Size:** Small bodies can be read whole; do large bodies need incremental reading or pagination?
3. **Latency target:** Do you need time-to-first-record or only time-to-complete?
4. **HTTP version:** H1 CL/chunked/close or H2/H3 stream framing? Is a gateway translating versions?
5. **No-body cases:** Are HEAD/1xx/204/304/205/CONNECT handled before the parser?
6. **Byte buffers:** Do you treat every `read()` as arbitrary byte counts, never equating chunks with records?
7. **UTF-8:** Does the decoder preserve state across buffers or decode complete line bytes?
8. **Delimiters:** Are LF/CRLF, final line at EOF, empty lines, and BOM contracts explicit?
9. **NDJSON:** Is each line one valid JSON text and schema-validated?
10. **CSV/SSE:** Are format-specific parsers used instead of blindly splitting on newlines?
11. **Size limits:** Are total bytes, max line, max records, JSON depth, and decoded bytes capped?
12. **Streaming handler:** Are `ofByteArray()`/`response.json()` avoided for huge or long-lived bodies?
13. **Backpressure:** Does a slow callback/DB/UI slow/pause source demand or bound the queue?
14. **Flushing/buffering:** Did you measure proxy/CDN/compressor/client buffering without promising every write arrives immediately?
15. **Content coding:** Are gzip/br decoded in exact order without double-decompression?
16. **Cancellation:** Do user cancel/timeout/error close streams and release resources?
17. **Framing completeness:** H1 full CL/last chunk, H2/H3 valid stream end, no reset?
18. **Business completeness:** Are end markers, counts/checksums/versions checked when required?
19. **Partial state:** Is early-processed data staged/rolled back/idempotently upserted if stream fails?
20. **Retry:** Are cursors/sequence IDs/checkpoints used rather than guessing byte Range from record count?
21. **Cache/validator:** Do ETag/Vary/Cache-Control reflect selected representation and privacy?
22. **Redirects:** Is each response handled separately with credentials protected across new origins?
23. **Observability:** Are time-to-first-record, content/decoded bytes, queue depth, aborts, and truncation errors logged?
24. **Security:** Are decompression bombs, oversized lines, bad JSON, and record leaks in logs prevented?
25. **Tests:** Have you tested UTF-8 split across buffers, multiple lines per buffer, missing final LF, CRLF, 0 records, premature EOF, and cancel?

**Key takeaway:** **reading all at once** fits small JSON and simple processing; **reading incrementally** fits large files and progressive I/O; **line-oriented streaming** fits NDJSON or formats with clear record-boundary conventions. An HTTP chunk, DATA frame, or `read()` **is not equivalent** to a line or a record. For truly resilient streaming, use stateful UTF-8 decoders, bounded parsers, backpressure, timeouts/cancellation, HTTP stream-end verification, and independent business-completion signals when needed. Never treat partial results as the complete dataset without solid evidence.
